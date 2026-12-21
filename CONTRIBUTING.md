# Contributing to clonecheck

Thanks for helping. The most useful contribution is a **repository where clonecheck gets it wrong**: steps it missed or misread, a step it blamed wrongly, or a hint that sent you the wrong way. Open an issue with the repo, the commit and the output of `clonecheck --format json`.

## Set up

```bash
git clone https://github.com/victorbarrera1/clonecheck
cd clonecheck
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest ruff
python -m pytest -q
```

The tests need `bash` and `git`. On Windows the tests that run steps skip themselves.

## Branches

The project uses git flow:

- `main` holds released versions only, each with a tag (`v0.1.0`).
- `develop` is where work comes together.
- Start new work on `feature/<short-name>` from `develop`, and open the pull request against `develop`.
- Bug fixes for a release go on `fix/<short-name>`.
- Releases are cut on `release/<version>`, merged into `main` and tagged, then merged back into `develop`.

Merges use `git merge --no-ff` so each feature stays visible in the history.

## Commits

Small commits, one topic each, in the form `type(scope): description`. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`. Keep each commit green: tests and `ruff check` pass.

## Rules for the code

- No runtime dependencies. Standard library only, Python 3.10+.
- Never run a step that changes the machine (`sudo`, package managers, piped scripts) unless the user passed the flag for it.
- Tests run offline in temporary repositories; never touch the user's own folder.

## Before you open a pull request

```bash
ruff format src tests scripts
ruff check src tests scripts
python -m pytest -q
```

If you change the output, regenerate the demo with `pip install pillow && python scripts/demo_gif.py`.
