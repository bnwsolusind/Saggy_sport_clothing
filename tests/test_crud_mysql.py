"""CRUD MariaDB dengan fixture disposable; data penelitian tidak disentuh."""

import os
import unittest
import uuid

from src.auth import create_user
from src.db import get_db_connection
from src.permissions import AuthorizationError
from src.services.common import DuplicateRecordError, RelatedRecordError
from src.services import products, sales
from streamlit.testing.v1 import AppTest
from pathlib import Path


@unittest.skipUnless(os.getenv("RUN_MYSQL_INTEGRATION") == "1", "uji MySQL opsional")
class MySQLCrudTests(unittest.TestCase):
    def setUp(self):
        suffix = uuid.uuid4().hex[:10].upper()
        self.user_name = "phase3test_" + suffix.lower()
        self.product_code = "TST-" + suffix
        self.user_id = create_user(self.user_name, "Temp-test-password-2026!", "admin")
        self.product_id = products.create_product(
            "admin", self.product_code, "Fixture QA " + suffix, "Akan dihapus setelah test."
        )

    def tearDown(self):
        connection = get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM penjualan WHERE produk_id = %s", (self.product_id,))
            cursor.execute("DELETE FROM produk WHERE id = %s", (self.product_id,))
            cursor.execute("DELETE FROM users WHERE id = %s", (self.user_id,))
            connection.commit()
            cursor.close()
        finally:
            connection.close()

    def test_product_create_search_update_delete(self):
        record = products.get_product("admin", self.product_id)
        self.assertEqual(record["kode_produk"], self.product_code)
        self.assertEqual(len(products.list_products("admin", search=self.product_code)), 1)
        with self.assertRaises(DuplicateRecordError):
            products.create_product("admin", "OTHER-CODE", record["nama_produk"], "Nama duplikat.")
        with self.assertRaises(DuplicateRecordError):
            products.create_product("admin", self.product_code, "Nama lain", "Kode duplikat.")
        products.update_product("admin", self.product_id, self.product_code, "Fixture Updated", "updated", False)
        updated = products.get_product("admin", self.product_id)
        self.assertEqual(updated["nama_produk"], "Fixture Updated")
        self.assertFalse(updated["is_active"])
        self.assertEqual(len(products.list_products("admin", active="inactive", search="Fixture Updated")), 1)
        products.delete_product("admin", self.product_id)
        self.assertIsNone(products.get_product("admin", self.product_id))
        self.product_id = -1  # Sudah dihapus; cegah teardown menghapus data lainnya.

    def test_sale_create_filter_update_persistence_duplicate_and_relation(self):
        sale_id = sales.create_sale("admin", self.product_id, 2098, 11, 10, 3, 8, "uji CRUD sementara")
        # Pembacaan repository membuka koneksi baru, memastikan commit bertahan di luar request.
        record = sales.get_sale("admin", sale_id)
        self.assertEqual(record["jumlah_produksi"], 10)
        self.assertEqual(record["produk_id"], self.product_id)
        filtered = sales.list_sales("admin", year=2098, month=11, product_id=self.product_id,
                                    search=self.product_code)
        self.assertEqual([row["id"] for row in filtered], [sale_id])
        with self.assertRaises(DuplicateRecordError):
            sales.create_sale("admin", self.product_id, 2098, 11, 20, 4, 15)
        with self.assertRaises(RelatedRecordError):
            products.delete_product("admin", self.product_id)
        sales.update_sale("admin", sale_id, self.product_id, 2098, 12, 12, 5, 9, "diperbarui")
        updated = sales.get_sale("admin", sale_id)
        self.assertEqual((updated["bulan"], updated["jumlah_produksi"], updated["jumlah_transaksi"],
                          updated["jumlah_terjual"]), (12, 12, 5, 9))
        sales.delete_sale("admin", sale_id)
        self.assertIsNone(sales.get_sale("admin", sale_id))

    def test_product_edit_form_tracks_selected_product_and_saves_only_it(self):
        second_code = self.product_code + "2"
        second_name = "Fixture QA B " + self.product_code
        second_id = products.create_product("admin", second_code, second_name, "desc B")
        original_first = products.get_product("admin", self.product_id)
        try:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
            app.text_input[0].set_value(self.user_name)
            app.text_input[1].set_value("Temp-test-password-2026!")
            app.button[0].click().run(timeout=30)
            app.radio[0].set_value("Data Produk").run(timeout=30)

            edit_btn = next(item for item in app.button if item.key == f"product_edit_btn_{second_id}")
            edit_btn.click().run(timeout=30)

            def field(suffix, kind="text_input"):
                key = f"product_edit_{second_id}_{suffix}"
                return next(item for item in getattr(app, kind) if item.key == key)

            self.assertEqual(field("code").value, second_code)
            self.assertEqual(field("name").value, second_name)
            self.assertEqual(field("description", "text_area").value, "desc B")
            self.assertTrue(field("active", "checkbox").value)

            name_key = f"product_edit_{second_id}_name"
            name_widget = next(item for item in app.text_input if item.key == name_key)
            name_widget.set_value("Fixture Updated B")
            submit = next(item for item in app.button if item.label == "Simpan perubahan")
            submit.click().run(timeout=30)

            updated_second = products.get_product("admin", second_id)
            updated_first = products.get_product("admin", self.product_id)
            self.assertEqual(updated_second["nama_produk"], "Fixture Updated B")
            self.assertEqual(updated_first, original_first)
        finally:
            connection = get_db_connection()
            try:
                cursor = connection.cursor()
                cursor.execute("DELETE FROM penjualan WHERE produk_id = %s", (second_id,))
                cursor.execute("DELETE FROM produk WHERE id = %s", (second_id,))
                connection.commit()
                cursor.close()
            finally:
                connection.close()

    def test_sale_edit_form_tracks_selected_observation_and_saves_only_it(self):
        sale1 = sales.create_sale("admin", self.product_id, 2098, 1, 11, 2, 9, "A")
        sale2 = sales.create_sale("admin", self.product_id, 2098, 2, 22, 4, 18, "B")
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        app.text_input[0].set_value(self.user_name)
        app.text_input[1].set_value("Temp-test-password-2026!")
        app.button[0].click().run(timeout=30)
        app.radio[0].set_value("Data Penjualan").run(timeout=30)

        edit_btn = next(item for item in app.button if item.key == f"sale_edit_btn_{sale2}")
        edit_btn.click().run(timeout=30)

        key = f"sale_edit_{sale2}"
        selected_product = next(item for item in app.selectbox if item.key == f"{key}_product").value
        self.assertIn(self.product_code, selected_product)
        self.assertEqual(next(item for item in app.number_input if item.key == f"{key}_year").value, 2098)
        self.assertEqual(next(item for item in app.selectbox if item.key == f"{key}_month").value, 2)
        self.assertEqual(next(item for item in app.number_input if item.key == f"{key}_production").value, 22)
        self.assertEqual(next(item for item in app.number_input if item.key == f"{key}_transactions").value, 4)
        self.assertEqual(next(item for item in app.number_input if item.key == f"{key}_sold").value, 18)
        self.assertEqual(next(item for item in app.text_input if item.key == f"{key}_note").value, "B")

        production = next(item for item in app.number_input if item.key == f"{key}_production")
        production.set_value(23)
        submit = next(item for item in app.button if item.label == "Simpan perubahan")
        submit.click().run(timeout=30)

        updated_second = sales.get_sale("admin", sale2)
        updated_first = sales.get_sale("admin", sale1)
        self.assertEqual(updated_second["jumlah_produksi"], 23)
        self.assertEqual(updated_first["jumlah_produksi"], 11)
        self.assertEqual(updated_second["jumlah_transaksi"], 4)

    def test_update_sale_cannot_assign_inactive_product_but_can_update_current(self):
        sale_id = sales.create_sale("admin", self.product_id, 2098, 10, 10, 4, 8, "aktif")
        second_id = products.create_product("admin", self.product_code + "I", "Fixture Inactive", "")
        inactive_sale_id = sales.create_sale("admin", second_id, 2098, 11, 1, 1, 1)
        inactive_code = self.product_code + "I"
        products.update_product("admin", second_id, inactive_code, "Fixture Inactive", "", False)
        try:
            with self.assertRaisesRegex(ValueError, "Produk nonaktif"):
                sales.update_sale("admin", sale_id, second_id, 2098, 10, 10, 4, 8, "pindah")
            sales.update_sale("admin", inactive_sale_id, second_id, 2098, 11, 12, 1, 1, "dipertahankan")
            updated_inactive_sale = sales.get_sale("admin", inactive_sale_id)
            self.assertEqual(updated_inactive_sale["jumlah_produksi"], 12)
            self.assertEqual(updated_inactive_sale["produk_id"], second_id)
        finally:
            connection = get_db_connection()
            try:
                cursor = connection.cursor()
                cursor.execute("DELETE FROM penjualan WHERE produk_id = %s", (second_id,))
                cursor.execute("DELETE FROM produk WHERE id = %s", (second_id,))
                connection.commit()
                cursor.close()
            finally:
                connection.close()

    def test_search_escapes_like_wildcards(self):
        underscore_id = products.create_product("admin", self.product_code + "U", "Fixture Under_score", "")
        percent_id = products.create_product("admin", self.product_code + "P", "Fixture Percent%Match", "")
        try:
            underscore_results = products.list_products("admin", search="Under_score")
            percent_results = products.list_products("admin", search="Percent%Match")
            self.assertEqual([row["id"] for row in underscore_results], [underscore_id])
            self.assertEqual([row["id"] for row in percent_results], [percent_id])
            self.assertGreaterEqual(len(products.list_products("admin", search="_")), 1)
            underscore_only = products.list_products("admin", search="_")
            self.assertNotIn("Fixture QA", [row["nama_produk"] for row in underscore_only])
        finally:
            connection = get_db_connection()
            try:
                cursor = connection.cursor()
                cursor.execute("DELETE FROM produk WHERE id IN (%s, %s)", (underscore_id, percent_id))
                connection.commit()
                cursor.close()
            finally:
                connection.close()

    def test_direct_owner_mutation_is_rejected(self):
        with self.assertRaises(AuthorizationError):
            products.update_product("owner", self.product_id, self.product_code, "Should not change")
        with self.assertRaises(AuthorizationError):
            sales.create_sale("owner", self.product_id, 2098, 10, 2, 1, 1)
        self.assertEqual(products.get_product("admin", self.product_id)["nama_produk"].startswith("Fixture QA"), True)

    def test_admin_ui_exposes_product_and_sales_crud(self):
        app_path = str(Path(__file__).resolve().parents[1] / "app.py")
        app = AppTest.from_file(app_path, default_timeout=30).run()
        app.text_input[0].set_value(self.user_name)
        app.text_input[1].set_value("Temp-test-password-2026!")
        app.button[0].click().run(timeout=30)
        app.radio[0].set_value("Data Produk").run(timeout=30)
        self.assertTrue(any(element.key == "open_product_create_dialog" for element in app.button))
        self.assertTrue(any(element.key == f"product_edit_btn_{self.product_id}" for element in app.button))
        self.assertTrue(any(element.key == f"product_delete_btn_{self.product_id}" for element in app.button))
        app.radio[0].set_value("Data Penjualan").run(timeout=30)
        self.assertTrue(any(element.key == "open_sale_create_dialog" for element in app.button))
        self.assertTrue(any(element.key.startswith("sale_edit_btn_") for element in app.button))
        self.assertTrue(any(element.key.startswith("sale_delete_btn_") for element in app.button))


if __name__ == "__main__":
    unittest.main()
