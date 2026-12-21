import shutil
import sys

import pytest

from clonecheck.extract import plan_for
from clonecheck.report import markdown, setup_script, text
from clonecheck.runner import run

pytestmark = pytest.mark.skipif(shutil.which("bash") is None or sys.platform == "win32", reason="needs bash")

CONTRIB = """# Contributing

## Development setup

```bash
git clone https://github.com/acme/shop && cd shop
python3 -m venv .venv
. .venv/bin/activate
cp .env.example .env
python -c "import shop_config"
npm run dev
```
"""


def test_finds_the_first_broken_step_and_why(make_repo):
    repo = make_repo(
        {"CONTRIBUTING.md": CONTRIB, ".gitignore": ".env*\n.venv/\n"},
        untracked={".env.example": "API=1\n"},
    )
    o = run(repo, plan_for(repo))
    status = [r.status for r in o.results]
    assert status == ["ok", "ok", "failed", "not-run", "skipped"]
    fail = o.first_failure
    assert fail.step.command == "cp .env.example .env"
    assert fail.hint == ".env.example exists in your folder but not in a fresh clone: it is in .gitignore"
    report = text(o)
    assert "Step 3 breaks on a fresh clone" in report and "starts a long-running server" in report


def test_state_carries_between_steps_and_keep_going(make_repo):
    repo = make_repo({"x.txt": "1"})
    from clonecheck.extract import Plan, Step

    steps = [
        Step(c, "t", "t", i)
        for i, c in enumerate(
            [
                "export GREETING=hi",
                "cd sub 2>/dev/null || mkdir sub && cd sub",
                'test "$GREETING" = hi',
                'test "$(basename $PWD)" = sub',
                "false",
                "echo after",
            ],
            1,
        )
    ]
    o = run(repo, Plan("t", ["t"], steps), keep_going=True)
    assert [r.status for r in o.results] == ["ok", "ok", "ok", "ok", "failed", "ok"]


def test_missing_tool_hint(make_repo):
    repo = make_repo({"AGENTS.md": "## Setup\n\n```sh\nclonecheck-missing-tool install\n```\n"})
    o = run(repo, plan_for(repo))
    assert o.first_failure.hint.startswith("`clonecheck-missing-tool` is not installed")


def test_timeout(make_repo):
    repo = make_repo({"AGENTS.md": "## Setup\n\n```sh\necho start\nsleep 30\n```\n"})
    o = run(repo, plan_for(repo), timeout=2)
    assert [r.status for r in o.results] == ["ok", "timeout"]
    assert o.results[1].seconds >= 1.5


def test_setup_script_and_markdown(make_repo):
    repo = make_repo({"AGENTS.md": "## Setup\n\n```sh\necho one\nsudo apt-get install -y jq\necho two\n```\n"})
    o = run(repo, plan_for(repo))
    script = setup_script(o)
    assert "set -euo pipefail" in script and "\necho one\n" in script and "# sudo apt-get install -y jq" in script
    md = markdown(o)
    assert "echo two" in md and "installs system packages" in md


def test_committed_state_only(make_repo):
    repo = make_repo({"AGENTS.md": "## Setup\n\n```sh\ntest -f local.txt\n```\n"}, untracked={"local.txt": "x"})
    o = run(repo, plan_for(repo))
    assert o.first_failure is not None
