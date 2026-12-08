# Verification
Run `uv sync --locked --dev`, then `.venv/bin/python -m pytest -q`.
Run strict deterministic review with a report outside tracked files.
See docs/MODERNIZATION.md for execution, isolation, migration and benchmark gates.
Rollback by reverting the modernization changes; no state migration is required.
