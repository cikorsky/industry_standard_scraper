# Scripts Directory

This directory keeps non-core scripts out of the project root.

- `process/`: one-off or batch scripts used during historical data collection, retries, and industry-specific analysis. These scripts are useful references, but they are not the main public entry points.
- `manual_tests/`: networked smoke-test helpers that touch the live target site and may open a browser or create screenshots. They are intentionally separate from automated tests.
- `demo.sh`: interactive local demo wrapper. Run it from the project root with `./scripts/demo.sh`.

Core public entry points remain in the repository root for now: `gui_app.py`, `scraper.py`, and `scraper_list_only.py`.
