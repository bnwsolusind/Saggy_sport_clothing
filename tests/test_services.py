import unittest
from unittest.mock import patch

from src.db import check_database_connection
from src.permissions import AuthorizationError
from src.services import products, sales


class DatabaseUnavailableTests(unittest.TestCase):
    def test_check_database_connection_returns_safe_failure(self):
        with patch("src.db.get_db_connection", side_effect=RuntimeError("database unavailable")):
            connected, message = check_database_connection()
        self.assertFalse(connected)
        self.assertIn("Koneksi database gagal", message)


class ServiceValidationTests(unittest.TestCase):
    def test_owner_mutations_are_blocked_before_repository_access(self):
        with patch("src.services.products.repository.create_product") as create_product:
            with self.assertRaises(AuthorizationError):
                products.create_product("owner", "TRY-1", "Tes", "")
            create_product.assert_not_called()
        with patch("src.services.products.repository.update_product") as update_product:
            with self.assertRaises(AuthorizationError):
                products.update_product("owner", 1, "TRY-1", "Tes")
            update_product.assert_not_called()
        with patch("src.services.products.repository.delete_product") as delete_product:
            with self.assertRaises(AuthorizationError):
                products.delete_product("owner", 1)
            delete_product.assert_not_called()
        with patch("src.services.sales.repository.create_sale") as create_sale:
            with self.assertRaises(AuthorizationError):
                sales.create_sale("owner", 1, 2025, 1, 1, 1, 1)
            create_sale.assert_not_called()
        with patch("src.services.sales.repository.update_sale") as update_sale:
            with self.assertRaises(AuthorizationError):
                sales.update_sale("owner", 1, 1, 2025, 1, 1, 1, 1)
            update_sale.assert_not_called()
        with patch("src.services.sales.repository.delete_sale") as delete_sale:
            with self.assertRaises(AuthorizationError):
                sales.delete_sale("owner", 1)
            delete_sale.assert_not_called()

    def test_invalid_product_fields_do_not_reach_repository(self):
        with patch("src.services.products.repository.create_product") as create_product:
            invalid = [
                ("admin", "", "Nama", ""),
                ("admin", "A", "Nama", ""),
                ("admin", "VALID-1", "   ", ""),
            ]
            for args in invalid:
                with self.subTest(args=args), self.assertRaises(ValueError):
                    products.create_product(*args)
            create_product.assert_not_called()

    def test_invalid_sales_fields_do_not_reach_database(self):
        invalid = [
            ("admin", 1, 2025, 0, 1, 1, 1),
            ("admin", 1, 2025, 13, 1, 1, 1),
            ("admin", 1, 2025, 1, -1, 1, 1),
            ("admin", 1, 2101, 1, 1, 1, 1),
            ("admin", "", 2025, 1, 1, 1, 1),
        ]
        with patch("src.services.sales.repository.create_sale") as create_sale:
            for args in invalid:
                with self.subTest(args=args), self.assertRaises(ValueError):
                    sales.create_sale(*args)
            create_sale.assert_not_called()


if __name__ == "__main__":
    unittest.main()
