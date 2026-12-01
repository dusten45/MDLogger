import unittest

from mdlogger.secret_scan import scan_bytes


class BinaryUrlScanTests(unittest.TestCase):
    def test_nul_ends_native_url_string(self) -> None:
        self.assertEqual(scan_bytes(b"https://example.invalid\0@different-string"), [])

    def test_new_string_is_scanned_independently(self) -> None:
        blob = b"https://example.invalid\0HTTPS://user:example@other.invalid\0"
        self.assertTrue(scan_bytes(blob))
