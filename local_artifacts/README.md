# Local Artifacts

This directory archives local runtime files that should not be part of the source tree or GitHub release surface.

- `output/`: previous crawl exports and checkpoints.
- `logs/`: previous runtime logs.
- `build/` and `dist/`: previous packaging artifacts.

The application still writes fresh runtime files to the root-level `output/` and `logs/` paths defined in `config.py`. Those paths are ignored by Git.
