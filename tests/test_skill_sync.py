import json
from pathlib import Path

import pytest

from specgraph.cli import main
from specgraph.distribution import DEFAULT_SKILL, SKILL_FILES, skill_contents
from specgraph.skill_sync import CONTRIBUTORS, fingerprint
from specgraph.skill_versions import KNOWN

ROOT = Path(__file__).resolve().parents[1]


def run(capsys, code, *args):
    assert main(["skill", "sync", *map(str, args)]) == code
    output = capsys.readouterr()
    return json.loads(output.err if code == 2 else output.out)


def test_project_preview_install_repeat(tmp_path, capsys):
    args = ["--project", tmp_path]
    preview = run(capsys, 1, *args)
    assert {r["skill"] for r in preview["skills"]} == set(SKILL_FILES)
    assert not list(tmp_path.iterdir())
    assert all(r["status"] == "installed" for r in run(capsys, 0, *args, "--apply")["skills"])
    assert all(r["status"] == "current" for r in run(capsys, 0, *args)["skills"])
    for name in SKILL_FILES:
        assert fingerprint(skill_contents(name)) == KNOWN[name][0]


def test_update_known_copy_preserves_extras(tmp_path, capsys, monkeypatch):
    args = ["--project", tmp_path, "--name", DEFAULT_SKILL]
    run(capsys, 0, *args, "--apply")
    folder = tmp_path / ".codex/skills" / DEFAULT_SKILL
    old = {**skill_contents(), "SKILL.md": b"previous"}
    monkeypatch.setitem(KNOWN, DEFAULT_SKILL, (*KNOWN[DEFAULT_SKILL], fingerprint(old)))
    (folder / "SKILL.md").write_bytes(old["SKILL.md"])
    extra = folder / "local.md"
    extra.write_text("custom")
    assert run(capsys, 1, *args)["skills"][0]["status"] == "outdated"
    assert (folder / "SKILL.md").read_bytes() == b"previous"
    assert run(capsys, 0, *args, "--apply")["skills"][0]["status"] == "updated"
    assert (folder / "SKILL.md").read_bytes() == skill_contents()["SKILL.md"]
    assert extra.read_text() == "custom"


@pytest.mark.parametrize("missing", [False, True])
def test_modified_blocks_entire_batch(tmp_path, capsys, missing):
    args = ["--project", tmp_path, "--apply"]
    name = "specgraph-project-ontology"
    run(capsys, 0, *args, "--name", name)
    root = tmp_path / ".codex/skills"
    target = root / name / "SKILL.md"
    if missing:
        target.unlink()
    else:
        target.write_text("local addition")
    report = run(capsys, 1, *args)
    assert report["blocked"]
    assert {"skill": name, "status": "modified", "changed_files": ["SKILL.md"]} in report["skills"]
    assert not (root / DEFAULT_SKILL).exists()
    assert not target.exists() if missing else target.read_text() == "local addition"


@pytest.mark.parametrize(
    "part",
    [
        ".codex",
        ".codex/skills",
        f".codex/skills/{DEFAULT_SKILL}",
        f".codex/skills/{DEFAULT_SKILL}/references",
        f".codex/skills/{DEFAULT_SKILL}/SKILL.md",
    ],
)
def test_no_symlink_writes(tmp_path, capsys, part):
    link = tmp_path / part
    link.parent.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    link.symlink_to(outside)
    assert "error" in run(capsys, 2, "--project", tmp_path, "--apply")
    assert not list(outside.iterdir())


def test_contributors_require_explicit_matching_checkout(tmp_path, capsys):
    personal = tmp_path / "skills"
    args = ["--skills-dir", personal, "--apply"]
    run(capsys, 2, *args)
    run(capsys, 2, *args, "--contributors-from", tmp_path)
    run(capsys, 2, "--project", tmp_path, "--contributors-from", ROOT)
    run(capsys, 2, "--project", tmp_path, "--name", "../escape")
    assert not personal.exists()
    run(capsys, 0, *args, "--contributors-from", ROOT)
    assert {p.name for p in personal.iterdir()} == set(CONTRIBUTORS)
    for skill in CONTRIBUTORS:
        source = ROOT / ".codex/skills" / skill
        for path in source.rglob("*"):
            if path.is_file():
                assert (
                    personal / skill / path.relative_to(source)
                ).read_bytes() == path.read_bytes()


def test_no_abbreviated_apply(tmp_path):
    with pytest.raises(SystemExit):
        main(["skill", "sync", "--project", str(tmp_path), "--app"])
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("exists", "matches", "digest", "status", "writable", "safe"),
    [
        (False, False, "", "missing", True, True),
        (True, True, "new", "current", False, True),
        (True, False, "old", "outdated", True, True),
        (True, False, "local", "modified", False, False),
    ],
)
def test_sync_policy_without_filesystem(exists, matches, digest, status, writable, safe):
    from specgraph.recognized_skill_spec import classify
    from specgraph.safe_skill_selection_spec import SAFE_SELECTION
    from specgraph.skill_copy import Selection, SkillCopy
    from specgraph.writable_skill_spec import WRITABLE

    decision = classify(SkillCopy(exists, matches, digest, ("new", "old")))
    assert decision == status
    assert WRITABLE.is_satisfied_by(decision) is writable
    assert SAFE_SELECTION.is_satisfied_by(Selection(("missing", decision, "current"))) is safe


def test_denied_second_file_leaves_new_skill_retryable(tmp_path, capsys, monkeypatch):
    from specgraph import skill_sync

    args = ["--project", tmp_path, "--apply"]
    write = skill_sync._write

    def deny_reference(path, old, data):
        if path.name == "usage.md":
            assert (path.parent.parent / "SKILL.md").is_file()
            raise PermissionError("reference blocked")
        write(path, old, data)

    with monkeypatch.context() as patch:
        patch.setattr(skill_sync, "_write", deny_reference)
        assert run(capsys, 2, *args)["error"] == "reference blocked"
    assert not list((tmp_path / ".codex/skills").iterdir())
    assert all(row["status"] == "installed" for row in run(capsys, 0, *args)["skills"])
    assert all(row["status"] == "current" for row in run(capsys, 0, *args[:-1])["skills"])
