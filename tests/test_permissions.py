import unittest

from src.permissions import AuthorizationError, is_allowed, require_permission


class PermissionTests(unittest.TestCase):
    def test_owner_can_read_but_cannot_mutate_or_run_models(self):
        self.assertTrue(is_allowed("owner", "view_sales"))
        self.assertTrue(is_allowed("owner", "download_reports"))
        for action in (
            "create_product", "delete_sale", "run_regression", "create_prediction",
            "update_prediction", "delete_prediction", "manage_users",
        ):
            with self.subTest(action=action):
                self.assertFalse(is_allowed("owner", action))
                with self.assertRaises(AuthorizationError):
                    require_permission("owner", action)

    def test_admin_can_read_and_manage(self):
        for action in (
            "view_dashboard", "view_predictions", "create_product", "import_sales",
            "run_regression", "create_prediction", "update_prediction", "delete_prediction", "manage_users",
        ):
            with self.subTest(action=action):
                self.assertTrue(is_allowed("admin", action))
                require_permission("admin", action)

    def test_unknown_roles_and_actions_are_denied(self):
        self.assertFalse(is_allowed(None, "view_sales"))
        self.assertFalse(is_allowed("guest", "manage_users"))
        self.assertFalse(is_allowed("admin", "unknown_action"))


if __name__ == "__main__":
    unittest.main()
