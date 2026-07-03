import unittest

from utils import extract_hash_id_from_url, format_pdf_filename, sanitize_filename


class UtilsTest(unittest.TestCase):
    def test_sanitize_filename_removes_cross_platform_invalid_characters(self):
        self.assertEqual(sanitize_filename('AQ/T:1*2?name.pdf'), 'AQ_T_1_2_name.pdf')

    def test_format_pdf_filename_uses_standard_code_and_name(self):
        self.assertEqual(format_pdf_filename('AQ/T 1', '安全/标准'), 'AQ_T 1-安全_标准.pdf')

    def test_extract_hash_id_from_std_detail_url(self):
        self.assertEqual(
            extract_hash_id_from_url('https://hbba.sacinfo.org.cn/stdDetail/abc123def'),
            'abc123def',
        )


if __name__ == '__main__':
    unittest.main()
