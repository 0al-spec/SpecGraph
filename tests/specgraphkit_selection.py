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


def queue_bytes(root: Path) -> dict[str, bytes]:
    return {
        path.name: path.read_bytes()
        for path in (root / "runs").glob("*_queue.json")
        if path.name in {"refactor_queue.json", "proposal_queue.json"}
    }


def compare(root: Path, supervisor, monkeypatch, *, reader=query) -> dict:
    """Read exactly the same graph and raw queues with both implementations."""
    before = graph_digest(root)
    queues = queue_bytes(root)
    exported = export(root)
    assert exported.returncode == 0, exported.stderr
    facts = json.loads(exported.stdout)
    monkeypatch.setattr(supervisor, "RUNS_DIR", root / "runs")
    assert not supervisor.runtime_artifact_integrity_errors()
    nodes = supervisor.load_specs_from_dir(root / "specs/nodes")
    selected, queued = supervisor.pick_next_work_item(nodes)
    ids = {node.id for node in nodes}
    assert ids == {row["id"] for row in facts["nodes"]}
    missing_inputs = {
        n.id: sorted({p for p in n.inputs if not (root / p).is_file()}) for n in nodes
    }
    reference = {
        "selected_id": selected.id if selected else None,
        "selection_mode": supervisor.selection_mode_for_node(selected, nodes, queued)
        if selected
        else None,
        "pending_gates": [
            {"spec_id": gate["spec_id"], "gate_state": gate["gate_state"]}
            for gate in supervisor.pending_gate_actions(nodes)
        ],
        "missing_dependencies": {
            n.id: sorted(set(n.depends_on) - ids) for n in nodes if set(n.depends_on) - ids
        },
        "missing_inputs": {key: paths for key, paths in missing_inputs.items() if paths},
    }
    if queued:
        reference["selected_work_item_id"] = queued["id"]
    result = reader(exported.stdout)
    assert result.returncode == 0, result.stderr
    observation = json.loads(result.stdout)
    assert observation == reference
    assert graph_digest(root) == before
    assert queue_bytes(root) == queues
    print("S3", before, hashlib.sha256(exported.stdout).hexdigest(), reference["selected_id"])
    return observation


def test_checkout_graph(supervisor_module, monkeypatch) -> None:
    compare(ROOT, supervisor_module, monkeypatch)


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
    observed = compare(tmp_path, supervisor_module, monkeypatch)
    assert (observed["selected_id"], observed["selection_mode"]) == (selected, mode)


def test_input_availability_is_advisory(tmp_path, supervisor_module, monkeypatch):
    write_nodes(tmp_path, [{"id": A, "inputs": ["notes.txt"]}])
    before = compare(tmp_path, supervisor_module, monkeypatch)
    assert before["missing_inputs"] == {A: ["notes.txt"]}
    (tmp_path / "notes.txt").write_text("present", encoding="utf-8")
    after = compare(tmp_path, supervisor_module, monkeypatch)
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


SIGNAL = "missing_dependency_target"
SHAPE = "refinement_fan_out_pressure"


def refactor(key, target=B, signal=SIGNAL, **fields):
    return dict(id=key, spec_id=target, signal=signal, work_item_type="graph_refactor") | fields


def proposal(target=B, signal=SIGNAL, **fields):
    return dict(spec_id=target, signal=signal) | fields


def write_queues(root: Path, refactors: list, proposals: list) -> None:
    runs = root / "runs"
    runs.mkdir(exist_ok=True)
    for name, rows in (("refactor", refactors), ("proposal", proposals)):
        (runs / f"{name}_queue.json").write_text(json.dumps(rows), encoding="utf-8")


def test_export_only_selection_facts(tmp_path):
    write_nodes(tmp_path, [{"id": A}])
    write_queues(tmp_path, [], [])
    assert json.loads(export(tmp_path).stdout)["schema_version"] == 1
    write_queues(
        tmp_path,
        [refactor("task", signal=f" {SIGNAL} ", execution_policy="emit_proposal")],
        [proposal(details={"notes": "private"}, status=" applied ")],
    )
    output = export(tmp_path)
    assert output.returncode == 0, output.stderr
    data = json.loads(output.stdout)
    assert data["schema_version"] == 2
    assert data["refactor_queue"] == [
        refactor("task", signal=f" {SIGNAL} ", status="proposed", refactor_kind="")
    ]
    assert data["proposal_queue"] == [proposal(status="applied")]
    assert b"private" not in output.stdout and b"execution_policy" not in output.stdout
    assert data["queue_policy"]["refactor_signal_priority"][SIGNAL] == 0
    assert SHAPE in data["queue_policy"]["subtree_shape_signals"]


@pytest.mark.parametrize(
    "refactors, proposals, winner",
    [
        ([refactor("b", execution_policy="emit_proposal")], [], "b"),
        ([refactor("b")], [proposal()], None),
        ([refactor("b")], [proposal(status=" pending_review ")], None),
        ([refactor("b")], [proposal(status="review_pending")], None),
        ([refactor("b")], [proposal(status="applied")], "b"),
        ([refactor("b")], [proposal(A), proposal(signal="oversized_spec")], "b"),
        ([refactor("b", status="retry_pending", refactor_kind="split_oversized_spec")], [], "b"),
        ([refactor("b", status="applied")], [], None),
        ([refactor("b", work_item_type="governance_proposal")], [], None),
        ([refactor("b", signal=SHAPE, execution_policy="direct_graph_update")], [], None),
        ([refactor("b", signal="retrospective_refactor_candidate")], [], None),
        ([refactor("unknown", target="absent"), refactor("gated", target=C)], [], None),
        ([refactor("z"), refactor("a")], [], "a"),
        ([refactor("a", signal=f" {SIGNAL} "), refactor("b", signal="oversized_spec")], [], "b"),
        ([refactor("a", signal=f" {SIGNAL} ")], [proposal()], None),
        ([refactor("a", signal="café")], [proposal(signal="cafe\u0301")], "a"),
    ],
)
def test_refactor_precedence(
    refactors, proposals, winner, tmp_path, supervisor_module, monkeypatch
):
    write_nodes(
        tmp_path, [{"id": A}, {"id": B, "status": "reviewed"}, {"id": C, "gate_state": "blocked"}]
    )
    write_queues(tmp_path, refactors, proposals)
    report = compare(tmp_path, supervisor_module, monkeypatch)
    assert report["selected_id"] == (B if winner else A)
    assert report.get("selected_work_item_id") == winner
    assert report["pending_gates"] == [{"spec_id": C, "gate_state": "blocked"}]


def test_signal_precedes_dependency_count_and_maturity(tmp_path, supervisor_module, monkeypatch):
    write_nodes(tmp_path, [{"id": A}, {"id": B, "maturity": 1, "depends_on": [A]}, {"id": C}])
    write_queues(
        tmp_path, [refactor("a", A, "oversized_spec"), refactor("b"), refactor("c", C, "other")], []
    )
    assert compare(tmp_path, supervisor_module, monkeypatch)["selected_work_item_id"] == "b"
    write_queues(tmp_path, [refactor("b"), refactor("z", C)], [])
    assert compare(tmp_path, supervisor_module, monkeypatch)["selected_work_item_id"] == "z"


@pytest.mark.parametrize(
    "refactors,proposals,expected",
    [
        ([refactor("shape", signal=SHAPE, status="retry_pending")], [], None),
        ([], [proposal(signal="techspec_handoff_candidate")], None),
        ([], [proposal(signal=SHAPE, status="applied")], B),
        ([], [proposal(A, SHAPE), proposal()], B),
    ],
)
def test_continuation_suppression(
    refactors, proposals, expected, tmp_path, supervisor_module, monkeypatch
):
    write_nodes(tmp_path, [{"id": B, "status": "linked", "last_outcome": "retry"}])
    write_queues(tmp_path, refactors, proposals)
    assert compare(tmp_path, supervisor_module, monkeypatch)["selected_id"] == expected


@pytest.mark.parametrize(
    "refactors,proposals",
    [
        ([refactor("same"), refactor("same")], []),
        ([refactor(" ")], []),
        ([refactor("task", status=None)], []),
        ([refactor("task")], [proposal(signal=[])]),
        ([], [proposal(), None]),
    ],
)
def test_invalid_queue_aborts_export(refactors, proposals, tmp_path):
    write_nodes(tmp_path, [{"id": A}])
    write_queues(tmp_path, refactors, proposals)
    failed = export(tmp_path)
    assert failed.returncode == 2 and not failed.stdout
    assert b"queue" in failed.stderr


@pytest.mark.parametrize("invalid", ["duplicate_key", "nonfinite", "symlink", "directory"])
def test_invalid_queue_source(tmp_path, invalid):
    write_nodes(tmp_path, [{"id": A}])
    write_queues(tmp_path, [], [])
    path = tmp_path / "runs/proposal_queue.json"
    if invalid == "duplicate_key":
        path.write_text('[{"spec_id":"x","signal":"a","signal":"b"}]')
    elif invalid == "nonfinite":
        path.write_text('[{"spec_id":"x","signal":"a","metadata":NaN}]')
    elif invalid == "symlink":
        path.unlink()
        path.symlink_to("refactor_queue.json")
    else:
        path.unlink()
        path.mkdir()
    result = export(tmp_path)
    assert result.returncode == 2 and not result.stdout
    assert b"proposal_queue" in result.stderr
