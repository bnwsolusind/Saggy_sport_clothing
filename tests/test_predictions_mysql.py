"""Uji integrasi PHASE 6 terhadap MariaDB dan Streamlit."""

import os
import unittest
import uuid
from pathlib import Path

from src.auth import create_user
from src.db import get_db_connection
from src.permissions import AuthorizationError
from src.repositories.predictions import delete_for_test, list_products
from src.repositories.regression import delete_result_for_test
from src.services import predictions, regression
from streamlit.testing.v1 import AppTest


@unittest.skipUnless(os.getenv("RUN_MYSQL_INTEGRATION") == "1", "uji MariaDB opsional")
class PredictionMariaDBTests(unittest.TestCase):
    def setUp(self):
        suffix = uuid.uuid4().hex[:10]
        self.admin_name = "prediction_admin_" + suffix
        self.owner_name = "prediction_owner_" + suffix
        self.password = "Prediction-test-password-2026!"
        self.admin_id = create_user(self.admin_name, self.password, "admin")
        self.owner_id = create_user(self.owner_name, self.password, "owner")
        model = regression.run_and_save("admin", self.admin_id)
        self.model_id = model["id"]
        self.product = list_products()[0]
        self.prediction_id = None
        self.year = 2098
        self.month = 11

    def tearDown(self):
        if self.prediction_id is not None:
            delete_for_test(self.prediction_id)
        if getattr(self, "model_id", None) is not None:
            delete_result_for_test(self.model_id)
        connection = get_db_connection()
        try:
            cur = connection.cursor()
            cur.execute("DELETE FROM users WHERE id IN (%s,%s)", (self.admin_id, self.owner_id))
            connection.commit()
            cur.close()
        finally:
            connection.close()

    def _save(self, **overrides):
        values = {
            "product_id": self.product["id"], "year": self.year, "month": self.month,
            "production": 200, "transactions": 10, "model_id": self.model_id,
        }
        values.update(overrides)
        return predictions.save_prediction("admin", self.admin_id, **values)

    def test_snapshot_calculation_persistence_duplicate_update_and_permissions(self):
        model = predictions.latest_model("owner")
        self.assertEqual(model["id"], self.model_id)
        preview = predictions.calculate_prediction(
            "admin", self.product["id"], self.year, self.month, 200, 10, model_id=self.model_id,
        )
        self.assertEqual(preview["model_id"], self.model_id)
        self.assertEqual(preview["prediksi_pembulatan"], round(float(preview["prediksi_kontinu"])))
        saved = self._save()
        self.prediction_id = saved["id"]
        self.assertEqual(saved["model_id"], self.model_id)
        self.assertEqual(int(saved["created_by"]), self.admin_id)
        self.assertEqual(int(saved["jumlah_produksi"]), 200)
        self.assertEqual(predictions.get_prediction_for_period("owner", self.product["id"], self.year, self.month)["id"], self.prediction_id)
        self.assertTrue(any(row["id"] == self.prediction_id for row in predictions.list_predictions("owner")))
        with self.assertRaises(predictions.DuplicatePredictionError):
            self._save(production=201)
        updated = self._save(production=201, replace_existing=True)
        self.assertEqual(updated["id"], self.prediction_id)
        self.assertEqual(int(updated["jumlah_produksi"]), 201)
        with self.assertRaises(AuthorizationError):
            predictions.calculate_prediction(
            "owner", self.product["id"], self.year, self.month, 1, 1, model_id=self.model_id,
        )
        with self.assertRaises(AuthorizationError):
            self._save_role("owner")
        with self.assertRaises(AuthorizationError):
            predictions.save_prediction(
                "owner", self.owner_id, product_id=self.product["id"], year=self.year,
                month=self.month, production=201, transactions=10, replace_existing=True, model_id=self.model_id,
            )
        with self.assertRaises(AuthorizationError):
            predictions.delete_prediction("owner", self.prediction_id)
        predictions.delete_prediction("admin", self.prediction_id)
        self.prediction_id = None
        self.assertIsNone(predictions.get_prediction_for_period("admin", self.product["id"], self.year, self.month))

    def _save_role(self, role):
        return predictions.save_prediction(
            role, self.owner_id, product_id=self.product["id"], year=self.year,
            month=self.month, production=200, transactions=10, model_id=self.model_id,
        )

    def test_owner_page_only_reads_saved_predictions(self):
        saved = self._save()
        self.prediction_id = saved["id"]
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30,
        ).run()
        app.text_input[0].set_value(self.owner_name)
        app.text_input[1].set_value(self.password)
        app.button[0].click().run(timeout=30)
        self.assertEqual(list(app.radio[0].options), ["📊  Dashboard", "📄  Laporan"])
        app.radio[0].set_value("Laporan").run(timeout=30)
        self.assertTrue(any(item.value == "Laporan" for item in app.title))
        self.assertFalse(any(any(term in button.label for term in ("Hitung", "Simpan", "Perbarui", "Hapus")) for button in app.button))

    def test_admin_page_exposes_prediction_inputs(self):
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30,
        ).run()
        app.text_input[0].set_value(self.admin_name)
        app.text_input[1].set_value(self.password)
        app.button[0].click().run(timeout=30)
        app.radio[0].set_value("Prediksi Penjualan").run(timeout=30)
        self.assertTrue(any(button.label == "Hitung prediksi" for button in app.button))
        self.assertTrue(any(item.label == "Jumlah Produksi" for item in app.text_input))
        self.assertTrue(any(item.label == "Jumlah Transaksi" for item in app.text_input))


if __name__ == "__main__":
    unittest.main()
