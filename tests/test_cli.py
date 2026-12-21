import json
import shutil
import sys

import pytest

from clonecheck.cli import main


def test_not_a_repo(tmp_path):
    assert main([str(tmp_path)]) == 2


def test_no_steps(make_repo, capsys):
    repo = make_repo({"README.md": "# x\n"})
    assert main([str(repo)]) == 2
    assert "no setup commands" in capsys.readouterr().err


def test_dry_run(make_repo, capsys):
    repo = make_repo({"AGENTS.md": "## Setup\n\n```sh\nmake\nbrew install jq\n```\n"})
    assert main(["--dry-run", str(repo)]) == 0
    out = capsys.readouterr().out
    assert "make" in out and "skip: installs system packages" in out


@pytest.mark.skipif(shutil.which("bash") is None or sys.platform == "win32", reason="needs bash")
def test_run_json_and_write_setup(make_repo, capsys, tmp_path):
    repo = make_repo({"AGENTS.md": "## Setup\n\n```sh\necho ok\n```\n"})
    target = tmp_path / "setup.sh"
    assert main(["--format", "json", "--write-setup", str(target), str(repo)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["steps"][0]["status"] == "ok"
    assert "echo ok" in target.read_text()
    assert main(["--step", "false", str(repo)]) == 1
