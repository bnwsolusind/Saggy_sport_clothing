import unittest

from src.auth import hash_password, verify_password


class PasswordTests(unittest.TestCase):
    def test_bcrypt_hash_round_trip_and_wrong_password(self):
        hashed = hash_password("contoh-Sandi-yang-kuat-2026")
        self.assertTrue(hashed.startswith(("$2a$", "$2b$", "$2y$")))
        self.assertTrue(verify_password("contoh-Sandi-yang-kuat-2026", hashed))
        self.assertFalse(verify_password("kata-sandi-salah", hashed))

    def test_password_length_validation(self):
        with self.assertRaises(ValueError):
            hash_password("pendek")
        with self.assertRaises(ValueError):
            hash_password("x" * 73)


if __name__ == "__main__":
    unittest.main()
