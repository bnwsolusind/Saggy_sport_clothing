"""Uji MariaDB untuk izin, persistensi, dan halaman analisis."""

import os
import unittest
import uuid
from pathlib import Path

from src.auth import create_user
from src.db import get_db_connection
from src.permissions import AuthorizationError
from src.repositories.regression import delete_result_for_test
from src.services import products, regression
from src.services.common import RelatedRecordError
from streamlit.testing.v1 import AppTest


@unittest.skipUnless(os.getenv("RUN_MYSQL_INTEGRATION") == "1", "uji MariaDB opsional")
class RegressionMariaDBTests(unittest.TestCase):
    def setUp(self):
        suffix = uuid.uuid4().hex[:10]
        self.admin_name = "regression_admin_" + suffix
        self.owner_name = "regression_owner_" + suffix
        self.admin_id = create_user(self.admin_name, "Regression-test-password-2026!", "admin")
        self.owner_id = create_user(self.owner_name, "Regression-test-password-2026!", "owner")
        self.result_id = None

    def tearDown(self):
        if self.result_id is not None:
            delete_result_for_test(self.result_id)
        connection = get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM users WHERE id IN (%s, %s)", (self.admin_id, self.owner_id))
            connection.commit()
            cursor.close()
        finally:
            connection.close()

    def test_admin_compute_store_readback_and_owner_view_only(self):
        with self.assertRaises(AuthorizationError):
            regression.run_and_save("owner", self.owner_id)
        result = regression.run_and_save("admin", self.admin_id)
        self.result_id = result["id"]
        self.assertEqual(result["jumlah_observasi"], 96)
        self.assertEqual(result["jumlah_baris_latih"], 72)
        self.assertEqual(result["jumlah_baris_uji"], 24)
        loaded_by_id = regression.get_result("owner", self.result_id)
        self.assertEqual(loaded_by_id["details"]["testing_months"], ["2025-10", "2025-11", "2025-12"])
        self.assertEqual(regression.latest_saved_result("owner")["id"], self.result_id)
        self.assertEqual(regression.list_saved_results("owner")[0]["id"], self.result_id)

    def test_snapshot_product_relations_block_product_delete_and_preserve_snapshot(self):
        snapshot = regression.run_and_save("admin", self.admin_id)
        self.result_id = snapshot["id"]
        snapshot_before = regression.get_result("admin", self.result_id)

        connection = get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT COUNT(*) FROM hasil_regresi_produk WHERE hasil_regresi_id = %s",
                (self.result_id,),
            )
            self.assertEqual(cursor.fetchone()[0], 8)
            cursor.execute(
                "SELECT produk_id FROM hasil_regresi_produk WHERE hasil_regresi_id = %s ORDER BY produk_id LIMIT 1",
                (self.result_id,),
            )
            product_id = int(cursor.fetchone()[0])
            cursor.execute("SELECT COUNT(*) FROM penjualan WHERE produk_id = %s", (product_id,))
            sale_count = int(cursor.fetchone()[0])
            cursor.execute(
                "SELECT id, produk_id, tahun, bulan, jumlah_produksi, nilai_penjualan, jumlah_transaksi, "
                "jumlah_terjual, data_scope, catatan_sumber FROM penjualan WHERE produk_id = %s",
                (product_id,),
            )
            deleted_rows = list(cursor.fetchall())
            cursor.execute("DELETE FROM penjualan WHERE produk_id = %s", (product_id,))
            connection.commit()
            cursor.close()
        finally:
            connection.close()
        self.assertEqual(sale_count, 12)

        try:
            with self.assertRaises(RelatedRecordError):
                products.delete_product("admin", product_id)
            snapshot_after = regression.get_result("owner", self.result_id)
            self.assertEqual(snapshot_after, snapshot_before)
        finally:
            connection = get_db_connection()
            try:
                cursor = connection.cursor()
                for row in deleted_rows:
                    cursor.execute(
                        "INSERT INTO penjualan (id, produk_id, tahun, bulan, jumlah_produksi, nilai_penjualan, "
                        "jumlah_transaksi, jumlah_terjual, data_scope, catatan_sumber) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", row,
                    )
                connection.commit()
                cursor.close()
            finally:
                connection.close()

    def test_streamlit_owner_reads_saved_result_without_run_controls(self):
        saved = regression.run_and_save("admin", self.admin_id)
        self.result_id = saved["id"]
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
        ).run()
        app.text_input[0].set_value(self.owner_name)
        app.text_input[1].set_value("Regression-test-password-2026!")
        app.button[0].click().run(timeout=30)
        self.assertEqual(list(app.radio[0].options), ["📊  Dashboard", "📄  Laporan"])
        app.radio[0].set_value("Laporan").run(timeout=30)
        self.assertTrue(any(item.value == "Laporan" for item in app.title))
        self.assertFalse(any("Jalankan analisis" in button.label for button in app.button))
        self.assertTrue(any("96 data" in item.value for item in app.caption))


if __name__ == "__main__":
    unittest.main()
