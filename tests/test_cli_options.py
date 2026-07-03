import unittest

import config
from cli_options import apply_args_to_config, parse_args


class CliOptionsTest(unittest.TestCase):
    def setUp(self):
        self.original_filter = config.FILTER_CONFIG.copy()
        self.original_browser = config.BROWSER_CONFIG.copy()
        self.original_captcha = config.CAPTCHA_CONFIG.copy()
        self.original_delay = config.DELAY_CONFIG.copy()

    def tearDown(self):
        config.FILTER_CONFIG.clear()
        config.FILTER_CONFIG.update(self.original_filter)
        config.BROWSER_CONFIG.clear()
        config.BROWSER_CONFIG.update(self.original_browser)
        config.CAPTCHA_CONFIG.clear()
        config.CAPTCHA_CONFIG.update(self.original_captcha)
        config.DELAY_CONFIG.clear()
        config.DELAY_CONFIG.update(self.original_delay)

    def test_parse_args_accepts_scraper_filters_and_runtime_options(self):
        args = parse_args([
            "--department", "yjglb",
            "--status", "现行",
            "--headless",
            "--ocr-engine", "manual",
            "--list-delay", "0.5", "1.0",
            "--download-delay", "2", "3",
        ])

        self.assertEqual(args.department, "yjglb")
        self.assertEqual(args.status, "现行")
        self.assertTrue(args.headless)
        self.assertEqual(args.ocr_engine, "manual")
        self.assertEqual(args.list_delay, [0.5, 1.0])
        self.assertEqual(args.download_delay, [2.0, 3.0])

    def test_apply_args_to_config_updates_only_explicit_values(self):
        args = parse_args([
            "--industry-code", "DL",
            "--status", "废止",
            "--show-browser",
            "--ocr-engine", "easyocr",
        ])

        apply_args_to_config(args)

        self.assertIsNone(config.FILTER_CONFIG["department"])
        self.assertEqual(config.FILTER_CONFIG["industry_code"], "DL")
        self.assertEqual(config.FILTER_CONFIG["status"], "废止")
        self.assertFalse(config.BROWSER_CONFIG["headless"])
        self.assertEqual(config.CAPTCHA_CONFIG["ocr_engine"], "easyocr")


if __name__ == "__main__":
    unittest.main()
