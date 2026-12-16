"""Regression checks for one selected dataset, using the real research CSV."""

import csv
from pathlib import Path
import unittest
from unittest.mock import patch

from src.services import regression
from src.permissions import AuthorizationError, require_permission


ROOT = Path(__file__).resolve().parents[1]
MONTHS = {
    name: number for number, name in enumerate(
        ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"),
        start=1,
    )
}


def research_rows():
    rows = []
    product_ids = {}
    with (ROOT / "data" / "data_penelitian.csv").open(encoding="utf-8-sig", newline="") as source:
        for record in csv.DictReader(source):
            year_text, year = record["bulan"].split()
            product = record["nama_produk"]
            product_ids.setdefault(product, len(product_ids) + 1)
            rows.append({
                "produk_id": product_ids[product],
                "nama_produk": product,
                "tahun": int(year),
                "bulan": MONTHS[year_text],
                "jumlah_produksi": int(record["X1 (Jumlah Produksi)"]),
                "jumlah_transaksi": int(record["X2 (Jumlah Transaksi)"]),
                "jumlah_terjual": int(record["Y (Jumlah Produk Terjual)"]),
                "data_scope": "research",
            })
    return rows


class SelectedRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = research_rows()

    def test_research_csv_has_96_rows_and_fits_without_holdout(self):
        self.assertEqual(len(self.rows), 96)
        result = regression.fit_regression(self.rows, regression.MODEL_2_VARIABLE)
        self.assertEqual(result["jumlah_observasi"], 96)
        self.assertEqual(result["jumlah_data_analisis"], 96)
        self.assertEqual(result["jumlah_baris_latih"], 0)
        self.assertEqual(result["jumlah_baris_uji"], 0)
        self.assertIsNone(result["r2_test"])
        self.assertEqual(result["details"]["evaluation_mode"], "selected_data_in_sample")
        self.assertEqual(len(result["details"]["titik_analisis"]), 96)

    @patch("src.services.regression.sales_service.list_sales")
    def test_period_and_product_filters_reach_analysis_using_all_rows(self, list_sales):
        list_sales.return_value = self.rows
        chosen_products = [1, 2]
        result = regression.compute_current_analysis(
            "admin", regression.MODEL_2_VARIABLE,
            period_start=(2025, 1), period_end=(2025, 3), product_ids=chosen_products,
        )
        self.assertEqual(result["jumlah_observasi"], 6)
        self.assertEqual(result["details"]["product_ids"], chosen_products)
        self.assertEqual(result["details"]["period_start"], [2025, 1])
        self.assertEqual(result["details"]["period_end"], [2025, 3])
        self.assertEqual(result["details"]["data_scope"], "all")
        list_sales.assert_called_once_with("admin")

    def test_empty_selection_is_rejected(self):
        with self.assertRaises(regression.RegressionDataError):
            regression.fit_regression([], regression.MODEL_2_VARIABLE)

    def test_mape_is_undefined_when_actual_y_is_zero(self):
        self.assertIsNone(regression.calculate_mape([0], [1]))

    def test_owner_cannot_execute_regression(self):
        with self.assertRaises(PermissionError):
            regression.compute_current_analysis("owner", regression.MODEL_2_VARIABLE)

    def test_owner_cannot_save_analysis(self):
        with self.assertRaises(PermissionError):
            regression.save_analysis_result("owner", 1, {})

    def test_analysis_name_is_required_and_limited_to_120_characters(self):
        with self.assertRaisesRegex(ValueError, "Nama analisis wajib diisi"):
            regression.save_analysis_result("admin", 1, {}, analysis_name=" ")
        with self.assertRaisesRegex(ValueError, "maksimal 120"):
            regression.save_analysis_result("admin", 1, {}, analysis_name="A" * 121)

    def test_owner_access_matches_thesis(self):
        for action in ("view_dashboard", "view_reports", "download_reports"):
            require_permission("owner", action)
        for action in (
            "view_products", "view_sales", "view_regression", "view_predictions",
            "create_product", "update_sale", "run_regression", "create_prediction", "delete_prediction",
        ):
            with self.assertRaises(AuthorizationError):
                require_permission("owner", action)


if __name__ == "__main__":
    unittest.main()
