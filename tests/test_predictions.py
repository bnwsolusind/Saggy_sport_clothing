"""Unit tests untuk kalkulasi prediksi dan validasi input."""

import unittest
from decimal import Decimal
from unittest.mock import patch

from src.permissions import AuthorizationError
from src.services import predictions
from streamlit.testing.v1 import AppTest


class PredictionRenderTests(unittest.TestCase):
    def test_result_marker_and_indonesian_number_formatting(self):
        app = AppTest.from_string(
            """
from src.pages.predictions import _render_result
result = {
    "prediksi_kontinu": 194.080794,
    "prediksi_pembulatan": 194,
    "tahun": 2027,
    "bulan": 1,
    "nama_produk": "Baju Event/Komunitas",
    "jumlah_produksi": 1234,
    "jumlah_transaksi": 30,
    "persamaan_regresi": "Y = a + b1X1 + b2X2",
    "model_id": 1,
    "model_name": "Regresi Linear Berganda",
    "model_version": "test",
    "waktu_analisis": "2026-12-12",
    "prediksi_pada": "2026-12-12",
}
_render_result(result)
"""
        ).run()
        rendered = "\n".join(str(item.value) for item in app.markdown)
        rendered += "\n" + "\n".join(str(item.value) for item in app.caption)
        self.assertIn("1.234", rendered)
        self.assertIn("tidak mengubah data penjualan asli", rendered)


class PredictionCalculationTests(unittest.TestCase):
    def setUp(self):
        self.model = {
            "id": 41, "model_name": "Regresi Linear Berganda", "model_version": "test",
            "waktu_analisis": "2026-12-12 09:00:00", "konstanta_a": Decimal("0.5"),
            "koefisien_b1": Decimal("1.25"), "koefisien_b2": Decimal("-0.5"),
            "persamaan_regresi": "Y = 0.5 + 1.25X1 - 0.5X2",
        }
        self.patches = [
            patch.object(predictions.repository, "get_model", return_value=self.model),
            patch.object(predictions.repository, "list_products", return_value=[
                {"id": 3, "kode_produk": "JRS-3", "nama_produk": "Jersey Uji"},
            ]),
            patch.object(predictions.repository, "historical_ranges", return_value={
                "x1_min": 10, "x1_max": 100, "x2_min": 2, "x2_max": 20,
            }),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in self.patches:
            item.stop()

    def test_prediction_uses_latest_database_snapshot_and_preserves_decimal(self):
        result = predictions.calculate_prediction("admin", 3, 2027, 5, "17", "6", model_id=41)
        self.assertEqual(result["model_id"], 41)
        self.assertEqual(result["prediksi_kontinu"], Decimal("18.75"))
        self.assertEqual(result["prediksi_pembulatan"], 19)
        self.assertEqual(result["persamaan_regresi"], "Y = 0.5000000000 + 1.2500000000X1 − 0.5000000000X2")

    def test_half_up_rounding_and_prediction_above_production_warn_without_clamping(self):
        result = predictions.calculate_prediction("admin", 3, 2027, 5, 0, 0, model_id=41)
        self.assertEqual(result["prediksi_kontinu"], Decimal("0.50"))
        self.assertEqual(result["prediksi_pembulatan"], 1)
        self.assertTrue(any("melebihi jumlah produksi" in warning for warning in result["warnings"]))

    def test_negative_prediction_is_preserved_and_warned(self):
        self.model.update(konstanta_a=Decimal("0"), koefisien_b1=Decimal("-2"), koefisien_b2=Decimal("0"))
        result = predictions.calculate_prediction("admin", 3, 2027, 5, 10, 2, model_id=41)
        self.assertEqual(result["prediksi_kontinu"], Decimal("-20"))
        self.assertEqual(result["prediksi_pembulatan"], -20)
        self.assertTrue(any("Hasil model negatif" in warning for warning in result["warnings"]))

    def test_out_of_historical_range_warns_and_does_not_change_inputs(self):
        result = predictions.calculate_prediction("admin", 3, 2027, 5, 500, 50, model_id=41)
        self.assertEqual(result["jumlah_produksi"], 500)
        self.assertEqual(result["jumlah_transaksi"], 50)
        self.assertEqual(len([warning for warning in result["warnings"] if "rentang historis" in warning]), 2)

    def test_no_saved_model_and_bad_values_are_explicitly_rejected(self):
        with patch.object(predictions.repository, "get_model", return_value=None):
            with self.assertRaises(predictions.NoSavedModelError):
                predictions.calculate_prediction("admin", 3, 2027, 5, 10, 2, model_id=999)
        for values in (("", 2), (-1, 2), (1.5, 2), (1, "")):
            with self.subTest(values=values), self.assertRaises(ValueError):
                predictions.calculate_prediction("admin", 3, 2027, 5, *values, model_id=41)

    def test_event_product_january_2027_reference_prediction(self):
        model = {
            "id": 41, "model_name": "Regresi Linear Berganda", "model_version": "phase5",
            "waktu_analisis": "2026-12-12", "konstanta_a": Decimal("0.098304"),
            "koefisien_b1": Decimal("1.016205"), "koefisien_b2": Decimal("-0.308617"),
            "persamaan_regresi": "Y = ...",
        }
        product = {"id": 3, "kode_produk": "PRD-008", "nama_produk": "Baju Event/Komunitas"}
        with patch.object(predictions.repository, "get_model", return_value=model), \
             patch.object(predictions.repository, "list_products", return_value=[product]), \
             patch.object(predictions.repository, "historical_ranges", return_value={}):
            result = predictions.calculate_prediction("admin", 3, 2027, 1, 200, 30, model_id=41)
        self.assertEqual(result["nama_produk"], "Baju Event/Komunitas")
        self.assertEqual((result["tahun"], result["bulan"]), (2027, 1))
        self.assertEqual((result["jumlah_produksi"], result["jumlah_transaksi"]), (200, 30))
        self.assertAlmostEqual(float(result["prediksi_kontinu"]), 194.08, delta=0.01)
        self.assertEqual(result["prediksi_pembulatan"], 194)
        self.assertEqual(result["model_id"], 41)

    def test_owner_cannot_calculate_save_or_delete_through_service(self):
        with self.assertRaises(AuthorizationError):
            predictions.calculate_prediction("owner", 3, 2027, 5, 10, 2)
        with self.assertRaises(AuthorizationError):
            predictions.save_prediction(
                "owner", 9, product_id=3, year=2027, month=5, production=10, transactions=2,
            )
        with self.assertRaises(AuthorizationError):
            predictions.delete_prediction("owner", 1)

    def test_generate_batch_predictions_pairs_previous_month_for_12_months(self):
        model_3v = {
            "id": 99, "model_name": "Regresi Linear Berganda", "model_version": "ols-3v",
            "model_type": "3_variable", "waktu_analisis": "2026-12-13",
            "konstanta_a": Decimal("0"), "koefisien_b1": Decimal("1"),
            "koefisien_b2": Decimal("0.1"), "koefisien_b3": Decimal("0"),
            "persamaan_regresi": "Y = 0 + 1X1 + 0.1X2 + 0X3",
        }
        products_list = [{"id": 1, "kode_produk": "PRD-001", "nama_produk": "Kaos Custom"}]
        hist_sales = [
            {
                "produk_id": 1, "tahun": 2025, "bulan": m,
                "jumlah_produksi": m * 10,
                "jumlah_transaksi": m,
                "nilai_penjualan": Decimal(m * 10_000_000),
            }
            for m in range(1, 13)
        ]
        with patch.object(predictions.repository, "get_model", return_value=model_3v), \
             patch.object(predictions.repository, "list_products", return_value=products_list), \
             patch.object(predictions.repository, "historical_ranges", return_value={}), \
             patch.object(predictions.sales_service, "list_sales", return_value=hist_sales):
            batch = predictions.generate_batch_predictions("admin", 99, 2026, source_year=2025)

        self.assertEqual(batch["target_year"], 2026)
        self.assertEqual(batch["source_year"], 2025)
        self.assertEqual(len(batch["items"]), 12)
        self.assertEqual(batch["skipped"], [])
        # Januari 2026 memakai data Desember 2025: X1=120, X2=120 jt -> Y = 120 + 12 = 132
        jan = next(item for item in batch["items"] if item["bulan"] == 1)
        self.assertEqual(jan["source_month"], 12)
        self.assertEqual(jan["prediksi_pembulatan"], 132)
        # Februari 2026 memakai data Januari 2025: X1=10, X2=10 jt -> Y = 10 + 1 = 11
        feb = next(item for item in batch["items"] if item["bulan"] == 2)
        self.assertEqual(feb["source_month"], 1)
        self.assertEqual(feb["prediksi_pembulatan"], 11)
        self.assertEqual(batch["matrix"][0]["total"], batch["grand_total"])


if __name__ == "__main__":
    unittest.main()
