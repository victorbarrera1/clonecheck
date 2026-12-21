# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-21

### Added

- Fresh clone of the committed `HEAD` (with submodules) in a temporary folder.
- Setup steps found in `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `DEVELOPMENT.md`, `INSTALL.md` or `README.md`, under setup-like headings; `$` prompts, continuations and the clone itself handled.
- Steps run in one shell so `cd`, `export` and virtualenv activation carry over, with input closed and a time limit.
- Explanations for the first broken step: files missing from a fresh clone (and whether `.gitignore` is why), tools not installed, missing npm scripts and Python modules, timeouts.
- System installs, piped scripts, servers, logins and placeholders are listed but not run.
- `--dry-run`, `--step`, `--source`, `--keep-going`, `--fresh-home`, `--keep`; text, Markdown and JSON output; `--write-setup` for cloud agent setup scripts.
