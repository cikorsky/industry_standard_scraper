#!/usr/bin/env python3
"""Local environment checks for Industry Standard Scraper."""
from dataclasses import dataclass
from pathlib import Path
import importlib.util
import os
import sys
from typing import Iterable, Sequence

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    message: str
    required: bool = True


def check_python_version(version_info: Sequence[int] = sys.version_info[:2]) -> CheckResult:
    major, minor = version_info[:2]
    ok = major == 3 and 10 <= minor <= 13
    message = f"Python {major}.{minor}"
    if not ok:
        message += " detected; recommended range is Python 3.10-3.13"
    return CheckResult("python", ok, message)


def check_import(module_name: str, required: bool = True) -> CheckResult:
    found = importlib.util.find_spec(module_name) is not None
    kind = "found" if found else "missing"
    return CheckResult(module_name, found, f"{module_name}: {kind}", required=required)


def check_writable_dir(path: Path, required: bool = True) -> CheckResult:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".doctor_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return CheckResult(str(path.relative_to(PROJECT_ROOT)), True, f"writable: {path}", required=required)
    except OSError as exc:
        return CheckResult(str(path), False, f"not writable: {exc}", required=required)


def run_checks() -> list[CheckResult]:
    checks = [
        check_python_version(),
        check_import("playwright"),
        check_import("pandas"),
        check_import("openpyxl"),
        check_import("PySide6"),
        check_import("ddddocr", required=False),
        check_import("easyocr", required=False),
        check_writable_dir(PROJECT_ROOT / "output"),
        check_writable_dir(PROJECT_ROOT / "logs"),
    ]
    return checks


def summarize_results(results: Iterable[CheckResult]) -> int:
    return 1 if any((not result.ok and result.required) for result in results) else 0


def main() -> int:
    results = run_checks()
    for result in results:
        marker = "OK" if result.ok else ("WARN" if not result.required else "FAIL")
        print(f"[{marker}] {result.name}: {result.message}")

    status = summarize_results(results)
    if status == 0:
        print("Environment checks completed.")
    else:
        print("Required environment checks failed.")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
