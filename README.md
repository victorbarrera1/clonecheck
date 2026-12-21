# clonecheck

**Your CONTRIBUTING.md says `cp .env.example .env`. That file is in your `.gitignore`. Every cloud coding agent and every new teammate stops at step 3, and you never notice, because your folder has it.**

clonecheck clones your repository fresh, follows its own setup instructions step by step, and tells you the first step that breaks, and why.

[![ci](https://github.com/victorbarrera1/clonecheck/actions/workflows/ci.yml/badge.svg)](https://github.com/victorbarrera1/clonecheck/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)

![clonecheck listing the setup steps of a repo, then running them on a fresh clone and finding a step that needs a git-ignored file](docs/demo.gif)

```bash
uvx --from git+https://github.com/victorbarrera1/clonecheck clonecheck
```

Run it at the root of a git repository. Start with `clonecheck --dry-run` to see the steps it found. Standard library only.

## Why

Your setup instructions are now read by two kinds of newcomers: people, and agents that start every task from a fresh clone.

- **Codex cloud** creates a container, checks out your repository and runs your setup script ([docs](https://learn.chatgpt.com/docs/environments/cloud-environment)). **Claude Code on the web** runs a setup script before each new cloud session ([docs](https://code.claude.com/docs/en/cloud-environments)). Coding agents running locally read `AGENTS.md` or `CONTRIBUTING.md` to find out how to install and test.
- Those instructions are written once, on a machine that already works. Files that were never committed, scripts that were renamed, a step that only works because something is already installed: none of it shows on the author's machine.

clonecheck runs your instructions where they will actually be followed: a clone of the committed state, nothing else.

## What it does

1. **Clones** the committed `HEAD` into a temporary folder (with submodules). Uncommitted and ignored files in your folder are left behind, as they would be for anyone else.
2. **Finds the steps** in the first of `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `DEVELOPMENT.md`, `INSTALL.md` or `README.md` that has shell blocks under a setup-like heading (*Setup*, *Development*, *Getting started*, *Installation*, *Testing*...). It reads `bash`, `sh`, `console` and unlabelled blocks, strips `$` prompts, joins `\` continuations, and drops the `git clone` / `cd` into the repo itself.
3. **Runs them in one shell**, in order, so `cd`, `export` and `source .venv/bin/activate` carry over like they would for a person. Input is closed, so a step that asks a question fails instead of hanging. `CI=1` is set.
4. **Stops at the first broken step** and explains it when it can:
   - a file that exists in your folder but not in a fresh clone, and whether `.gitignore` is the reason;
   - a tool that isn't installed and that the instructions never mention;
   - a missing `package.json` script or Python module;
   - a step still running when the time ran out.

Some steps are listed but not run:

| Step | Why | To run it anyway |
|---|---|---|
| `sudo`, `apt`, `brew`, `winget`... | changes your machine | `--allow-system` |
| `curl ... \| sh` | runs a script from the internet | `--allow-remote-scripts` |
| `npm run dev`, `docker compose up`, `runserver`... | never finishes | — |
| `gh auth login`, `npm login`, `aws configure`... | needs you | — |
| `export KEY=<your key>` | has a placeholder | — |

## Usage

```bash
clonecheck --dry-run                 # which steps it would run, and from where
clonecheck                           # run them on a fresh clone
clonecheck path/to/repo
clonecheck --source docs/setup.md    # read every shell block of one file
clonecheck --step 'uv sync' --step 'uv run pytest -q'   # your own steps
clonecheck --keep-going              # don't stop at the first failure
clonecheck --fresh-home              # also hide ~/.npmrc, ~/.gitconfig and friends
clonecheck --keep                    # keep the clone to look around
clonecheck --format markdown         # a "Setup from a fresh clone" section for AGENTS.md
clonecheck --format json
clonecheck --write-setup setup.sh    # the steps that passed, as a setup script for cloud agents
```

Exit codes: `0` every step worked, `1` a step broke, `2` not a repository or no steps found.

### A setup script for cloud agents

`--write-setup setup.sh` writes the steps that passed as a `set -euo pipefail` script, with skipped and failing steps left as comments to look at. Paste it into the setup script of a Codex cloud environment, or the **Setup script** row of a Claude Code cloud environment. Claude Code's docs suggest a SessionStart hook instead for project steps like `npm install` that should also run locally ([docs](https://code.claude.com/docs/en/cloud-environments)).

## Safety

clonecheck runs commands from your own documentation, on your machine, in a temporary clone. It never runs `sudo`, system package managers or piped install scripts unless you ask. Read the `--dry-run` output first on a repository you don't know: the commands in its README are the commands that will run.

## Limits

- Tools installed on your machine are used. To check system packages too, run clonecheck inside a clean container or VM.
- Steps are found by headings and code blocks. Instructions written as prose ("then install the dependencies") are invisible to it; that is worth fixing for agents anyway.
- One shell, one pass: a step that needs a server from an earlier skipped step will fail. Use `--step` to describe that flow.

## Related tools

- [Runme](https://github.com/runmedev/runme) runs Markdown code blocks as notebooks; clonecheck is a check: fresh clone, setup sections only, first failure explained.
- [sandtest](https://github.com/victorbarrera1/sandtest) checks that your tests pass under sandbox conditions once setup works.

## Contributing

A repository whose instructions work but clonecheck says otherwise (or the reverse) is the best bug report. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
