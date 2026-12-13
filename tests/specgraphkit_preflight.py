"""Optional RFC 0243 comparison. Supply both SpecGraphKit executables explicitly."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from specgraphkit_selection import (
    ROOT,
    A,
    B,
    C,
    compare,
    export,
    graph_digest,
    proposal,
    query,
    queue_bytes,
    refactor,
    write_nodes,
    write_queues,
)


@pytest.mark.parametrize(
    "rows,work,exit_code",
    [
        ([{"id": A, "gate_state": "review_pending"}, {"id": B, "depends_on": [C]}], [], 0),
        ([{"id": A, "gate_state": "review_pending"}], [], 0),
        ([{"id": A}], [], 0),
        ([{"id": A}, {"id": B}], [refactor("repair")], 0),
        ([{"id": A}, {"id": B, "depends_on": [B]}], [refactor("repair")], 1),
    ],
)
def test_supervisor_preview_routing(tmp_path, rows, work, exit_code):
    write_nodes(tmp_path, rows)
    write_queues(tmp_path, work, [])
    before = graph_digest(tmp_path), queue_bytes(tmp_path)
    binary = Path(os.environ["SPECGRAPH_KIT_PREFLIGHT"]).resolve()
    pin = hashlib.sha256(binary.read_bytes()).hexdigest()

    def call(*flags):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "tools/supervisor.py"),
                "--dry-run",
                *flags,
            ],
            cwd=tmp_path,
            capture_output=True,
            timeout=30,
            check=False,
        )
        assert result.returncode == exit_code, (result.stdout, result.stderr)
        return result.stdout, result.stderr

    default = json.loads(call("--selection-preview")[0])
    options = [
        "--preview-binary",
        str(binary),
        "--preview-sha256",
        pin,
        "--preview-state",
        default["state_sha256"],
    ]
    swift = json.loads(call("--selection-preview", "--preview-engine", "swift", *options)[0])
    assert swift == {**default, "engine": "swift", "binary_sha256": pin}
    assert swift["observation"] == json.loads(preflight(export(tmp_path).stdout).stdout)
    legacy = call()
    assert call("--selection-engine", "swift", *options) == legacy
    assert (
        call("--selection-engine", "python", "--preview-state", default["state_sha256"]) == legacy
    )
    if exit_code:
        assert b"Dependency cycles detected" in legacy[1] and not legacy[0]
    elif swift["observation"]["selected_id"]:
        assert b"Would execute prompt for:" in legacy[0]
    else:
        assert b"Would execute prompt for:" not in legacy[0]
    assert before == (graph_digest(tmp_path), queue_bytes(tmp_path))


def preflight(snapshot: bytes, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [os.environ["SPECGRAPH_KIT_PREFLIGHT"], *args],
        input=snapshot,
        capture_output=True,
        check=False,
        timeout=30,
    )


def compare_readers(snapshot):
    inspected = query(snapshot)
    checked = preflight(snapshot)
    assert inspected.returncode == checked.returncode == 0
    assert json.loads(inspected.stdout) == json.loads(checked.stdout)
    return checked


def test_preflight_checkout(supervisor_module, monkeypatch):
    compare(ROOT, supervisor_module, monkeypatch, reader=compare_readers)


@pytest.mark.parametrize(
    "rows,refactors,proposals,winner",
    [
        ([{"id": A, "depends_on": [B]}], [], [], None),
        ([{"id": "é", "status": "specified", "depends_on": ["e\u0301"]}], [], [], None),
        ([{"id": "é", "status": "reviewed"}], [refactor("repair", "e\u0301")], [], None),
        ([{"id": "é"}], [refactor("repair", "é")], [proposal("e\u0301")], "é"),
        (
            [{"id": "é", "status": "linked", "last_outcome": "retry"}],
            [],
            [proposal("e\u0301", "techspec_handoff_candidate")],
            "é",
        ),
        ([{"id": A, "depends_on": ["é", "e\u0301"], "inputs": ["é", "e\u0301"]}], [], [], None),
        ([{"id": A, "gate_state": "review_pending"}], [], [], None),
        ([{"id": A}, {"id": B}], [refactor("repair")], [], B),
        ([{"id": A}, {"id": B}], [refactor("repair")], [proposal()], A),
        ([{"id": A}, {"id": B}], [refactor("repair", status="applied")], [], A),
        (
            [
                {"id": A, "depends_on": [B, C]},
                {"id": B, "depends_on": ["shared"]},
                {"id": C, "depends_on": ["shared"]},
                {"id": "shared"},
            ],
            [],
            [],
            "shared",
        ),
    ],
)
def test_preflight_acyclic(
    rows, refactors, proposals, winner, tmp_path, supervisor_module, monkeypatch
):
    write_nodes(tmp_path, rows)
    write_queues(tmp_path, refactors, proposals)
    report = compare(tmp_path, supervisor_module, monkeypatch, reader=compare_readers)
    assert report["selected_id"] == winner


@pytest.mark.parametrize(
    "edges,cycles",
    [
        ({A: [A]}, [[A, A]]),
        ({A: [B], B: [A]}, [[A, B, A]]),
        ({A: [], B: [C], C: [B]}, [[B, C, B]]),
        ({A: [C, B], B: [A], C: [A, C]}, [[A, C, A], [C, C], [A, B, A]]),
    ],
)
def test_refuse_before_selection(edges, cycles, tmp_path, supervisor_module, monkeypatch, capsys):
    write_nodes(tmp_path, [{"id": key, "depends_on": deps} for key, deps in edges.items()])
    if len(edges) > 1:
        write_queues(tmp_path, [refactor("urgent", A)], [])
    before = graph_digest(tmp_path), queue_bytes(tmp_path)
    monkeypatch.setattr(supervisor_module, "SPECS_DIR", tmp_path / "specs/nodes")
    monkeypatch.setattr(supervisor_module, "RUNS_DIR", tmp_path / "runs")
    assert supervisor_module.main(dry_run=True) == 1
    captured = capsys.readouterr()
    assert "Selected spec node:" not in captured.out
    assert captured.err.splitlines() == [
        "Dependency cycles detected:",
        *("  " + " -> ".join(path) for path in cycles),
    ]

    facts = export(tmp_path)
    assert facts.returncode == 0, facts.stderr
    inspected = query(facts.stdout)
    assert inspected.returncode == 0
    if len(edges) > 1:
        assert json.loads(inspected.stdout)["selected_work_item_id"] == "urgent"
    checked = preflight(facts.stdout)
    assert checked.returncode == 1
    assert json.loads(checked.stdout) == {"error": "dependency_cycle", "cycles": cycles}
    assert (graph_digest(tmp_path), queue_bytes(tmp_path)) == before


def test_incomplete_comparison_has_no_candidate(tmp_path):
    write_nodes(tmp_path, [{"id": A}])
    write_queues(tmp_path, [refactor("task", A)], [])
    facts = export(tmp_path)
    assert facts.returncode == 0
    invalid = json.loads(facts.stdout)
    del invalid["queue_policy"]
    for result in (
        preflight(facts.stdout[: len(facts.stdout) // 2]),
        preflight(json.dumps(invalid).encode()),
        preflight(facts.stdout, "--dry-run"),
    ):
        assert result.returncode == 2
        assert set(json.loads(result.stdout)) == {"error"}
    (tmp_path / "runs/refactor_queue.json").write_text("[", encoding="utf-8")
    failed = export(tmp_path)
    assert failed.returncode == 2 and not failed.stdout
    assert preflight(failed.stdout).returncode == 2
