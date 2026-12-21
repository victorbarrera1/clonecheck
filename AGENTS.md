# Notes for coding agents

- Python 3.10+, standard library only. No runtime dependencies.
- Run the tests with `python -m pytest -q`. They build throwaway git repositories in temporary folders and need `bash` and `git`.
- Lint with `ruff check src tests scripts` and `ruff format --check src tests scripts`.
- Branches: work on `feature/<name>` from `develop`. Commit messages: `type(scope): description`.
