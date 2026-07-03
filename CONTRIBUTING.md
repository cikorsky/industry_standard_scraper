# Contributing

Thanks for helping improve Industry Standard Scraper. This project is intended for learning, research archiving, and personal data organization. Please keep changes conservative and respectful of the target site's rules.

## Development Setup

```bash
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
playwright install chromium
```

For packaging work, also install:

```bash
pip install -r requirements-build.txt
```

## Project Areas

- Core entry points: `gui_app.py`, `scraper.py`, `scraper_list_only.py`
- Core modules: `captcha_solver.py`, `data_processor.py`, `utils.py`, `config.py`
- Historical/process scripts: `scripts/process/`
- Manual networked checks: `scripts/manual_tests/`
- Local runtime artifacts: `output/`, `logs/`, `local_artifacts/`

## Before Opening a PR

Run the local checks:

```bash
python scripts/doctor.py
python -m unittest discover -s tests
python -m py_compile cli_options.py config.py constants.py utils.py data_processor.py captcha_solver.py scraper.py scraper_list_only.py gui_app.py scripts/doctor.py scripts/process/*.py scripts/manual_tests/*.py
```

Do not commit generated files such as logs, exports, PDFs, screenshots, virtual environments, or build output.

## Issue Reports

Please include:

- Operating system
- Python version
- Installation method
- OCR engine
- Whether Chromium was installed with `playwright install chromium`
- Relevant logs with private/local paths redacted
