"""Find the setup commands a repository documents for people (and agents) who just cloned it."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# Files in the order a new contributor (or an agent) would trust them.
SOURCES = [
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    ".github/CONTRIBUTING.md",
    "docs/CONTRIBUTING.md",
    "DEVELOPMENT.md",
    "docs/development.md",
    "docs/DEVELOPMENT.md",
    "HACKING.md",
    "INSTALL.md",
    "docs/setup.md",
    "README.md",
    "readme.md",
    "README.rst",
]

SETUP_HEADING = re.compile(
    r"\b(set ?up|setting up|install(ing|ation)?|getting started|get started|quick ?start|develop(ment|ing)?|"
    r"local|from source|build(ing)?|contribut(e|ing)|running tests|tests?|testing|prerequisites|bootstrap)\b",
    re.I,
)
# Headings that are clearly about something else, even if a word above matches.
OTHER_HEADING = re.compile(
    r"\b(deploy(ment|ing)?|release|publish(ing)?|uninstall|troubleshoot(ing)?|faq|license)\b", re.I
)
SHELL_LANGS = {"bash", "sh", "shell", "console", "zsh", "shell-session", "shellsession", "terminal", ""}
FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([\w+-]*)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
PROMPT = re.compile(r"^\s*(?:\$|>|%|❯|PS>)\s+")


@dataclass
class Step:
    command: str
    source: str
    heading: str
    line: int


@dataclass
class Plan:
    source: str | None
    sections: list[str] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)


def _looks_like_command(line: str) -> bool:
    first = line.split()[0] if line.split() else ""
    return bool(re.match(r"^[\w./~$-][\w./:+@=~$-]*$", first)) and not first.endswith(":")


def blocks(text: str) -> list[tuple[str, str, int, list[str]]]:
    """(heading path, language, line number, lines) for every fenced code block."""
    out = []
    path: list[tuple[int, str]] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        h = HEADING.match(line)
        if h:
            level = len(h.group(1))
            path = [p for p in path if p[0] < level] + [(level, h.group(2).strip())]
        f = FENCE.match(line)
        if f:
            fence, lang = f.group(2), f.group(3).lower()
            start = i + 1
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence[0] * len(fence)):
                body.append(lines[i])
                i += 1
            out.append((" › ".join(p[1] for p in path), lang, start, body))
        i += 1
    return out


def commands(lang: str, body: list[str]) -> list[tuple[int, str]]:
    """Turn the lines of a code block into commands, joining backslash continuations."""
    has_prompts = any(PROMPT.match(line) for line in body)
    out: list[tuple[int, str]] = []
    buf, start = "", 0
    for n, raw in enumerate(body):
        line = raw.rstrip()
        if not buf:
            if has_prompts or lang == "console":
                if not PROMPT.match(line):
                    continue  # output shown under the command
                line = PROMPT.sub("", line, count=1)
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            start = n
        if line.endswith("\\"):
            buf += line[:-1].rstrip() + " "
            continue
        cmd = (buf + line.strip()).strip()
        buf = ""
        if " #" in cmd and not ("'" in cmd or '"' in cmd):
            cmd = cmd.split(" #", 1)[0].rstrip()
        if cmd and _looks_like_command(cmd):
            out.append((start, cmd))
    return out


def plan_for(repo: Path, source: str | None = None, repo_name: str | None = None) -> Plan:
    """Pick the most trustworthy file with setup sections and collect its commands in order."""
    names = [source] if source else SOURCES
    for name in names:
        path = repo / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        steps: list[Step] = []
        sections: list[str] = []
        for heading, lang, line, body in blocks(text):
            if lang not in SHELL_LANGS:
                continue
            last = heading.split(" › ")[-1] if heading else ""
            if not source and (not SETUP_HEADING.search(heading) or OTHER_HEADING.search(last)):
                continue
            found = commands(lang, body)
            if not found:
                continue
            if heading not in sections:
                sections.append(heading)
            for offset, cmd in found:
                steps.append(Step(cmd, name, heading, line + offset + 1))
        steps = _drop_clone(steps, repo_name or repo.name)
        if steps:
            return Plan(name, sections, steps)
    return Plan(None)


def _drop_clone(steps: list[Step], repo_name: str) -> list[Step]:
    """The clone already happened: drop `git clone` and the `cd` into the new folder."""
    out: list[Step] = []
    skip_cd = False
    for s in steps:
        words = s.command.split()
        is_clone = words[:2] == ["git", "clone"] or words[:3] == ["gh", "repo", "clone"]
        clone_words = s.command.split("&&", 1)[0].split()
        if is_clone and any(
            w.rstrip("/").removesuffix(".git").lower().endswith(repo_name.lower()) for w in clone_words[2:]
        ):
            skip_cd = True
            if "&&" in s.command:
                rest = s.command.split("&&", 1)[1].strip()
                if rest.startswith("cd "):
                    rest = rest.split("&&", 1)[1].strip() if "&&" in rest else ""
                if rest:
                    out.append(Step(rest, s.source, s.heading, s.line))
            continue
        if skip_cd and words and words[0] == "cd" and len(words) == 2:
            target = words[1].rstrip("/")
            if target == repo_name or target.endswith("/" + repo_name) or target.lower() == repo_name.lower():
                skip_cd = False
                continue
        skip_cd = False
        out.append(s)
    return out
