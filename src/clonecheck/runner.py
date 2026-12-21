"""Clone the repository, run the documented steps in one shell, and read back each step's result."""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from clonecheck.classify import SKIP_REASONS, classify
from clonecheck.extract import Plan, Step

MARK = "::clonecheck::"


@dataclass
class StepResult:
    step: Step
    status: str  # ok, failed, skipped, not-run, timeout
    code: int | None = None
    seconds: float = 0.0
    output: str = ""
    reason: str = ""
    hint: str = ""


@dataclass
class Outcome:
    repo: Path
    commit: str
    plan: Plan
    results: list[StepResult] = field(default_factory=list)
    uncommitted: list[str] = field(default_factory=list)
    workdir: Path | None = None

    @property
    def first_failure(self) -> StepResult | None:
        return next((r for r in self.results if r.status in ("failed", "timeout")), None)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


def fresh_clone(repo: Path, dest: Path) -> str:
    """Clone the committed state of HEAD, the way an agent's environment gets it."""
    subprocess.run(
        ["git", "clone", "--quiet", "--recurse-submodules", str(repo), str(dest)],
        check=True,
        capture_output=True,
        text=True,
    )
    return git(dest, "rev-parse", "--short", "HEAD")


def uncommitted(repo: Path) -> list[str]:
    out = git(repo, "status", "--porcelain", "--untracked-files=all")
    return [line[3:] for line in out.splitlines() if line.strip()]


def script(steps: list[tuple[int, Step]], keep_going: bool) -> str:
    lines = ["exec 2>&1", "exec </dev/null"]
    for n, step in steps:
        lines.append(f"printf '\\n{MARK}start {n}\\n'")
        lines.append(step.command)
        lines.append("__cc=$?")
        lines.append(f"printf '\\n{MARK}end {n} %s\\n' \"$__cc\"")
        if not keep_going:
            lines.append('if [ "$__cc" -ne 0 ]; then exit "$__cc"; fi')
    return "\n".join(lines) + "\n"


def parse(lines: list[tuple[float, str]]) -> dict[int, dict]:
    """Split timestamped output lines into steps using the markers the script prints."""
    found: dict[int, dict] = {}
    current = None
    buf: list[str] = []
    for stamp, line in lines:
        if line.startswith(MARK):
            parts = line[len(MARK) :].split()
            if parts[0] == "start":
                current = int(parts[1])
                found[current] = {"start": stamp, "code": None}
                buf = []
            elif parts[0] == "end" and current is not None:
                found[current].update(code=int(parts[2]), end=stamp, output="\n".join(buf).strip())
                current = None
            continue
        if current is not None:
            buf.append(line)
    if current is not None:
        found[current]["output"] = "\n".join(buf).strip()
    return found


def run(
    repo: Path,
    plan: Plan,
    allow_system: bool = False,
    allow_remote: bool = False,
    keep_going: bool = False,
    timeout: float = 1800,
    fresh_home: bool = False,
    env: dict[str, str] | None = None,
    keep: bool = False,
) -> Outcome:
    repo = Path(git(repo, "rev-parse", "--show-toplevel"))
    tmp = Path(tempfile.mkdtemp(prefix="clonecheck-"))
    dest = tmp / repo.name
    commit = fresh_clone(repo, dest)
    outcome = Outcome(repo, commit, plan, uncommitted=uncommitted(repo), workdir=dest if keep else None)
    runnable: list[tuple[int, Step]] = []
    for n, step in enumerate(plan.steps, 1):
        why = classify(step.command, allow_system, allow_remote)
        if why:
            outcome.results.append(StepResult(step, "skipped", reason=SKIP_REASONS[why]))
        else:
            runnable.append((n, step))
            outcome.results.append(StepResult(step, "not-run"))
    run_env = dict(env if env is not None else os.environ)
    run_env.setdefault("CI", "1")
    if fresh_home:
        home = tmp / "home"
        home.mkdir()
        run_env["HOME"] = str(home)
    bash = shutil.which("bash") or "bash"
    proc = subprocess.Popen(
        [bash, "--noprofile", "--norc", "-c", script(runnable, keep_going)],
        cwd=dest,
        env=run_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )
    lines: list[tuple[float, str]] = []

    def reader() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            lines.append((time.monotonic(), line.rstrip("\n")))

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
    thread.join(timeout=5)
    ended = time.monotonic()
    found = parse(lines)
    for n, _step in runnable:
        r = outcome.results[n - 1]
        info = found.get(n)
        if not info:
            continue
        r.output = info.get("output", "")
        if info["code"] is None:
            r.status = "timeout" if timed_out else "failed"
            r.seconds = ended - info["start"]
        else:
            r.code = info["code"]
            r.status = "ok" if r.code == 0 else "failed"
            r.seconds = max(0.0, info.get("end", 0) - info["start"])
        if r.status != "ok":
            r.hint = diagnose(r, repo, dest)
    if not keep:
        shutil.rmtree(tmp, ignore_errors=True)
    return outcome


MISSING_FILE = [
    r"cannot stat '([^']+)'",
    r"No such file or directory: '([^']+)'",
    r"([\w./-]+): No such file or directory",
    r"ENOENT[^']*'([^']+)'",
    r"Could not open requirements file: \[Errno 2\] No such file or directory: '([^']+)'",
    r"can't open file '([^']+)'",
]


def diagnose(r: StepResult, repo: Path, clone: Path) -> str:
    out = r.output
    if r.status == "timeout":
        return "still running when the time ran out; is it waiting for input or serving something?"
    for pattern in MISSING_FILE:
        m = re.search(pattern, out)
        if m:
            name = m.group(1)
            rel = name[len(str(clone)) + 1 :] if name.startswith(str(clone)) else name
            if (repo / rel).exists() and not (clone / rel).exists():
                ignored = subprocess.run(["git", "check-ignore", "-q", rel], cwd=repo).returncode == 0
                why = "it is in .gitignore" if ignored else "it was never committed"
                return f"{rel} exists in your folder but not in a fresh clone: {why}"
            return f"{rel} is missing in a fresh clone"
    m = re.search(r"(?:command not found|not found): ?([\w.+-]+)|([\w.+-]+): command not found", out)
    if r.code == 127 or m:
        tool = (m.group(1) or m.group(2)) if m else r.step.command.split()[0]
        return f"`{tool}` is not installed here, and the instructions don't say how to get it"
    m = re.search(r'Missing script: "?([\w:.-]+)', out)
    if m:
        return f"package.json has no `{m.group(1)}` script"
    m = re.search(r"No module named '?([\w.]+)", out)
    if m:
        return f"Python module `{m.group(1)}` is not installed by an earlier step"
    m = re.search(r"requires a different Python|requires-python|Requires-Python|engine \"node\" is incompatible", out)
    if m:
        return "the instructions don't pin the language version this project needs"
    return ""
