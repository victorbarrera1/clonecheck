"""Command line: clonecheck [options] [PATH]."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from clonecheck import __version__
from clonecheck.classify import SKIP_REASONS, classify
from clonecheck.extract import Plan, Step, plan_for
from clonecheck.report import as_json, markdown, setup_script, text
from clonecheck.runner import run


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="clonecheck",
        description="Clone your repository fresh, follow its own setup instructions step by step, and report the "
        "first step that breaks. What a cloud coding agent or a new teammate would hit.",
        epilog="examples:\n  clonecheck --dry-run\n  clonecheck\n  clonecheck --source CONTRIBUTING.md\n"
        "  clonecheck --write-setup setup.sh\n  clonecheck --step 'uv sync' --step 'uv run pytest -q'",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("path", nargs="?", default=".", help="repository to check (default: current folder)")
    p.add_argument("--source", metavar="FILE", help="read every shell block of this file, instead of picking one")
    p.add_argument("--step", action="append", default=[], metavar="CMD", help="run these commands instead of the docs")
    p.add_argument("--dry-run", action="store_true", help="show the steps it would run, and run nothing")
    p.add_argument("--keep-going", action="store_true", help="run every step even after one fails")
    p.add_argument("--allow-system", action="store_true", help="also run sudo/apt/brew steps")
    p.add_argument("--allow-remote-scripts", action="store_true", help="also run `curl ... | sh` steps")
    p.add_argument("--fresh-home", action="store_true", help="run with an empty HOME (no ~/.npmrc, ~/.gitconfig...)")
    p.add_argument("--timeout", type=float, default=1800, metavar="SECONDS", help="for the whole run (default: 1800)")
    p.add_argument("--keep", action="store_true", help="keep the fresh clone to look at it afterwards")
    p.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    p.add_argument(
        "--write-setup", metavar="FILE", help="write a setup script for cloud agents from the steps that passed"
    )
    p.add_argument("--version", action="version", version=f"clonecheck {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    path = Path(a.path).resolve()
    try:
        top = Path(
            subprocess.run(
                ["git", "rev-parse", "--show-toplevel"], cwd=path, capture_output=True, text=True, check=True
            ).stdout.strip()
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        print(f"clonecheck: {path} is not a git repository", file=sys.stderr)
        return 2
    if a.step:
        plan = Plan("--step", ["command line"], [Step(c, "--step", "command line", i) for i, c in enumerate(a.step, 1)])
    else:
        plan = plan_for(top, a.source)
    if not plan.steps:
        print("clonecheck: no setup commands found in AGENTS.md, CONTRIBUTING.md or README.md.", file=sys.stderr)
        print("  Add a shell block under a 'Development' or 'Setup' heading, or pass --step.", file=sys.stderr)
        return 2
    if a.dry_run:
        print(f"Steps from {plan.source}:")
        for n, s in enumerate(plan.steps, 1):
            why = classify(s.command, a.allow_system, a.allow_remote_scripts)
            note = f"   (skip: {SKIP_REASONS[why]})" if why else ""
            print(f"  {n:>2}  {s.command}{note}")
            print(f"      {s.source}:{s.line} › {s.heading.split(' › ')[-1] if s.heading else ''}")
        return 0
    outcome = run(
        top,
        plan,
        allow_system=a.allow_system,
        allow_remote=a.allow_remote_scripts,
        keep_going=a.keep_going,
        timeout=a.timeout,
        fresh_home=a.fresh_home,
        keep=a.keep,
    )
    render = {"text": text, "markdown": markdown, "json": as_json}[a.format]
    print(render(outcome))
    if a.keep and outcome.workdir:
        print(f"\nThe fresh clone is kept at {outcome.workdir}", file=sys.stderr)
    if a.write_setup:
        Path(a.write_setup).write_text(setup_script(outcome), encoding="utf-8")
        print(
            f"\nWrote {a.write_setup} ({sum(r.status == 'ok' for r in outcome.results)} checked steps).",
            file=sys.stderr,
        )
    return 1 if outcome.first_failure else 0


if __name__ == "__main__":
    raise SystemExit(main())
