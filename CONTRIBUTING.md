# Contributing to rm-sync

Thank you for your interest in contributing!

## Setup

1. Clone the repository.
2. Create and activate a virtual environment.
3. Install dependencies in editable mode:
   ```bash
   pip install -e .[dev]
   ```
   *Note: Requires `git` to pull the `rmc` fork.*

## Running Tests

We use `pytest` for testing.
```bash
pytest tests/
```

## Structure
- `src/rm_sync`: Main package source.
- `src/rm_sync/client.py`: Wrapper for `rmapi` logic.
- `src/rm_sync/sync.py`: Core sync engine logic.
- `src/rm_sync/converter.py`: Conversion pipeline.
- `tests/`: Test suite.

## Development Values

*   **Robustness**: The sync engine should never lose data.
*   **Portability**: Dependencies should be explicitly managed via `pyproject.toml`.
*   **Safety**: Using a temporary root path for testing sync.
