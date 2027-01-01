import json
from pathlib import Path

import pytest

from specgraph.cli import main


@pytest.fixture(autouse=True)
def source_tools(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "tools"))


@pytest.mark.parametrize("location", ["root", "nested"])
def test_scope_locations(location):
    from spec_yaml import validate_scope

    for scope in ({"in": ["included"], "out": []}, {"out": ["excluded"]}):
        data = {"scope": scope}
        assert not validate_scope(data if location == "root" else {"specification": data})


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ({"specification": {"out_of_scope": ["lost"]}}, "specification.out_of_scope"),
        ({"inScope": []}, "inScope"),
        ({"scope": {"out_of_scope": ["lost"]}}, "scope.out_of_scope"),
        ({"scope": {"out": "lost"}}, "scope.out"),
        ({"scope": {"in": [" "]}}, "scope.in"),
        ({"scope": ["lost"]}, "scope"),
        ({"scope": {}, "specification": {"scope": {"out": ["lost"]}}}, "shadows"),
    ],
)
def test_invisible_scope(data, field):
    from spec_yaml import validate_scope

    assert field in validate_scope(data)[0]


def test_doctor_separates_project_from_workspace(tmp_path, capsys):
    ws = tmp_path / "knowledge"
    project = tmp_path / "product"
    project.mkdir()
    args = ["doctor", "--project", str(project), "--workspace", str(ws)]

    def check(code):
        assert main(args) == code
        return json.loads(capsys.readouterr().out)

    empty = check(1)
    assert not ws.exists() and not list(project.iterdir())
    assert empty["node_count"] == 0 and len(empty["issues"]) == 2
    assert all(r["status"] == "missing" for r in empty["skill_preview"]["skills"])
    assert main(["skill", "sync", "--project", str(project), "--apply"]) == 0
    capsys.readouterr()
    nodes = ws / "specs/nodes"
    nodes.mkdir(parents=True)
    config = ws / "specgraph.project.yaml"
    config.write_text(
        "artifact_kind: specgraph_project_config\n"
        "schema_version: 1\nproject_id: product\nworkspace:\n  specs_root: specs/\n"
    )
    assert check(1)["node_count"] == 0
    node = nodes / "P-SPEC-0001.yaml"
    body = (
        "id: P-SPEC-0001\ncreated_at: '2026-01-01T00:00:00Z'\nupdated_at: '2026-01-01T00:00:00Z'\n"
    )
    node.write_text(body + "specification:\n  out_of_scope: []\n")
    assert "specification.out_of_scope" in check(1)["issues"][0]
    node.write_text(body.replace("0001", "0002"))
    assert "expected id" in check(1)["issues"][0]
    node.write_text(body)
    assert check(0)["status"] == "passed"
    skill = project / ".codex/skills/specgraph-adopt/SKILL.md"
    skill.write_text("local")
    assert check(1)["skill_preview"]["blocked"]
    assert skill.read_text() == "local"
    node.unlink()
    node.symlink_to(config)
    assert main(args) == 2
    assert "Unsafe node" in capsys.readouterr().err
