import csv
import unittest
from pathlib import Path

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from src.pages.regression import _interpretation
from src.services.regression import (
    RegressionDataError,
    calculate_mape,
    fit_regression,
    validate_historical_rows,
)


def phase1_rows():
    path = Path(__file__).resolve().parents[1] / "data" / "data_penelitian.csv"
    with path.open(encoding="utf-8-sig", newline="") as file:
        source = list(csv.DictReader(file))
    month_names = {
        "Januari": 1, "Februari": 2, "Maret": 3, "April": 4,
        "Mei": 5, "Juni": 6, "Juli": 7, "Agustus": 8,
        "September": 9, "Oktober": 10, "November": 11, "Desember": 12,
    }
    product_ids = {name: index for index, name in enumerate(dict.fromkeys(r["nama_produk"] for r in source), 1)}
    rows = []
    for row in source:
        month, year = row["bulan"].rsplit(" ", 1)
        rows.append({
            "produk_id": product_ids[row["nama_produk"]],
            "nama_produk": row["nama_produk"],
            "tahun": int(year),
            "bulan": month_names[month],
            "jumlah_produksi": int(row["X1 (Jumlah Produksi)"]),
            "jumlah_transaksi": int(row["X2 (Jumlah Transaksi)"]),
            "jumlah_terjual": int(row["Y (Jumlah Produk Terjual)"]),
        })
    return rows


class RegressionCalculationTests(unittest.TestCase):
    def test_real_phase1_observations_use_time_split_and_equation(self):
        rows = phase1_rows()
        result = fit_regression(rows)
        self.assertEqual(result["jumlah_observasi"], 96)
        self.assertEqual((result["jumlah_baris_latih"], result["jumlah_baris_uji"]), (72, 24))
        self.assertEqual(result["train_mulai"].isoformat(), "2025-01-01")
        self.assertEqual(result["train_selesai"].isoformat(), "2025-09-30")
        self.assertEqual(result["test_mulai"].isoformat(), "2025-10-01")
        self.assertEqual(result["test_selesai"].isoformat(), "2025-12-31")
        self.assertEqual(result["details"]["testing_months"], ["2025-10", "2025-11", "2025-12"])
        point = result["details"]["titik_uji"][0]
        equation_prediction = (
            result["konstanta_a"]
            + result["koefisien_b1"] * point["jumlah_produksi"]
            + result["koefisien_b2"] * point["jumlah_transaksi"]
        )
        self.assertAlmostEqual(point["prediksi"], equation_prediction, places=7)
        self.assertIn("X1", result["persamaan_regresi"])
        self.assertIn("X2", result["persamaan_regresi"])

    def test_compute_current_analysis_reads_dynamic_scope(self):
        from unittest.mock import patch
        from src.services import regression

        with patch("src.services.regression.sales_service.list_sales", return_value=[]) as list_sales, \
             patch("src.services.regression.fit_regression", return_value={}):
            regression.compute_current_analysis("admin")
        list_sales.assert_called_once_with("admin", data_scope=None)

    def test_dynamic_arbitrary_dataset_computes_ols_without_fixed_row_or_year_limits(self):
        rows = [
            {"produk_id": 1, "nama_produk": "Produk A", "tahun": 2026, "bulan": 1, "jumlah_produksi": 10, "jumlah_transaksi": 2, "jumlah_terjual": 12, "data_scope": "operasional"},
            {"produk_id": 2, "nama_produk": "Produk B", "tahun": 2026, "bulan": 1, "jumlah_produksi": 20, "jumlah_transaksi": 5, "jumlah_terjual": 25, "data_scope": "research"},
            {"produk_id": 1, "nama_produk": "Produk A", "tahun": 2026, "bulan": 2, "jumlah_produksi": 15, "jumlah_transaksi": 3, "jumlah_terjual": 18, "data_scope": "operasional"},
            {"produk_id": 2, "nama_produk": "Produk B", "tahun": 2026, "bulan": 2, "jumlah_produksi": 30, "jumlah_transaksi": 6, "jumlah_terjual": 36, "data_scope": "operasional"},
            {"produk_id": 1, "nama_produk": "Produk A", "tahun": 2026, "bulan": 3, "jumlah_produksi": 25, "jumlah_transaksi": 4, "jumlah_terjual": 29, "data_scope": "operasional"},
            {"produk_id": 2, "nama_produk": "Produk B", "tahun": 2026, "bulan": 3, "jumlah_produksi": 40, "jumlah_transaksi": 8, "jumlah_terjual": 48, "data_scope": "operasional"},
            {"produk_id": 1, "nama_produk": "Produk A", "tahun": 2026, "bulan": 4, "jumlah_produksi": 18, "jumlah_transaksi": 3, "jumlah_terjual": 21, "data_scope": "operasional"},
            {"produk_id": 2, "nama_produk": "Produk B", "tahun": 2026, "bulan": 4, "jumlah_produksi": 35, "jumlah_transaksi": 7, "jumlah_terjual": 42, "data_scope": "operasional"},
        ]
        result = fit_regression(rows)
        self.assertEqual(result["jumlah_observasi"], 8)
        self.assertEqual((result["jumlah_baris_latih"], result["jumlah_baris_uji"]), (6, 2))
        self.assertAlmostEqual(result["konstanta_a"], 0.0, places=5)
        self.assertAlmostEqual(result["koefisien_b1"], 1.0, places=5)
        self.assertAlmostEqual(result["koefisien_b2"], 1.0, places=5)

    def test_interpretation_states_statistical_relation_and_testing_period(self):
        result = {
            "koefisien_b1": 1.0,
            "koefisien_b2": -1.0,
            "r2_test": 0.99,
        }
        interpretation = "\n".join(_interpretation(result))
        self.assertIn("estimasi statistik", interpretation)
        self.assertIn("seluruh periode yang tersedia", interpretation)

        from datetime import date
        result_with_dates = {**result, "test_mulai": date(2026, 4, 1), "test_selesai": date(2026, 6, 30)}
        interpretation_dated = "\n".join(_interpretation(result_with_dates))
        self.assertIn("periode April–Juni 2026", interpretation_dated)

    def test_phase1_matches_phase5_reference_values(self):
        result = fit_regression(phase1_rows())
        expected = {
            "konstanta_a": 0.098304,
            "koefisien_b1": 1.016205,
            "koefisien_b2": -0.308617,
            "r2_train": 0.999807,
            "adjusted_r2": 0.999802,
            "r2_test": 0.998958,
            "mae": 1.922891,
            "mse": 15.459748,
            "rmse": 3.931889,
            "mape": 3.497876,
        }
        for key, target in expected.items():
            with self.subTest(metric=key):
                self.assertAlmostEqual(result[key], target, places=6)
        self.assertIn("X1", result["persamaan_regresi"])
        self.assertIn("X2", result["persamaan_regresi"])

    def test_test_metrics_match_independent_metric_calculation(self):
        result = fit_regression(phase1_rows())
        points = result["details"]["titik_uji"]
        actual = np.asarray([row["aktual"] for row in points])
        predicted = np.asarray([row["prediksi"] for row in points])
        self.assertAlmostEqual(result["r2_test"], r2_score(actual, predicted), places=12)
        self.assertAlmostEqual(result["mae"], mean_absolute_error(actual, predicted), places=12)
        self.assertAlmostEqual(result["mse"], mean_squared_error(actual, predicted), places=12)
        self.assertAlmostEqual(result["rmse"], np.sqrt(mean_squared_error(actual, predicted)), places=12)
        self.assertAlmostEqual(result["mape"], calculate_mape(actual, predicted), places=12)
        self.assertIn("X1 — Jumlah Produksi", result["details"]["inferensi_training"])
        self.assertIn("ci_95_bawah", result["details"]["inferensi_training"]["X2 — Jumlah Transaksi"])

    def test_invalid_missing_non_numeric_and_duplicate_rows_are_reported(self):
        rows = phase1_rows()
        missing = [dict(row) for row in rows]
        missing[0]["jumlah_transaksi"] = None
        with self.assertRaisesRegex(RegressionDataError, "tidak valid"):
            validate_historical_rows(missing)
        non_numeric = [dict(row) for row in rows]
        non_numeric[0]["jumlah_terjual"] = "bukan angka"
        with self.assertRaises(RegressionDataError):
            validate_historical_rows(non_numeric)
        with self.assertRaisesRegex(RegressionDataError, "duplikat"):
            validate_historical_rows(rows + [dict(rows[0])])

    def test_mape_is_unavailable_when_any_actual_is_zero(self):
        self.assertIsNone(calculate_mape([0, 10], [1, 9]))
        self.assertIsNone(calculate_mape([], []))
        self.assertAlmostEqual(calculate_mape([10, 20], [9, 22]), 10.0)


if __name__ == "__main__":
    unittest.main()
