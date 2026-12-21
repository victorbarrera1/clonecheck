from clonecheck.extract import blocks, commands, plan_for

README = """# Shop

## Usage

```bash
shop serve --port 8000
```

## Development

Clone it and set it up:

```bash
git clone https://github.com/acme/shop.git
cd shop
python3 -m venv .venv \\
  --upgrade-deps
. .venv/bin/activate  # activate it
```

```console
$ make build
building...
$ make test
ok
```

```python
print("not a shell block")
```

## Deployment

```bash
fly deploy
```
"""


def test_blocks_and_headings():
    found = blocks(README)
    assert [(h, lang) for h, lang, _, _ in found] == [
        ("Shop › Usage", "bash"),
        ("Shop › Development", "bash"),
        ("Shop › Development", "console"),
        ("Shop › Development", "python"),
        ("Shop › Deployment", "bash"),
    ]


def test_commands_join_continuations_and_strip_prompts():
    assert [c for _, c in commands("bash", ["python3 -m venv .venv \\", "  --upgrade-deps", "# note", ""])] == [
        "python3 -m venv .venv --upgrade-deps"
    ]
    assert [c for _, c in commands("console", ["$ make build", "building...", "$ make test", "ok"])] == [
        "make build",
        "make test",
    ]
    assert [c for _, c in commands("bash", ["npm test  # all of them"])] == ["npm test"]


def test_plan_picks_setup_sections_and_drops_the_clone(make_repo):
    repo = make_repo({"README.md": README})
    plan = plan_for(repo)
    assert plan.source == "README.md"
    assert [s.command for s in plan.steps] == [
        "python3 -m venv .venv --upgrade-deps",
        ". .venv/bin/activate",
        "make build",
        "make test",
    ]


def test_agents_md_wins_over_readme(make_repo):
    repo = make_repo({"README.md": README, "AGENTS.md": "## Setup\n\n```sh\nuv sync\n```\n"})
    assert [s.command for s in plan_for(repo).steps] == ["uv sync"]


def test_other_repos_clones_are_kept(make_repo):
    text = "## Testing\n\n```bash\ngit clone https://github.com/other/fixtures /tmp/fx\nmake test\n```\n"
    repo = make_repo({"CONTRIBUTING.md": text})
    assert plan_for(repo).steps[0].command.startswith("git clone https://github.com/other/fixtures")


def test_source_reads_every_block(make_repo):
    repo = make_repo({"README.md": README})
    cmds = [s.command for s in plan_for(repo, source="README.md").steps]
    assert "shop serve --port 8000" in cmds and "fly deploy" in cmds
