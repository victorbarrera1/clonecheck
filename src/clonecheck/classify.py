"""Decide which documented commands clonecheck runs, and which it leaves to you."""

from __future__ import annotations

import re

SYSTEM = re.compile(r"(^|&&|;|\|\|)\s*(sudo|apt(-get)?|brew|yum|dnf|pacman|apk|choco|winget|scoop|port|snap)\s")
PIPE_SHELL = re.compile(r"(curl|wget)\b[^|]*\|\s*(sudo\s+)?(ba|z)?sh\b")
SERVER = re.compile(
    r"\b(npm|pnpm|yarn|bun)\s+(run\s+)?(dev|start|serve|preview|watch)\b"
    r"|\bdocker[- ]compose\s+up\b(?!.*\s-d\b)(?!.*--detach)"
    r"|\bmanage\.py\s+runserver\b|\bflask\s+run\b|\buvicorn\b|\bgunicorn\b|\brails\s+(s|server)\b"
    r"|\bpython3?\s+-m\s+http\.server\b|\bhugo\s+server\b|\bnext\s+dev\b|\bvite(\s|$)(?!build)"
    r"|\bjekyll\s+serve\b|\bmkdocs\s+serve\b|\bcargo\s+watch\b|\bnodemon\b|\bair\b$"
)
INTERACTIVE = re.compile(
    r"\b(gh\s+auth\s+login|aws\s+configure|gcloud\s+auth\s+login|az\s+login|vercel\s+login|netlify\s+login|"
    r"npm\s+(login|adduser|init)|firebase\s+login|heroku\s+login|docker\s+login|supabase\s+login)\b"
)
PLACEHOLDER = re.compile(r"<[a-zA-Z][\w -]*>|\bYOUR_[A-Z_]+\b|\byour[-_]\w+|\.\.\.(?!/)|\bxxx+\b", re.I)
EDITOR = re.compile(r"^\s*(vim?|nano|emacs|code|open|xdg-open)\s")

SKIP_REASONS = {
    "system": "installs system packages (run it yourself, or pass --allow-system)",
    "pipe": "pipes a download into a shell (pass --allow-remote-scripts)",
    "server": "starts a long-running server",
    "interactive": "asks you to log in or answer questions",
    "placeholder": "has a placeholder to fill in",
    "editor": "opens an editor",
}


def classify(command: str, allow_system: bool = False, allow_remote: bool = False) -> str | None:
    """Return a skip reason key, or None if the command should run."""
    if PLACEHOLDER.search(command):
        return "placeholder"
    if EDITOR.search(command):
        return "editor"
    if PIPE_SHELL.search(command) and not allow_remote:
        return "pipe"
    if SYSTEM.search(command) and not allow_system:
        return "system"
    if INTERACTIVE.search(command):
        return "interactive"
    if SERVER.search(command):
        return "server"
    return None
