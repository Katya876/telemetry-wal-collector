import unittest

from telemetry.validation import encode_value, validate_scalar


class ValidationTests(unittest.TestCase):
    def test_bool_is_only_bool(self):
        self.assertEqual(validate_scalar(True, "bool"), (True, ""))
        self.assertFalse(validate_scalar(1, "bool")[0])
        self.assertFalse(validate_scalar("true", "bool")[0])

    def test_int_rejects_bool_and_float(self):
        self.assertEqual(validate_scalar(42, "int"), (True, ""))
        self.assertFalse(validate_scalar(True, "int")[0])
        self.assertFalse(validate_scalar(4.2, "int")[0])

    def test_float_accepts_numbers_but_not_nan_inf(self):
        self.assertEqual(validate_scalar(4.2, "float"), (True, ""))
        self.assertEqual(validate_scalar(4, "float"), (True, ""))
        self.assertFalse(validate_scalar(float("nan"), "float")[0])
        self.assertFalse(validate_scalar(float("inf"), "float")[0])
        self.assertFalse(validate_scalar(True, "float")[0])

    def test_rejects_containers_and_none(self):
        for value in (None, "42", [1], {"a": 1}, complex(1, 2)):
            with self.subTest(value=value):
                self.assertFalse(validate_scalar(value, "float")[0])

    def test_unsupported_declared_type(self):
        self.assertFalse(validate_scalar(1, "str")[0])

    def test_encode_value(self):
        self.assertEqual(encode_value(True, "bool"), (None, 1, "bool"))
        self.assertEqual(encode_value(7, "int"), (7.0, None, "int"))
        self.assertEqual(encode_value(2.5, "float"), (2.5, None, "float"))


if __name__ == "__main__":
    unittest.main()
