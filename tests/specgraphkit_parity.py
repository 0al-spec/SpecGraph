"""Optional S1/S2 comparison. Run explicitly with the built reader and one Python engine."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from tools.spec_yaml import load_yaml_text

from test_product_workspace_next_moves import write_workspace

ROOT = Path(__file__).resolve().parents[1]
NODES = ROOT / "specs/nodes"
SEED = NODES / "SG-SPEC-0001.yaml"
TOOLS = {"lint": "spec_yaml_lint.py", "next-move": "product_workspace_next_moves.py"}
STATUSES = ("idea", "stub", "outlined", "specified", "linked", "reviewed", "frozen")


def node(status: str | None = "idea", extra: str = "") -> bytes:
    return (
        "id: SG-SPEC-0001\ntitle: Экзамен\nkind: spec\n"
        "created_at: '2026-11-16T06:00:00Z'\nupdated_at: '2026-11-16T06:00:00Z'\n"
        + (f"status: {status}\n" if status is not None else "")
        + "acceptance:\n- One criterion.\n"
        + extra
    ).encode()


# Expectations belong to the examples, independent of the two readers.
# Each row records mode, bytes, the Python lint exit and the requested narrow decision.
CASES = {
    **{f"canonical-{s}": ("canonical", node(s), 0, "known") for s in STATUSES},
    "real-seed": ("canonical", None, 0, "known"),
    "canonical-draft": ("canonical", node("draft"), 0, "unknown"),
    "other-status": ("canonical", node("unspecified"), 0, "unknown"),
    "canonical-omitted": ("canonical", node(None), 0, "known"),
    "canonical-null": ("canonical", node("null"), 0, "unknown"),
    "quoted-space": ("canonical", node("' linked '"), 0, "known"),
    "empty-string": ("canonical", node("''"), 0, "unknown"),
    "draft": ("draft", node("draft"), 0, "pass"),
    "wrong-id": ("draft", node("draft").replace(b"0001", b"9999"), 0, "fail"),
    "wrong-kind": ("draft", node("draft").replace(b"kind: spec", b"kind: decision"), 0, "fail"),
    "draft-omitted": ("draft", node(None), 0, "pass"),
    "draft-null": ("draft", node("null"), 0, "fail"),
    "draft-bool": ("draft", node("true"), 0, "fail"),
    "draft-implicit": ("draft", node("yes"), 1, "fail"),
    "draft-quoted": ("draft", node("'yes'"), 0, "pass"),
    "draft-number": ("draft", node("123"), 0, "fail"),
    "draft-ts": ("draft", node("2026-12-12"), 0, "fail"),
    "draft-ts-quoted": ("draft", node("'2026-12-12'"), 0, "pass"),
    "draft-bad-secondary": ("draft", node(extra="draft_status: null\n"), 0, "fail"),
    "bad-time": ("canonical", node().replace(b"2026-11-16T06:00:00Z", b"impossible"), 1, "known"),
    "spacing": ("canonical", node().replace(b"kind: spec", b"kind:  spec"), 1, "known"),
    "extension": ("canonical", node(extra="future: extra\n"), 0, "known"),
    "nested-status": ("canonical", node(extra="metadata:\n  status: draft\n"), 0, "known"),
    "quoted-merge": ("canonical", node("linked", "'<<': unknown\n"), 0, "known"),
    "duplicate": ("canonical", node(extra="status: linked\n"), 1, "duplicate_keys"),
    "nested-duplicate": ("draft", node("draft", "extra:\n  x: 1\n  x: 2\n"), 1, "duplicate_keys"),
    "multi-doc": ("draft", node("draft") + b"---\nid: other\n", 1, "malformed_yaml"),
    "malformed": ("draft", b"id: [\n", 1, "malformed_yaml"),
    "bad-alias": ("canonical", node("*missing"), 1, "malformed_yaml"),
    "merge": (
        "canonical",
        node(None, "template: &base\n  status: reviewed\n<<: *base\n"),
        1,
        "unsupported_merge_key",
    ),
    "draft-merge": (
        "draft",
        node(None, "template: &base\n  status: 2\n<<: *base\n"),
        1,
        "unsupported_merge_key",
    ),
    "anchor": (
        "canonical",
        node("*state").replace(b"status:", b"sample: &state linked\nstatus:"),
        1,
        "known",
    ),
    "draft-anchor": (
        "draft",
        node("*state").replace(b"status:", b"sample: &state draft\nstatus:"),
        1,
        "pass",
    ),
}


def python_cli(root: Path, tool: str, *args: str) -> subprocess.CompletedProcess:
    launcher = os.getenv("SPECGRAPH_BOOTSTRAP_LAUNCHER")
    command = (
        [str(Path(launcher).resolve()), "--workspace", root, tool, "--"]
        if launcher
        else [sys.executable, ROOT / "tools" / TOOLS[tool], "--workspace-root", root]
    )
    return subprocess.run([*command, *args], cwd=root, capture_output=True, timeout=30)


def snapshot(root: Path) -> dict[Path, str]:
    return {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}


def inspect(root: Path, mode: str, path: Path, raw: bytes | None) -> dict:
    reader = Path(os.environ["SPECGRAPH_KIT_READER"]).resolve(strict=True)
    before = snapshot(root)
    expected = None if raw is None else hashlib.sha256(raw).hexdigest()
    if before.get(path) != expected:
        raise ValueError("missing or changed comparison input")
    result = subprocess.run([reader, mode, path], cwd=root, capture_output=True, timeout=10)
    if snapshot(root) != before:
        raise ValueError("reader changed the comparison workspace")
    assert result.returncode in (0, 2), result.stderr
    report = json.loads(result.stdout)
    assert (result.returncode == 0) == (report["parse"] == "ok")
    if report["canonical_status"] == "unknown":
        assert report["status_diagnostic"] == {
            "code": "unsupported_canonical_status",
            "field": "status",
        }
    else:
        assert "status_diagnostic" not in report
    return report


@pytest.mark.parametrize("case", CASES)
def test_comparison(case: str, tmp_path: Path) -> None:
    mode, fixture, lint_exit, expected = CASES[case]
    raw = SEED.read_bytes() if fixture is None else fixture
    write_workspace(tmp_path)
    relative = ("docs/drafts/" if mode == "draft" else "specs/nodes/") + SEED.name
    path = tmp_path / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)

    print(case, mode, relative, hashlib.sha256(raw).hexdigest())
    lint = python_cli(tmp_path, "lint", relative)
    assert lint.returncode == lint_exit, (lint.stdout, lint.stderr)
    (file,) = json.loads(lint.stdout)["files"]
    assert file["path"] == relative
    if case == "spacing":
        assert "format" in json.loads(lint.stdout)["format_command"]
    if case == "bad-time":
        assert any("created_at is invalid" in issue for issue in file["issues"])
    swift = inspect(tmp_path, mode, path, raw)
    if expected not in {"pass", "fail", "known", "unknown"}:
        assert file["checks_run"] == ["yaml_mapping_and_unique_keys"]
        assert swift["parse"] == expected
        assert swift["canonical_status"] == swift["draft_identity"] == "not_requested"
        return

    assert "spec_timestamps" in file["checks_run"]
    assert swift["parse"] == "ok"
    if mode == "draft":
        move = python_cli(tmp_path, "next-move", "--candidate-file", relative)
        assert swift["canonical_status"] == "not_requested"
        assert swift["draft_identity"] == expected
        if expected == "pass":
            assert move.returncode == 0, move.stderr
            candidate = json.loads(move.stdout)
            assert candidate["canonical"] is False
            assert candidate["source"]["sha256"] == hashlib.sha256(raw).hexdigest()
        else:
            reason = (
                b"candidate must have kind: spec and an id matching its filename"
                if case in {"wrong-id", "wrong-kind"}
                else b"candidate status and draft_status must be strings when present"
            )
            assert move.returncode == 1 and move.stderr.strip() == reason
    else:
        move = python_cli(tmp_path, "next-move", "--target-spec", SEED.stem)
        assert swift["draft_identity"] == "not_requested"
        assert swift["canonical_status"] == expected
        assert swift["missing_required_fields"] == (
            ["status"] if case == "canonical-omitted" else []
        )
        if expected == "known":
            assert move.returncode == 0, move.stderr
            assert json.loads(move.stdout)["scope"]["selected_spec_ids"] == [SEED.stem]
        else:
            assert move.returncode == 1 and move.stderr.startswith(b"unsupported canonical status")
    assert path.read_bytes() == raw


@pytest.mark.parametrize(
    "literal, effective, source, rejection",
    [
        ("reviewed", "reviewed", "authored", None),
        ("' linked '", "linked", "trimmed", None),
        ("draft", "draft", "authored", "draft"),
        ("' draft '", "draft", "trimmed", "draft"),
        ("Linked", "Linked", "authored", "Linked"),
        ("''", "", "authored", ""),
        ("null", None, "null", "None"),
        ("true", None, "non_string", "True"),
    ],
)
def test_seed_status_edit(
    tmp_path: Path, literal: str, effective: str | None, source: str, rejection: str | None
) -> None:
    """Edit only the seed's top-level status. Its lifecycle table stays intact."""
    text = SEED.read_text(encoding="utf-8")
    (field,) = re.finditer(r"^status: .*$", text, re.MULTILINE)
    raw = (text[: field.start()] + "status: " + literal + text[field.end() :]).encode()
    write_workspace(tmp_path)
    path = tmp_path / "specs/nodes" / SEED.name
    path.write_bytes(raw)
    print("seed edit", literal, hashlib.sha256(raw).hexdigest())
    move = python_cli(tmp_path, "next-move", "--target-spec", SEED.stem)
    swift = inspect(tmp_path, "canonical", path, raw)
    assert swift["parse"] == "ok" and swift["draft_identity"] == "not_requested"
    assert swift["fields"]["id"] == SEED.stem
    assert swift["effective_status"] == effective
    assert swift["effective_status_source"] == source
    assert swift["status_location"] == {
        "line": text.count("\n", 0, field.start()) + 1,
        "column": len("status: ") + 1,
    }
    if rejection is None:
        assert move.returncode == 0, move.stderr
        assert json.loads(move.stdout)["scope"]["selected_spec_ids"] == [SEED.stem]
        assert swift["canonical_status"] == "known"
    else:
        assert move.returncode == 1
        assert move.stderr.decode().rstrip("\n") == (
            f"unsupported canonical status for {SEED.stem}: {rejection}"
        )
        assert swift["canonical_status"] == "unknown"


def test_graph_projection(tmp_path: Path) -> None:
    policy = json.loads((ROOT / "tools/swift_typed_tooling_policy.json").read_bytes())
    (contract,) = [c for c in policy["artifact_contracts"] if c["artifact_id"] == "spec_node_yaml"]
    assert set(contract["required_fields"]) == {"id", "title", "status"}
    vocabulary = load_yaml_text(SEED.read_text(encoding="utf-8"))["specification"]["lifecycle"]
    assert {row["name"] for row in vocabulary["statuses"]} == set(STATUSES)
    paths = sorted(NODES.glob("*.yaml"))
    assert SEED in paths
    manifest = hashlib.sha256()
    for source in paths:
        raw = source.read_bytes()
        manifest.update(source.name.encode() + b"\0" + hashlib.sha256(raw).digest())
        node = load_yaml_text(raw.decode())
        copy = tmp_path / source.name
        copy.write_bytes(raw)
        swift = inspect(tmp_path, "canonical", copy, raw)
        fields = {key: node[key] for key in ("id", "title", "status", "kind") if key in node}
        assert swift["fields"] == fields, source.name
        assert swift["fields"]["id"] == source.stem
        assert swift["canonical_status"] == "known" and node["status"] in STATUSES, source.name
        assert swift["missing_required_fields"] == [], source.name
        copy.unlink()
    print(f"Compared {len(paths)} spec nodes, manifest SHA-256 {manifest.hexdigest()}")


def test_missing_input(tmp_path: Path) -> None:
    swift = inspect(tmp_path, "canonical", tmp_path / SEED.name, None)
    assert swift["parse"] == "input_error"
    assert swift["canonical_status"] == swift["draft_identity"] == "not_requested"


def test_reject_changed_input(tmp_path: Path) -> None:
    path = tmp_path / SEED.name
    path.write_bytes(node("linked"))
    with pytest.raises(ValueError, match="changed comparison input"):
        inspect(tmp_path, "canonical", path, node("stub"))


def test_reject_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / SEED.name
    path.write_bytes(node())

    def mutate(*args, **kwargs):
        path.write_bytes(node("frozen"))
        return subprocess.CompletedProcess(args, 0, b'{"parse":"ok"}')

    monkeypatch.setattr(subprocess, "run", mutate)
    with pytest.raises(ValueError, match="changed the comparison workspace"):
        inspect(tmp_path, "canonical", path, node())
