import unittest

from login import is_authorized


class LoginTests(unittest.TestCase):
    def test_surrounding_whitespace(self) -> None:
        self.assertTrue(is_authorized(" admin "))

    def test_exact_admin_remains_authorized(self) -> None:
        self.assertTrue(is_authorized("admin"))

    def test_non_admin_remains_rejected(self) -> None:
        self.assertFalse(is_authorized("guest"))


if __name__ == "__main__":
    unittest.main()
