"""Render docs/demo.gif by running the real clonecheck on a small demo repository.

Usage:  pip install pillow && python scripts/demo_gif.py

The demo repo documents its setup in CONTRIBUTING.md. One step copies .env.example, which
exists on the author's machine but is listed in .gitignore, so a fresh clone doesn't have it.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DEMO = ["clonecheck --dry-run", "clonecheck"]
FILES = {
    "CONTRIBUTING.md": (
        "# Contributing\n\n## Development setup\n\n```bash\n"
        "git clone https://github.com/acme/shop && cd shop\n"
        "python3 -m venv .venv\n"
        ". .venv/bin/activate\n"
        "cp .env.example .env\n"
        "make seed\n"
        "npm run dev\n"
        "```\n"
    ),
    ".gitignore": ".env*\n.venv/\n",
    "Makefile": "seed:\n\tpython3 -c \"print('seeded 12 products')\"\n",
}
UNTRACKED = {".env.example": "DATABASE_URL=sqlite:///shop.db\n"}

WIDTH, HEIGHT = 1180, 520
MARGIN, LINE, SIZE = 22, 23, 16
BG, FG, PROMPT, GREY = (24, 26, 33), (230, 232, 238), (126, 211, 133), (140, 146, 160)
RED, YELLOW, GREEN, BLUE = (240, 113, 120), (229, 192, 123), (126, 211, 133), (130, 170, 255)
FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/Library/Fonts/Menlo.ttc",
    "C:/Windows/Fonts/consola.ttf",
]


def font() -> ImageFont.FreeTypeFont:
    for path in FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, SIZE)
    return ImageFont.load_default()


def git(repo: Path, *args: str) -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Dana",
        "GIT_AUTHOR_EMAIL": "dana@example.com",
        "GIT_COMMITTER_NAME": "Dana",
        "GIT_COMMITTER_EMAIL": "dana@example.com",
    }
    subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=repo, check=True, capture_output=True, env=env)


def run(project: Path, command: str) -> list[str]:
    args = [sys.executable, "-m", "clonecheck", *command.split()[1:]]
    env = {**os.environ, "NO_COLOR": "1", "PYTHONPATH": str(ROOT / "src")}
    out = subprocess.run(args, cwd=project, capture_output=True, text=True, env=env, encoding="utf-8")
    return [line.replace("0.1.0.dev0", "0.1.0") for line in (out.stdout + out.stderr).rstrip().splitlines()]


def color(line: str) -> tuple[int, int, int]:
    s = line.strip()
    if s.startswith("✗") or s.startswith("✗"):
        return RED
    if "→" in s:
        return YELLOW
    if s.startswith("✓"):
        return GREEN
    if "skipped" in s or "not run" in s or s.startswith(("CONTRIBUTING.md:", "clonecheck ")):
        return GREY
    if s.startswith("Steps from"):
        return BLUE
    return FG


def frame(lines, fnt, cursor: bool) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(img)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        draw.ellipse((MARGIN + i * 22, 12, MARGIN + i * 22 + 12, 24), fill=c)
    visible = lines[-((HEIGHT - 50) // LINE) :]
    y = 44
    for text, col in visible:
        if text.startswith("$ "):
            draw.text((MARGIN, y), "$", font=fnt, fill=PROMPT)
            draw.text((MARGIN + 20, y), text[2:], font=fnt, fill=FG)
        else:
            draw.text((MARGIN, y), text, font=fnt, fill=col)
        y += LINE
    if cursor and visible:
        last = visible[-1][0]
        x = MARGIN + (fnt.getlength(last[2:]) + 20 if last.startswith("$ ") else 0)
        draw.rectangle((x + 2, y - LINE + 3, x + 11, y - 3), fill=GREY)
    return img


def main(commands: list[str]) -> None:
    fnt = font()
    frames, durations, screen = [], [], []

    def add(cursor: bool, ms: int) -> None:
        frames.append(frame(screen, fnt, cursor))
        durations.append(ms)

    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "shop"
        project.mkdir()
        git(project, "init", "-q", "-b", "main")
        for rel, text in FILES.items():
            (project / rel).write_text(text, encoding="utf-8")
        git(project, "add", "-A")
        git(project, "commit", "-qm", "Initial commit")
        for rel, text in UNTRACKED.items():
            (project / rel).write_text(text, encoding="utf-8")
        for n, command in enumerate(commands):
            output = run(project, command)
            screen.append(("$ ", FG))
            add(True, 400)
            for i in range(2, len(command) + 1, 2):
                screen[-1] = ("$ " + command[:i], FG)
                add(True, 50)
            screen[-1] = ("$ " + command, FG)
            add(True, 500)
            for line in output:
                screen.append((line, color(line)))
                add(False, 70)
            add(False, 4500 if n == len(commands) - 1 else 3200)
            screen.clear()
    screen.append(("$ ", FG))
    add(True, 1200)
    target = ROOT / "docs" / "demo.gif"
    pal = [f.quantize(colors=32, method=Image.Quantize.MEDIANCUT) for f in frames]
    pal[0].save(target, save_all=True, append_images=pal[1:], duration=durations, loop=0, optimize=True)
    print(f"{target} ({target.stat().st_size // 1024} KB, {len(frames)} frames)")


if __name__ == "__main__":
    main(sys.argv[1:] or DEMO)
