"""Keep landing-only builds small without losing the required ontology check."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"


def workflow(name):
    return yaml.safe_load((WORKFLOWS / f"{name}.yml").read_text())


@pytest.mark.parametrize("event", ["pull_request", "push"])
def test_landing_routes_to_static_build(event):
    # PyYAML treats the unquoted Actions key "on" as True.
    for name in (
        "python-ci",
        "ontology-release-compatibility",
        "native-runtime",
        "specdraft-distribution",
    ):
        ignored = workflow(name)[True][event]["paths-ignore"]
        assert "landing/**" in ignored
        assert "tools/landing/**" not in ignored
    static = workflow("publish-static-artifacts")
    assert "landing/**" in static[True][event]["paths"]
    steps = static["jobs"]["build"]["steps"]
    tests = next(step for step in steps if step.get("name") == "Test landing page")
    assert tests["run"] == "python -m pytest -q tests/test_landing_page.py"
    assert "if" not in tests
    assert "paths-ignore" not in (workflow("ontology-name-collisions")[True][event] or {})


@pytest.mark.parametrize(
    ("paths", "skip"),
    [
        (["landing/index.html", "landing/ru/style.css"], True),
        (["landing/index.html", "specs/node.yaml"], False),
        (["tools/landing/check.py"], False),
        (["src/old.py", "landing/new.py"], False),
    ],
)
def test_required_check_scope(tmp_path, paths, skip):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    git("config", "user.name", "CI Test")
    git("config", "user.email", "ci@example.invalid")
    git("remote", "add", "origin", str(tmp_path))
    git("commit", "--allow-empty", "-qm", "base")
    base = git("rev-parse", "HEAD")
    for path in paths:
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("content")
    git("add", ".")
    git("commit", "-qm", "candidate")
    steps = workflow("ontology-name-collisions")["jobs"]["ontology-name-collisions"]["steps"]
    scope = next(step for step in steps if step.get("id") == "scope")
    output = tmp_path / "output"
    output.touch()
    subprocess.run(
        ["bash", "-c", scope["run"]],
        cwd=tmp_path,
        env={**os.environ, "BASE": base, "GITHUB_OUTPUT": str(output)},
        check=True,
    )
    assert ("landing_only=true" in output.read_text()) == skip
    for step in steps[steps.index(scope) + 1 :]:
        assert step["if"] == "steps.scope.outputs.landing_only != 'true'"
