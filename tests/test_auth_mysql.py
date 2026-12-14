"""Integration test DB nyata; aktifkan dengan RUN_MYSQL_INTEGRATION=1."""

import os
import unittest
import uuid
from pathlib import Path

from src.auth import authenticate, create_user
from src.db import get_db_connection
from streamlit.testing.v1 import AppTest


@unittest.skipUnless(os.getenv("RUN_MYSQL_INTEGRATION") == "1", "uji MySQL opsional")
class MySQLAuthTests(unittest.TestCase):
    def setUp(self):
        self.username = "phase2_test_" + uuid.uuid4().hex[:12]
        self.user_id = create_user(self.username, "Tmp-password-2026!", "owner")

    def tearDown(self):
        connection = get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM users WHERE username = %s", (self.username,))
            connection.commit()
            cursor.close()
        finally:
            connection.close()

    def test_login_returns_identity_without_password_hash(self):
        user = authenticate(self.username, "Tmp-password-2026!")
        self.assertEqual(user["id"], self.user_id)
        self.assertEqual(user["role"], "owner")
        self.assertNotIn("password_hash", user)

    def test_wrong_password_and_unknown_user_are_rejected(self):
        self.assertIsNone(authenticate(self.username, "wrong-password"))
        self.assertIsNone(authenticate(self.username + "missing", "Tmp-password-2026!"))

    def test_inactive_account_is_rejected_and_hash_is_not_plaintext(self):
        connection = get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT password_hash FROM users WHERE id = %s", (self.user_id,))
            stored_hash = cursor.fetchone()[0]
            self.assertTrue(stored_hash.startswith(("$2a$", "$2b$", "$2y$")))
            self.assertNotEqual(stored_hash, "Tmp-password-2026!")
            cursor.execute("UPDATE users SET is_active = FALSE WHERE id = %s", (self.user_id,))
            connection.commit()
            cursor.close()
        finally:
            connection.close()
        self.assertIsNone(authenticate(self.username, "Tmp-password-2026!"))

    def test_streamlit_owner_login_and_logout(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45).run()
        app.text_input[0].set_value(self.username)
        app.text_input[1].set_value("Tmp-password-2026!")
        app.button[0].click().run()
        self.assertIn(self.username, " ".join(element.value for element in app.markdown))
        self.assertEqual(list(app.radio[0].options), ["📊  Dashboard", "📄  Laporan"])
        app.radio[0].set_value("Laporan").run(timeout=45)
        self.assertTrue(any(element.value == "Laporan" for element in app.title))
        self.assertFalse(any("Kelola Produk" in element.value for element in app.subheader))
        self.assertFalse(any("Kelola Data Penjualan" in element.value for element in app.subheader))
        app.session_state["prediction_preview"] = {"produk_id": 1}
        app.session_state["pending_prediction"] = {"produk_id": 1}
        app.session_state["selected_regression_id"] = 1
        app.session_state["regression_snapshot"] = 1
        app.button[0].click().run(timeout=45)
        self.assertEqual(len(app.text_input), 2)
        for key in ("user", "prediction_preview", "pending_prediction",
                    "selected_regression_id", "regression_snapshot", "main_menu"):
            self.assertNotIn(key, app.session_state)


if __name__ == "__main__":
    unittest.main()
