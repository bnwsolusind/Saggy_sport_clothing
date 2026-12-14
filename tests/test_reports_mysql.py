"""Verifikasi isi dan keluaran laporan terhadap MariaDB lokal."""

import os
import unittest
import uuid
from datetime import date
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from src.auth import create_user
from src.db import get_db_connection
from src.repositories.predictions import delete_for_test, list_products
from src.repositories.regression import delete_result_for_test
from src.services import predictions, regression, report_exports, reports


@unittest.skipUnless(os.getenv("RUN_MYSQL_INTEGRATION") == "1", "uji MariaDB opsional")
class ReportsMariaDBTests(unittest.TestCase):
    def setUp(self):
        suffix = uuid.uuid4().hex[:10]
        self.admin_id = create_user("reports_admin_" + suffix, "Reports-test-password-2026!", "admin")
        self.owner_name = "reports_owner_" + suffix
        self.password = "Reports-test-password-2026!"
        self.owner_id = create_user(self.owner_name, self.password, "owner")
        self.snapshot_id = None
        self.prediction_id = None

    def tearDown(self):
        if self.prediction_id:
            delete_for_test(self.prediction_id)
        if self.snapshot_id:
            delete_result_for_test(self.snapshot_id)
        connection = get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM users WHERE id IN (%s,%s)", (self.admin_id, self.owner_id))
            connection.commit()
            cursor.close()
        finally:
            connection.close()

    def test_empty_snapshot_and_prediction_reports_open_cleanly(self):
        with patch.object(reports.repository, "list_regression_snapshots", return_value=[]), \
             patch.object(reports.repository, "list_predictions", return_value=[]):
            bundle = reports.build_report("owner")
        self.assertIsNone(bundle["regression_snapshot"])
        self.assertEqual(bundle["predictions"], [])
        pdf = PdfReader(BytesIO(report_exports.build_pdf(bundle)))
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        self.assertIn("Belum ada snapshot regresi tersimpan", text)
        self.assertIn("Belum ada riwayat prediksi", text)
        workbook = load_workbook(BytesIO(report_exports.build_excel(bundle)), data_only=True)
        self.assertIn("Belum ada snapshot regresi", workbook["Analisis Regresi"]["B2"].value)
        self.assertEqual(workbook["Prediksi Penjualan"].max_row, 1)

    def test_empty_actual_products_and_snapshot_and_predictions_render_cleanly(self):
        with patch.object(reports.repository, "list_products", return_value=[]), \
             patch.object(reports.repository, "list_actual_sales", return_value=[]), \
             patch.object(reports.repository, "list_regression_snapshots", return_value=[]), \
             patch.object(reports.repository, "list_predictions", return_value=[]):
            bundle = reports.build_report("owner")
        self.assertEqual(bundle["products"], [])
        self.assertEqual(bundle["actual_sales"], [])
        self.assertEqual(bundle["predictions"], [])
        self.assertIsNone(bundle["regression_snapshot"])
        pdf = PdfReader(BytesIO(report_exports.build_pdf(bundle)))
        excel = load_workbook(BytesIO(report_exports.build_excel(bundle)), data_only=True)
        self.assertGreaterEqual(len(pdf.pages), 1)
        self.assertEqual(excel["Penjualan Aktual"].max_row, 1)

    def test_filtered_actual_and_predicted_reports_match_database_and_snapshot(self):
        snapshot = regression.run_and_save("admin", self.admin_id)
        self.snapshot_id = snapshot["id"]
        product = next(row for row in list_products() if row["nama_produk"] == "Baju Event/Komunitas")
        saved = predictions.save_prediction(
            "admin", self.admin_id, product_id=product["id"], year=2027, month=1,
            production=200, transactions=30, model_id=int(snapshot["id"]),
        )
        self.prediction_id = saved["id"]

        actual_bundle = reports.build_report(
            "owner", start_date=date(2025, 1, 1), end_date=date(2025, 1, 31),
            product_id=int(product["id"]), snapshot_id=int(snapshot["id"]),
        )
        connection = get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT COUNT(*), SUM(jumlah_produksi), SUM(jumlah_transaksi), SUM(jumlah_terjual) "
                "FROM penjualan WHERE produk_id = %s AND tahun = 2025 AND bulan = 1",
                (product["id"],),
            )
            expected = cursor.fetchone()
            cursor.close()
        finally:
            connection.close()
        self.assertEqual(len(actual_bundle["actual_sales"]), expected[0])
        self.assertEqual(actual_bundle["actual_totals"]["jumlah_produksi"], expected[1])
        self.assertEqual(actual_bundle["actual_totals"]["jumlah_transaksi"], expected[2])
        self.assertEqual(actual_bundle["actual_totals"]["jumlah_terjual"], expected[3])
        self.assertEqual(actual_bundle["regression_snapshot"]["id"], snapshot["id"])

        pdf = PdfReader(BytesIO(report_exports.build_pdf(actual_bundle)))
        self.assertGreaterEqual(len(pdf.pages), 2)
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        self.assertIn(snapshot["persamaan_regresi"], text)
        workbook = load_workbook(BytesIO(report_exports.build_excel(actual_bundle)), data_only=True)
        self.assertEqual(workbook["Penjualan Aktual"].max_row, expected[0] + 1)
        self.assertEqual(workbook["Analisis Regresi"]["B2"].value, snapshot["id"])

        prediction_bundle = reports.build_report(
            "admin", start_date=date(2027, 1, 1), end_date=date(2027, 1, 31), product_id=int(product["id"]),
        )
        self.assertEqual(prediction_bundle["actual_sales"], [])
        self.assertEqual(len(prediction_bundle["predictions"]), 1)
        self.assertEqual(prediction_bundle["predictions"][0]["model_id"], snapshot["id"])
        prediction_wb = load_workbook(BytesIO(report_exports.build_excel(prediction_bundle)), data_only=True)
        prediction_sheet = prediction_wb["Prediksi Penjualan"]
        self.assertEqual(prediction_sheet.cell(2, 3).value, "Baju Event/Komunitas")
        self.assertEqual(prediction_sheet.cell(2, 9).value, float(saved["prediksi_kontinu"]))
        self.assertIn("BUKAN PENJUALAN AKTUAL", prediction_sheet.cell(2, 15).value)
        prediction_pdf = PdfReader(BytesIO(report_exports.build_pdf(prediction_bundle)))
        prediction_text = "\n".join(page.extract_text() or "" for page in prediction_pdf.pages)
        self.assertIn("Bukan Penjualan Aktual", prediction_text)

    def test_owner_report_page_has_read_only_downloads(self):
        with patch.object(reports.repository, "list_products", return_value=[]), \
             patch.object(reports.repository, "list_actual_sales", return_value=[]), \
             patch.object(reports.repository, "list_regression_snapshots", return_value=[]), \
             patch.object(reports.repository, "list_predictions", return_value=[]):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
            app.text_input[0].set_value(self.owner_name)
            app.text_input[1].set_value(self.password)
            app.button[0].click().run(timeout=30)
            app.radio[0].set_value("Laporan").run(timeout=30)
            self.assertTrue(any(element.value == "Laporan" for element in app.title))
            self.assertTrue(any("Belum ada hasil analisis regresi" in element.value for element in app.info))
            self.assertEqual(len(app.get("download_button")), 2)
            self.assertFalse(any(button.label in ("Tambah", "Simpan", "Hapus") for button in app.button))


if __name__ == "__main__":
    unittest.main()
