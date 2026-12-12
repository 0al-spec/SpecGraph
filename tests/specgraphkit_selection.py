"""Run explicitly with SPECGRAPH_KIT_NEXT set to the built S3 query."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXPORT = ROOT / "tools/specgraphkit_snapshot.py"
A, B, C = ("SG-SPEC-0001", "SG-SPEC-0002", "SG-SPEC-0003")


def export(root: Path) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, str(EXPORT), "--workspace", str(root)],
        cwd=ROOT,
        capture_output=True,
        check=False,
    )


def query(snapshot: bytes) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [os.environ["SPECGRAPH_KIT_NEXT"]], input=snapshot, capture_output=True, check=False
    )


def graph_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted((root / "specs/nodes").glob("*.yaml")):
        digest.update(path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def compare(root: Path, supervisor, monkeypatch, tmp_path: Path) -> dict:
    """Run the two selectors on the same nodes with isolated, empty queues."""
    before = graph_digest(root)
    exported = export(root)
    assert exported.returncode == 0, exported.stderr
    facts = json.loads(exported.stdout)
    assert facts["refactor_queue"] == facts["proposal_queue"] == []
    monkeypatch.setattr(supervisor, "RUNS_DIR", tmp_path / "reference-runs")
    nodes = supervisor.load_specs_from_dir(root / "specs/nodes")
    selected, queued = supervisor.pick_next_work_item(nodes)
    assert queued is None
    ids = {node.id for node in nodes}
    assert ids == {row["id"] for row in facts["nodes"]}
    missing_inputs = {
        n.id: sorted({p for p in n.inputs if not (root / p).is_file()}) for n in nodes
    }
    reference = {
        "selected_id": selected.id if selected else None,
        "selection_mode": supervisor.selection_mode_for_node(selected, nodes) if selected else None,
        "pending_gates": [
            {"spec_id": gate["spec_id"], "gate_state": gate["gate_state"]}
            for gate in supervisor.pending_gate_actions(nodes)
        ],
        "missing_dependencies": {
            n.id: sorted(set(n.depends_on) - ids) for n in nodes if set(n.depends_on) - ids
        },
        "missing_inputs": {key: paths for key, paths in missing_inputs.items() if paths},
    }
    result = query(exported.stdout)
    assert result.returncode == 0, result.stderr
    observation = json.loads(result.stdout)
    assert observation == reference
    assert graph_digest(root) == before
    print("S3", before, hashlib.sha256(exported.stdout).hexdigest(), reference["selected_id"])
    return observation


def test_checkout_graph(supervisor_module, monkeypatch, tmp_path: Path) -> None:
    # The CLI refuses live work queues. Use a clean checkout for the comparison.
    compare(ROOT, supervisor_module, monkeypatch, tmp_path)


def write_nodes(root: Path, rows: list[dict]) -> None:
    folder = root / "specs/nodes"
    folder.mkdir(parents=True)
    for row in rows:
        path = folder / (row["id"] + ".yaml")
        path.write_text(json.dumps({"kind": "spec", "status": "outlined", **row}), encoding="utf-8")


@pytest.mark.parametrize(
    "rows, selected, mode",
    [
        (
            [{"id": A}, {"id": B, "depends_on": [A]}, {"id": C, "maturity": 0.7}],
            C,
            "default_refine",
        ),
        ([{"id": B}, {"id": A}], A, "default_refine"),
        ([{"id": A, "gate_state": "review_pending"}, {"id": B}], B, "default_refine"),
        ([{"id": A, "gate_state": "retry_pending"}], A, "default_refine"),
        (
            [{"id": A, "gate_state": "review_pending"}, {"id": B, "gate_state": "blocked"}],
            None,
            None,
        ),
        ([{"id": A, "status": "specified", "depends_on": [C]}], None, None),
        ([{"id": A, "depends_on": [B]}, {"id": B, "status": "frozen"}], A, "default_refine"),
        (
            [
                {"id": A, "status": "specified", "depends_on": [B]},
                {"id": B, "status": "specified", "depends_on": [C]},
                {"id": C},
            ],
            B,
            "ancestor_reconcile",
        ),
        ([{"id": A, "status": "linked", "last_outcome": "retry"}], A, "linked_continuation"),
        (
            [
                {
                    "id": A,
                    "status": "linked",
                    "depends_on": [B],
                    "last_gate_decision": "approve",
                    "last_gate_at": "2026-05-01T09:00:00.000001Z",
                    "last_run_at": "2026-05-01T12:00:00+03:00",
                }
            ],
            None,
            None,
        ),
        ([{"id": A, "inputs": ["missing.md"]}], A, "default_refine"),
    ],
)
def test_graph_observation(rows, selected, mode, tmp_path, supervisor_module, monkeypatch):
    write_nodes(tmp_path, rows)
    observed = compare(tmp_path, supervisor_module, monkeypatch, tmp_path)
    assert (observed["selected_id"], observed["selection_mode"]) == (selected, mode)


def test_input_availability_is_advisory(tmp_path, supervisor_module, monkeypatch):
    write_nodes(tmp_path, [{"id": A, "inputs": ["notes.txt"]}])
    before = compare(tmp_path, supervisor_module, monkeypatch, tmp_path)
    assert before["missing_inputs"] == {A: ["notes.txt"]}
    (tmp_path / "notes.txt").write_text("present", encoding="utf-8")
    after = compare(tmp_path, supervisor_module, monkeypatch, tmp_path)
    assert after["missing_inputs"] == {}
    assert before["selected_id"] == after["selected_id"] == A


@pytest.mark.parametrize(
    "change",
    [
        {"depends_on": "not-a-list"},
        {"inputs": ["../outside.md"]},
        {"maturity": ".nan"},
        {"inputs": [None]},
    ],
)
def test_invalid_facts_produce_no_snapshot(tmp_path, change):
    write_nodes(tmp_path, [{"id": A, **change}])
    result = export(tmp_path)
    assert result.returncode == 2 and not result.stdout
    assert b"Cannot export S3 snapshot" in result.stderr


def test_ambiguous_yaml_produces_no_snapshot(tmp_path):
    write_nodes(tmp_path, [{"id": A}])
    path = tmp_path / "specs/nodes" / f"{A}.yaml"
    path.write_text(f"id: {A}\nstatus: linked\nstatus: outlined\n", encoding="utf-8")
    result = export(tmp_path)
    assert result.returncode == 2 and not result.stdout


def test_refuse_incomplete_snapshot(tmp_path: Path) -> None:
    write_nodes(tmp_path, [{"id": A}])
    original = json.loads(export(tmp_path).stdout)
    for field in (
        "refactor_queue",
        "proposal_queue",
        "available_inputs",
        "nodes",
        "schema_version",
    ):
        partial = original.copy()
        del partial[field]
        result = query(json.dumps(partial).encode())
        assert result.returncode == 2 and json.loads(result.stdout)["error"]
    for name in ("refactor_queue", "proposal_queue"):
        queue = tmp_path / "runs" / f"{name}.json"
        queue.parent.mkdir(exist_ok=True)
        for content in ("[{}]", "null", "{"):
            queue.write_text(content, encoding="utf-8")
            failure = export(tmp_path)
            assert failure.returncode == 2 and not failure.stdout
        queue.unlink()
