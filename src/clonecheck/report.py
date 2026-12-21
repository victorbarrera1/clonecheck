"""Show what happened, and write a setup script or an AGENTS.md section from the steps that worked."""

from __future__ import annotations

import json
import os
import sys
from datetime import date

from clonecheck import __version__
from clonecheck.runner import Outcome

ICON = {"ok": "✓", "failed": "✗", "timeout": "✗", "skipped": "·", "not-run": " "}
COLOR = {"ok": "32", "failed": "31", "timeout": "31", "skipped": "2", "not-run": "2"}


def _paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() and not os.environ.get("NO_COLOR") else text


def _short(cmd: str, width: int = 58) -> str:
    return cmd if len(cmd) <= width else cmd[: width - 1] + "…"


def text(o: Outcome, tail: int = 6) -> str:
    out = []
    where = o.plan.source or "?"
    if o.plan.sections:
        where += " › " + ", ".join(s.split(" › ")[-1] for s in o.plan.sections[:3])
    out.append(f"clonecheck {__version__} · {o.repo.name} @ {o.commit} · steps from {where}")
    if o.uncommitted:
        n = len(o.uncommitted)
        out.append(
            _paint(f"  ({n} uncommitted file{'s' if n != 1 else ''} in your folder are not part of the clone)", "2")
        )
    out.append("")
    for n, r in enumerate(o.results, 1):
        icon = _paint(ICON[r.status], COLOR[r.status])
        cmd = _short(r.step.command)
        if r.status == "skipped":
            out.append(f"  {icon} {n:>2}  {cmd:<58}  " + _paint(f"skipped: {r.reason}", "2"))
        elif r.status == "not-run":
            out.append(f"    {n:>2}  " + _paint(f"{cmd:<58}  not run (an earlier step failed)", "2"))
        else:
            secs = f"{r.seconds:.1f}s"
            out.append(f"  {icon} {n:>2}  {cmd:<58}  {secs:>7}")
            if r.status != "ok":
                lines = [line for line in r.output.splitlines() if line.strip()][-tail:]
                for line in lines:
                    out.append(_paint(f"        {line[:110]}", "2"))
                if r.hint:
                    out.append(_paint(f"        → {r.hint}", "33"))
    out.append("")
    first = o.first_failure
    ran = [r for r in o.results if r.status in ("ok", "failed", "timeout")]
    if first:
        n = o.results.index(first) + 1
        out.append(
            _paint(f"✗ Step {n} breaks on a fresh clone.", "31")
            + " That is what a cloud agent (Codex, Claude Code on the web) or a new teammate gets."
        )
    elif ran:
        out.append(_paint(f"✓ All {len(ran)} steps work on a fresh clone.", "32"))
    else:
        out.append("Nothing was run.")
    skipped = [r for r in o.results if r.status == "skipped"]
    if skipped:
        out.append(f"  {len(skipped)} step(s) skipped; they are listed above with the reason.")
    return "\n".join(out)


def setup_script(o: Outcome) -> str:
    """A bash script for a cloud agent's environment, from the steps that passed."""
    lines = [
        "#!/usr/bin/env bash",
        f"# Setup for {o.repo.name}, checked on a fresh clone at {o.commit} with clonecheck {__version__}"
        f" on {date.today().isoformat()}.",
        "# Paste it into the environment's setup script: Codex cloud (Environment settings) or",
        "# Claude Code on the web (the environment's Setup script row). Both run it in the repository root.",
        "set -euo pipefail",
        "",
    ]
    for r in o.results:
        if r.status == "ok":
            lines.append(r.step.command)
        elif r.status == "skipped":
            lines.append(f"# skipped by clonecheck ({r.reason}):")
            lines.append(f"# {r.step.command}")
        elif r.status in ("failed", "timeout"):
            lines.append(f"# FAILED on a fresh clone, fix before relying on this script: {r.hint or 'see clonecheck'}")
            lines.append(f"# {r.step.command}")
        else:
            lines.append(f"# not checked: {r.step.command}")
    return "\n".join(lines) + "\n"


def markdown(o: Outcome) -> str:
    lines = ["## Setup from a fresh clone", ""]
    if o.first_failure:
        n = o.results.index(o.first_failure) + 1
        lines.append(f"These steps were checked with clonecheck on {date.today().isoformat()} (commit {o.commit}).")
        lines.append(
            f"**Step {n} currently fails on a fresh clone:** {o.first_failure.hint or 'see clonecheck output'}."
        )
    else:
        lines.append(
            f"These steps work on a fresh clone (checked with clonecheck on {date.today().isoformat()}, "
            f"commit {o.commit}). Run them from the repository root:"
        )
    lines.append("")
    lines.append("```bash")
    for r in o.results:
        if r.status == "ok":
            lines.append(r.step.command)
    lines.append("```")
    skipped = [r for r in o.results if r.status == "skipped"]
    if skipped:
        lines.append("")
        lines.append("Not checked automatically:")
        lines.extend(f"- `{r.step.command}`: {r.reason}" for r in skipped)
    return "\n".join(lines) + "\n"


def as_json(o: Outcome) -> str:
    return json.dumps(
        {
            "version": __version__,
            "repo": o.repo.name,
            "commit": o.commit,
            "source": o.plan.source,
            "sections": o.plan.sections,
            "uncommitted": o.uncommitted,
            "steps": [
                {
                    "command": r.step.command,
                    "source": f"{r.step.source}:{r.step.line}",
                    "status": r.status,
                    "exit": r.code,
                    "seconds": round(r.seconds, 2),
                    "reason": r.reason or None,
                    "hint": r.hint or None,
                }
                for r in o.results
            ],
        },
        indent=2,
        ensure_ascii=False,
    )
