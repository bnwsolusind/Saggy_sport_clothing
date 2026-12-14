"""Uji laporan agregasi, filter, izin, dan format berkas."""

import unittest
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from openpyxl import load_workbook
from pypdf import PdfReader

from src.permissions import AuthorizationError
from src.services import report_exports, reports


def _row(year, month, product_id, code, name, x1, x2, y):
    return {
        "tahun": year, "bulan": month, "produk_id": product_id,
        "kode_produk": code, "nama_produk": name,
        "jumlah_produksi": x1, "jumlah_transaksi": x2, "jumlah_terjual": y,
        "data_scope": "research",
    }


class ReportServiceTests(unittest.TestCase):
    def setUp(self):
        self.products = [{
            "id": 1, "kode_produk": "JRS-1", "nama_produk": "Jersey Uji",
            "deskripsi": "Produk contoh untuk pengujian", "is_active": True,
            "created_at": datetime(2025, 1, 1), "updated_at": datetime(2025, 1, 2),
        }]
        self.sales_rows = [
            _row(2025, 1, 1, "JRS-1", "Jersey Uji", 10, 2, 9),
            _row(2025, 2, 1, "JRS-1", "Jersey Uji", 12, 3, 11),
            _row(2025, 2, 2, "KST-1", "Kaos Uji", 8, 4, 7),
        ]
        self.snapshot = {
            "id": 7, "created_by": 1, "analyzed_by": "admin", "model_name": "Regresi Linear Berganda",
            "model_version": "test-snapshot", "waktu_analisis": datetime(2026, 1, 2),
            "jumlah_observasi": 96, "train_mulai": date(2025, 1, 1), "train_selesai": date(2025, 9, 30),
            "test_mulai": date(2025, 10, 1), "test_selesai": date(2025, 12, 31),
            "jumlah_baris_latih": 72, "jumlah_baris_uji": 24, "konstanta_a": Decimal("0.1"),
            "koefisien_b1": Decimal("1.2"), "koefisien_b2": Decimal("-0.3"),
            "persamaan_regresi": "Y = 0.1 + 1.2X1 - 0.3X2", "r2": Decimal("0.99"),
            "adjusted_r2": Decimal("0.98"), "r2_test": Decimal("0.9"), "mae": Decimal("1.2"),
            "mse": Decimal("2.3"), "rmse": Decimal("1.5"), "mape": None,
            "details": {"inferensi_training": {"X1": {"koefisien": 1.2, "standard_error": 0.1,
                "t": 12.0, "p_value": 0.01, "ci_95_bawah": 1.0, "ci_95_atas": 1.4}},
                "titik_uji": [{"aktual": 9, "prediksi": 8.5}, {"aktual": 11, "prediksi": 10.5}]},
        }
        self.prediction = {
            "id": 5, "produk_id": 1, "kode_produk": "JRS-1", "nama_produk": "Jersey Uji",
            "tahun": 2026, "bulan": 3, "jumlah_produksi": 10, "jumlah_transaksi": 2,
            "prediksi_kontinu": Decimal("9.50000000000000000000"), "prediksi_pembulatan": 10,
            "model_id": 7, "model_name": "Regresi Linear Berganda", "model_version": "test-snapshot",
            "waktu_analisis": datetime(2026, 1, 2), "persamaan_regresi": "Y = 0.1 + 1.2X1 - 0.3X2",
            "created_by": 1, "predicted_by": "admin", "prediksi_pada": datetime(2026, 2, 1),
        }
        self.patches = [
            patch.object(reports.repository, "list_products", return_value=self.products),
            patch.object(reports.repository, "list_actual_sales", return_value=self.sales_rows),
            patch.object(reports.repository, "list_regression_snapshots", return_value=[self.snapshot]),
            patch.object(reports.repository, "list_predictions", return_value=[self.prediction]),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in self.patches:
            item.stop()

    def test_research_operational_prediction_scope_split_and_filter(self):
        research = self.sales_rows[0]
        operasional = {**research, "produk_id": 2, "kode_produk": "KST-1", "nama_produk": "Kaos Uji",
                       "tahun": 2026, "bulan": 1, "data_scope": "operasional"}
        with patch.object(reports.repository, "list_actual_sales", return_value=[research, operasional]):
            bundle = reports.build_report("owner")
        scope = {row["data_scope"]: row for row in bundle["scope_summary"]}
        self.assertEqual(scope["research"]["jumlah_terjual"], research["jumlah_terjual"])
        self.assertEqual(scope["operasional"]["jumlah_terjual"], operasional["jumlah_terjual"])
        self.assertEqual(bundle["scope_totals"]["research"]["jumlah_terjual"], research["jumlah_terjual"])
        self.assertEqual(bundle["scope_totals"]["operasional"]["jumlah_terjual"], operasional["jumlah_terjual"])
        self.assertEqual(bundle["prediction_count"], 1)

        pdf = PdfReader(BytesIO(report_exports.build_pdf(bundle)))
        pdf_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        self.assertNotIn("Pemisahan Research, Operasional", pdf_text)
        self.assertIn("Prediksi Penjualan", pdf_text)
        workbook = load_workbook(BytesIO(report_exports.build_excel(bundle)), data_only=True)
        self.assertNotIn("Ringkasan Ruang Lingkup", workbook.sheetnames)
        self.assertIn("Prediksi Penjualan", workbook.sheetnames)

        with patch.object(reports.repository, "list_actual_sales", return_value=[research, operasional]) as actual:
            reports.build_report("owner", data_scope="operasional")
        actual.assert_called_once_with(start_period=None, end_period=None, product_id=None, data_scope="operasional")

    def test_filtered_aggregates_and_snapshot_values_are_preserved(self):
        with patch.object(reports.repository, "list_actual_sales", return_value=self.sales_rows[:1]) as actual:
            bundle = reports.build_report(
                "owner", start_date=date(2025, 1, 1), end_date=date(2025, 1, 31), product_id=1,
            )
        actual.assert_called_once_with(
            start_period=(2025, 1), end_period=(2025, 1), product_id=1, data_scope=None,
        )
        self.assertEqual(bundle["actual_totals"], {
            "jumlah_produksi": 10, "jumlah_transaksi": 2, "jumlah_terjual": 9,
        })
        self.assertEqual(bundle["monthly_summary"][0]["jumlah_terjual"], 9)
        self.assertEqual(bundle["product_summary"][0]["nama_produk"], "Jersey Uji")
        self.assertEqual(bundle["regression_snapshot"]["id"], 7)
        self.assertEqual(bundle["regression_snapshot"]["r2"], Decimal("0.99"))
        self.assertEqual(bundle["predictions"][0]["model_id"], 7)

    def test_bad_period_and_owner_write_action_are_rejected(self):
        with self.assertRaises(ValueError):
            reports.build_report("admin", start_date=date(2025, 3, 1), end_date=date(2025, 1, 1))
        with self.assertRaises(AuthorizationError):
            reports.build_report("guest")
        with self.assertRaises(AuthorizationError):
            reports.export_pdf("guest", {})
        with patch("src.services.report_exports.build_excel", return_value=b"xlsx"):
            self.assertEqual(reports.export_excel("owner", {}), b"xlsx")
        with patch("src.services.report_exports.build_pdf", return_value=b"pdf"):
            self.assertEqual(reports.export_pdf("admin", {}), b"pdf")

    def test_no_snapshot_or_predictions_exports_clear_empty_state(self):
        with patch.object(reports.repository, "list_regression_snapshots", return_value=[]), \
             patch.object(reports.repository, "list_predictions", return_value=[]):
            bundle = reports.build_report("owner")
        self.assertIsNone(bundle["regression_snapshot"])
        self.assertEqual(bundle["predictions"], [])
        pdf = PdfReader(BytesIO(report_exports.build_pdf(bundle)))
        pdf_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        self.assertIn("Belum ada snapshot regresi tersimpan", pdf_text)
        self.assertIn("Belum ada riwayat prediksi", pdf_text)

    def test_excel_has_original_and_scope_sheets_and_keeps_numeric_values_numeric(self):
        bundle = reports.build_report("admin")
        workbook = load_workbook(BytesIO(report_exports.build_excel(bundle)), data_only=True)
        self.assertEqual(workbook.sheetnames, [
            "Data Produk", "Penjualan Aktual", "Rekap Bulanan", "Rekap Produk",
            "Analisis Regresi", "Prediksi Penjualan",
        ])
        actual_sheet = workbook["Penjualan Aktual"]
        self.assertEqual(actual_sheet.cell(2, 5).value, 10)
        self.assertIsInstance(actual_sheet.cell(2, 5).value, int)
        prediction_sheet = workbook["Prediksi Penjualan"]
        self.assertIsInstance(prediction_sheet.cell(2, 9).value, float)
        self.assertIn("PREDIKSI", prediction_sheet.cell(2, 15).value)
        self.assertEqual(actual_sheet.freeze_panes, "A2")
        self.assertTrue(actual_sheet.auto_filter.ref)

    def test_pdf_opens_and_contains_distinct_report_sections(self):
        pdf = PdfReader(BytesIO(report_exports.build_pdf(reports.build_report("admin"))))
        self.assertGreaterEqual(len(pdf.pages), 1)
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        for section in ("Data Produk", "Penjualan Aktual", "Rekapitulasi per Bulan",
                        "Analisis Regresi", "Prediksi Penjualan", "Bukan Penjualan Aktual"):
            self.assertIn(section, text)


if __name__ == "__main__":
    unittest.main()
