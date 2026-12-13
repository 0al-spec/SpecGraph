"""Public Supervisor observation contract for a canonical subtree."""

from __future__ import annotations

import json

import pytest


@pytest.fixture
def observation_workspace(supervisor_module, tmp_path, monkeypatch):
    sg = supervisor_module
    nodes = tmp_path / "specs" / "nodes"
    nodes.mkdir(parents=True)
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "latest-summary.md").write_text("existing run\n", encoding="utf-8")
    for attr, path in {
        "ROOT": tmp_path,
        "SPECS_DIR": nodes,
        "RUNS_DIR": runs,
        "WORKTREES_DIR": tmp_path / ".worktrees",
    }.items():
        monkeypatch.setattr(sg, attr, path)
    for number, extras in (
        (1, {"last_outcome": "split_required", "supersedes": ["SG-SPEC-0003"]}),
        (2, {"refines": ["SG-SPEC-0001"]}),
        (3, {"refines": ["SG-SPEC-0001"], "superseded_by": ["SG-SPEC-0001"]}),
        (4, {"kind": "note"}),
    ):
        spec_id = f"SG-SPEC-{number:04d}"
        data = {
            "id": spec_id,
            "title": f"Узел {number}",
            "kind": "spec",
            "status": "linked",
            "maturity": 0.3,
            **extras,
        }
        (nodes / f"{spec_id}.yaml").write_text(json.dumps(data), encoding="utf-8")

    def forbidden(*args, **kwargs):
        pytest.fail("observation reached a mutating operation")

    for name in (
        "create_isolated_worktree",
        "run_codex",
        "_process_one_spec",
        "resolve_gate_decision",
        "_apply_split_proposal",
        "sync_intent_layer_from_operator_request",
    ):
        monkeypatch.setattr(sg, name, forbidden)
    return sg


def snapshot(root):
    return {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}


@pytest.mark.parametrize("output_mode", ["summary", "full"])
def test_observation_preserves_workspace_and_identifies_historical_children(
    observation_workspace, capsys, output_mode
):
    sg = observation_workspace
    before = snapshot(sg.ROOT)
    assert (
        sg.main(
            observe_graph_health_mode=True, target_spec=" SG-SPEC-0001 ", output_mode=output_mode
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[:6] == [
        "Selected spec node: SG-SPEC-0001 — Узел 1",
        "",
        "=== graph-health observation mode ===",
        "Diagnostic outcome basis: split_required",
        "Subtree nodes: SG-SPEC-0001, SG-SPEC-0002",
        "Historical descendants excluded: SG-SPEC-0003",
    ]
    assert "graph_health" in json.loads("\n".join(lines[6:]))
    assert snapshot(sg.ROOT) == before
    assert not sg.WORKTREES_DIR.exists()


@pytest.mark.parametrize(
    ("options", "diagnostic"),
    [
        ({"loop": True}, "--observe-graph-health requires --target-spec"),
        (
            {"target_spec": "SG-SPEC-9999", "dry_run": True},
            "--observe-graph-health must be used only with --target-spec",
        ),
        ({"target_spec": "SG-SPEC-9999"}, "Spec not found: SG-SPEC-9999"),
        ({"target_spec": "SG-SPEC-0004"}, "Explicit target is not a spec node: SG-SPEC-0004"),
    ],
)
def test_observation_rejection_order(
    observation_workspace, monkeypatch, capsys, options, diagnostic
):
    def forbidden(*args, **kwargs):
        pytest.fail("invalid observation reached the graph-health report")

    sg = observation_workspace
    monkeypatch.setattr(sg, "inspect_canonical_graph_health", forbidden)
    assert sg.main(observe_graph_health_mode=True, **options) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"{diagnostic}\n"
