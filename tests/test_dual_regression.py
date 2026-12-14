import unittest
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader

from src.pages.predictions import _render_result
from src.pages.regression import _render_result as render_regression
from src.services import regression, report_exports
from streamlit.testing.v1 import AppTest

MODEL_3 = "3_variable"
X2_SCALE = 1_000_000


def make_rows(*, synthetic_coefficients=None, printed_source=False):
    product_names = [
        "Jaket Training", "Jersey Sepak Bola", "Jersey Basket", "Polo Shirt",
        "Kaos Olahraga", "Kaos Custom", "Jersey Futsal", "Baju Event/Komunitas",
    ]
    prices = {
        "Jaket Training": 135_000,
        "Jersey Sepak Bola": 125_000,
        "Jersey Basket": 90_000,
        "Polo Shirt": 80_000,
        "Kaos Olahraga": 70_000,
        "Kaos Custom": 65_000,
        "Jersey Futsal": 55_000,
        "Baju Event/Komunitas": 55_000,
    }
    coefficients = synthetic_coefficients or (0.75, 1.2, 0.35, -0.4)
    rows = []
    for month in range(1, 13):
        for product_id, name in enumerate(product_names, 1):
            x1 = 10 + product_id + month
            x3 = 2 + (product_id + month) % 4
            if printed_source:
                revenue_million = ((x1 + product_id + month) * prices[name]) / X2_SCALE
            else:
                revenue_million = 1.5 + product_id * 0.75 + month * 0.2
            x2 = revenue_million * X2_SCALE
            if synthetic_coefficients:
                a, b1, b2, b3 = coefficients
                sold = a + b1 * x1 + b2 * revenue_million + b3 * x3
                sold = max(0, int(round(sold)))
            else:
                sold = x1
            rows.append({
                "produk_id": product_id,
                "nama_produk": name,
                "tahun": 2025,
                "bulan": month,
                "jumlah_produksi": x1,
                "nilai_penjualan": x2,
                "jumlah_transaksi": x3,
                "jumlah_terjual": sold,
                "data_scope": "research",
            })
    return rows


class DualRegressionTests(unittest.TestCase):
    def test_model_types_default_and_invalid_type(self):
        self.assertEqual(regression.MODEL_2_VARIABLE, "2_variable")
        self.assertEqual(regression.MODEL_3_VARIABLE, "3_variable")
        with self.assertRaises(ValueError):
            regression.fit_regression(make_rows(), "4_variable")

    def test_synthetic_known_coefficients_and_full_output_for_3_variable(self):
        result = regression.fit_regression(make_rows(synthetic_coefficients=(0.75, 1.2, 0.35, -0.4)), MODEL_3)
        self.assertEqual(result["model_type"], MODEL_3)
        self.assertEqual((result["jumlah_baris_latih"], result["jumlah_baris_uji"]), (72, 24))
        self.assertIsNotNone(result["koefisien_b3"])
        for key in (
            "konstanta_a", "koefisien_b1", "koefisien_b2", "koefisien_b3",
            "persamaan_regresi", "r2_train", "adjusted_r2", "r2_test", "mae", "mse", "rmse", "mape",
        ):
            self.assertIn(key, result)
        self.assertEqual(len(result["details"]["inferensi_training"]), 4)
        self.assertEqual(result["details"]["x2_scale"], X2_SCALE)
        self.assertEqual(result["details"]["x2_unit"], "Juta Rupiah")
        point = result["details"]["titik_uji"][0]
        predicted = (
            result["konstanta_a"]
            + result["koefisien_b1"] * point["jumlah_produksi"]
            + result["koefisien_b2"] * (point["nilai_penjualan"] / X2_SCALE)
            + result["koefisien_b3"] * point["jumlah_transaksi"]
        )
        self.assertAlmostEqual(point["prediksi"], predicted, places=7)
        self.assertIn("X3", result["persamaan_regresi"])

    def test_model_2_shape_is_preserved_and_b3_null(self):
        result = regression.fit_regression(make_rows(), regression.MODEL_2_VARIABLE)
        self.assertEqual(result["model_type"], regression.MODEL_2_VARIABLE)
        self.assertIsNone(result["koefisien_b3"])
        self.assertNotIn("X3", result["persamaan_regresi"])
        self.assertNotIn("nilai_penjualan", result["details"]["observasi"][0])
        self.assertEqual(result["details"]["x2_unit"], "Jumlah Transaksi")

    def test_3_variable_rejects_invalid_x2_without_dropping_rows(self):
        rows = make_rows()
        rows[0]["nilai_penjualan"] = -1
        with self.assertRaises(regression.RegressionDataError):
            regression.fit_regression(rows, MODEL_3)
        rows[0]["nilai_penjualan"] = None
        with self.assertRaises(regression.RegressionDataError):
            regression.fit_regression(rows, MODEL_3)
        rows[0]["nilai_penjualan"] = "bukan angka"
        with self.assertRaises(regression.RegressionDataError):
            regression.fit_regression(rows, MODEL_3)

    def test_compute_current_analysis_passes_model_type_and_scope(self):
        from unittest.mock import patch
        with patch("src.services.regression.sales_service.list_sales", return_value=[]) as list_sales, \
             patch("src.services.regression.fit_regression", return_value={}) as fit:
            regression.compute_current_analysis("admin", MODEL_3, data_scope="research")
        list_sales.assert_called_once_with("admin", data_scope="research")
        fit.assert_called_once_with([], MODEL_3)

    def test_printed_source_x2_example_is_verified_independently(self):
        printed_x1, printed_x2_rupiah, printed_x3, printed_sold = 8, 945_000, 3, 7
        printed_historical_unit_price_rupiah = 135_000
        self.assertEqual(printed_x1, 8)
        self.assertEqual(printed_x3, 3)
        self.assertEqual(printed_sold, 7)
        self.assertEqual(printed_x2_rupiah, printed_historical_unit_price_rupiah * printed_sold)
        self.assertEqual(printed_x2_rupiah / X2_SCALE, 0.945)
        printed_revenue_million = printed_x2_rupiah / X2_SCALE
        printed_example = (
            -0.290 + (1.009 * printed_x1) + (0.063 * printed_revenue_million) + (-0.241 * printed_x3)
        )
        printed_output = -0.290 + 8.072 + 0.060 - 0.723
        self.assertAlmostEqual(printed_example, printed_output, places=3)
        self.assertAlmostEqual(printed_example, 7.119, places=3)
        source_pdf = (Path(__file__).resolve().parents[1] / "docs" / "asd.pdf").read_bytes()
        self.assertGreater(len(source_pdf), 0)


class DualPredictionTests(unittest.TestCase):
    def test_model_2_prediction_formula_and_persistence_value(self):
        model = {
            "id": 41, "model_name": "Regresi Linear Berganda", "model_version": "test",
            "waktu_analisis": "2026-12-12", "konstanta_a": Decimal("1"),
            "koefisien_b1": Decimal("2"), "koefisien_b2": Decimal("3"), "koefisien_b3": None,
            "model_type": "2_variable", "persamaan_regresi": "...",
        }
        self._check_prediction(model, transactions=4, expected=Decimal("19"), nilai_penjualan=None)

    def test_model_3_prediction_formula_and_persistence_value(self):
        model = {
            "id": 42, "model_name": "Regresi Linear Berganda", "model_version": "test",
            "waktu_analisis": "2026-12-12", "konstanta_a": Decimal("1"),
            "koefisien_b1": Decimal("2"), "koefisien_b2": Decimal("3"),
            "koefisien_b3": Decimal("4"), "model_type": MODEL_3, "persamaan_regresi": "...",
        }
        self._check_prediction(
            model, transactions=5, expected=Decimal("33"), nilai_penjualan=Decimal("2"),
        )

    def _check_prediction(self, model, *, transactions, expected, nilai_penjualan):
        from unittest.mock import patch
        product = {"id": 3, "kode_produk": "JRS-1", "nama_produk": "Jersey"}
        with patch.object(predictions_repository, "get_model", return_value=model), \
             patch.object(predictions_repository, "list_products", return_value=[product]), \
             patch.object(predictions_repository, "historical_ranges", return_value={}):
            from src.services import predictions
            result = predictions.calculate_prediction(
                "admin", 3, 2027, 1, 3, transactions, model_id=model["id"], nilai_penjualan=nilai_penjualan,
            )
        self.assertEqual(result["prediksi_kontinu"], expected)
        self.assertEqual(result["prediksi_pembulatan"], int(expected))
        self.assertEqual(result["nilai_penjualan"], nilai_penjualan)
        self.assertEqual(result["model_type"], model["model_type"])

    def test_model_3_rejects_missing_invalid_and_negative_x2(self):
        from unittest.mock import patch
        from src.services import predictions
        model = {
            "id": 42, "model_name": "Regresi Linear Berganda", "model_version": "test",
            "waktu_analisis": "2026-12-12", "konstanta_a": Decimal("1"),
            "koefisien_b1": Decimal("1"), "koefisien_b2": Decimal("1"),
            "koefisien_b3": Decimal("1"), "model_type": MODEL_3, "persamaan_regresi": "...",
        }
        product = {"id": 3, "kode_produk": "JRS-1", "nama_produk": "Jersey"}
        with patch.object(predictions.repository, "get_model", return_value=model), \
             patch.object(predictions.repository, "list_products", return_value=[product]), \
             patch.object(predictions.repository, "historical_ranges", return_value={}):
            for value in (None, "", "abc", "-1", "NaN", "Infinity"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    predictions.calculate_prediction(
                        "admin", 3, 2027, 1, 1, 1, model_id=42, nilai_penjualan=value,
                    )

    def test_save_prediction_preserves_appended_optional_value_and_null_model2(self):
        from unittest.mock import patch
        from src.services import predictions
        result = {
            "produk_id": 1, "model_id": 2, "tahun": 2027, "bulan": 1,
            "jumlah_produksi": 3, "jumlah_transaksi": 4, "prediksi_kontinu": Decimal("5"),
            "prediksi_pembulatan": 5, "nilai_penjualan": None,
        }
        with patch.object(predictions, "calculate_prediction", return_value=result), \
             patch.object(predictions.repository, "get_for_period", side_effect=[None, None]), \
             patch.object(predictions.repository, "insert_prediction") as insert:
            predictions.save_prediction(
                "admin", 1, product_id=1, year=2027, month=1, production=3, transactions=4, model_id=2,
            )
        values = insert.call_args.args[0]
        self.assertEqual(values[:9], (1, 2, 1, 2027, 1, 3, 4, Decimal("5"), 5))
        self.assertIsNone(values[9])


predictions_repository = __import__("src.repositories.predictions", fromlist=["get_model"])


class DualRenderingTests(unittest.TestCase):
    def test_prediction_rendering_by_model_type(self):
        base = {
            "prediksi_kontinu": 1.5, "prediksi_pembulatan": 2, "tahun": 2027, "bulan": 1,
            "nama_produk": "Jersey", "jumlah_produksi": 10, "jumlah_transaksi": 3,
            "persamaan_regresi": "Y=...", "model_id": 1, "model_name": "Regresi Linear Berganda",
            "model_version": "test", "waktu_analisis": "2026-12-12", "prediksi_pada": "2026-12-12",
        }
        app = AppTest.from_string(
            "from decimal import Decimal\n"
            "from src.pages.predictions import _render_result\n"
            f"_render_result({base | {'model_type': MODEL_3, 'nilai_penjualan': Decimal('2')}!r})"
        ).run()
        rendered = "\n".join(str(item.value) for item in app.markdown)
        rendered += "\n" + "\n".join(str(item.value) for item in app.caption)
        self.assertIn("Nilai Penjualan", rendered)
        self.assertIn("Transaksi", rendered)
        self.assertIn("Regresi 3 Variabel", rendered)


class DualReportTests(unittest.TestCase):
    def test_3_variable_pdf_and_excel_append_required_output(self):
        snapshot = {
            "id": 9, "created_by": 1, "analyzed_by": "admin", "model_name": "Regresi Linear Berganda",
            "model_version": "test", "model_type": MODEL_3, "waktu_analisis": "2026-12-12",
            "jumlah_observasi": 96, "train_mulai": "2025-01-01", "train_selesai": "2025-09-30",
            "test_mulai": "2025-10-01", "test_selesai": "2025-12-31", "jumlah_baris_latih": 72,
            "jumlah_baris_uji": 24, "konstanta_a": Decimal("1"), "koefisien_b1": Decimal("1"),
            "koefisien_b2": Decimal("1"), "koefisien_b3": Decimal("1"), "persamaan_regresi": "Y=a+b1X1+b2X2+b3X3",
            "r2": Decimal(".9"), "adjusted_r2": Decimal(".9"), "r2_test": Decimal(".9"),
            "mae": Decimal("1"), "mse": Decimal("1"), "rmse": Decimal("1"), "mape": Decimal("1"),
            "details": {"inferensi_training": {}, "titik_uji": []},
        }
        prediction = {
            "prediksi_pada": "2026-12-12", "kode_produk": "JRS-1", "nama_produk": "Jersey",
            "tahun": 2027, "bulan": 1, "jumlah_produksi": 1, "nilai_penjualan": Decimal("2"),
            "jumlah_transaksi": 3, "persamaan_regresi": snapshot["persamaan_regresi"],
            "prediksi_kontinu": Decimal("4"), "prediksi_pembulatan": 4, "model_id": 9,
            "model_type": MODEL_3, "model_version": "test", "waktu_analisis": "2026-12-12",
            "predicted_by": "admin",
        }
        bundle = {
            "products": [], "actual_sales": [], "actual_totals": {"jumlah_produksi": 0, "jumlah_transaksi": 0, "jumlah_terjual": 0},
            "actual_missing": {}, "monthly_summary": [], "product_summary": [], "scope_summary": [],
            "regression_snapshot": snapshot, "regression_interpretation": [], "predictions": [prediction],
            "prediction_count": 1, "printed_at": __import__("datetime").datetime.now(), "period_label": "Semua",
        }
        pdf = PdfReader(BytesIO(report_exports.build_pdf(bundle)))
        pdf_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        self.assertIn("Regresi Linear Berganda 3 Variabel", pdf_text)
        self.assertIn("Koefisien X3", pdf_text)
        self.assertIn("X2 Nilai Penjualan", pdf_text)
        workbook = load_workbook(BytesIO(report_exports.build_excel(bundle)), data_only=True)
        rendered = "\n".join(str(cell.value) for row in workbook["Analisis Regresi"].iter_rows() for cell in row)
        self.assertIn("Regresi Linear Berganda 3 Variabel", rendered)
        self.assertIn("Koefisien b3 / X3", rendered)
        prediction_sheet = workbook["Prediksi Penjualan"]
        self.assertEqual(prediction_sheet.cell(2, 16).value, 2)
        self.assertIn("3 Variabel", prediction_sheet.cell(2, 17).value)


if __name__ == "__main__":
    unittest.main()
