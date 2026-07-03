"""Command-line option handling for scraper entry points."""
import argparse
import sys
from typing import Iterable, Optional

import config


def parse_args(argv: Optional[Iterable[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Industry standard scraper")

    filters = parser.add_argument_group("filters")
    filters.add_argument("--department", help="Department code/name filter, for example yjglb.")
    filters.add_argument("--industry-code", help="Industry code filter, for example CH, DL, AQ.")
    filters.add_argument("--status", choices=["现行", "废止"], help="Standard status filter.")

    runtime = parser.add_argument_group("runtime")
    browser = runtime.add_mutually_exclusive_group()
    browser.add_argument("--headless", action="store_true", help="Run Chromium in headless mode.")
    browser.add_argument("--show-browser", action="store_true", help="Show the Chromium window.")
    runtime.add_argument(
        "--ocr-engine",
        choices=["ddddocr", "easyocr", "tesseract", "manual"],
        help="Captcha handling engine.",
    )
    runtime.add_argument("--page-size", type=int, choices=[15, 25, 50, 100], help="Rows per list page.")
    runtime.add_argument("--list-delay", nargs=2, type=float, metavar=("MIN", "MAX"), help="List page delay range in seconds.")
    runtime.add_argument("--download-delay", nargs=2, type=float, metavar=("MIN", "MAX"), help="Download delay range in seconds.")

    return parser.parse_args(list(argv) if argv is not None else None)


def _delay_range(values, option_name: str):
    low, high = values
    if low < 0 or high < 0 or low > high:
        raise ValueError(f"{option_name} must be two non-negative numbers in ascending order")
    return (low, high)


def apply_args_to_config(args: argparse.Namespace) -> None:
    if args.department is not None:
        config.FILTER_CONFIG["department"] = args.department
        config.FILTER_CONFIG["industry_code"] = None

    if args.industry_code is not None:
        config.FILTER_CONFIG["industry_code"] = args.industry_code.upper()
        config.FILTER_CONFIG["department"] = None

    if args.status is not None:
        config.FILTER_CONFIG["status"] = args.status

    if args.headless:
        config.BROWSER_CONFIG["headless"] = True
    elif args.show_browser:
        config.BROWSER_CONFIG["headless"] = False

    if args.ocr_engine is not None:
        config.CAPTCHA_CONFIG["ocr_engine"] = args.ocr_engine
        config.CAPTCHA_CONFIG["use_manual"] = args.ocr_engine == "manual"

    if args.page_size is not None:
        config.PAGE_SIZE = args.page_size
        scraper_module = sys.modules.get("scraper")
        if scraper_module is not None:
            scraper_module.PAGE_SIZE = args.page_size

    if args.list_delay is not None:
        config.DELAY_CONFIG["list_page"] = _delay_range(args.list_delay, "--list-delay")

    if args.download_delay is not None:
        config.DELAY_CONFIG["download"] = _delay_range(args.download_delay, "--download-delay")
