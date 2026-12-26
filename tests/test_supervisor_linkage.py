"""SG-SPEC-0014: dependencies block work, while refines establishes ancestry."""

from __future__ import annotations

import json
from pathlib import Path

import pytest


def write_spec(root: Path, spec_id: str, **fields: object) -> None:
    path = root / "specs" / "nodes" / f"{spec_id}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "id": spec_id,
        "kind": "spec",
        "status": "specified",
        "depends_on": [],
        "acceptance": ["Resolve the declared route dependencies"],
        "acceptance_evidence": ["The route dependencies are resolved in the graph."],
        "outputs": [f"specs/nodes/{spec_id}.yaml"],
        **fields,
    }
    path.write_text(json.dumps(data), encoding="utf-8")


def graph(sg, root: Path):
    return sg.index_specs(sg.load_specs_from_dir(root / "specs" / "nodes"))


def reconcile(sg, root: Path, source: str, **options):
    return sg.reconcile_graph(
        source_node=graph(sg, root)[source],
        worktree_path=root,
        changed_files=[f"specs/nodes/{source}.yaml"],
        **options,
    )


@pytest.mark.parametrize("parents", [[], ["M1-parent"]])
def test_cross_branch_dependency_is_not_a_child(supervisor_module, tmp_path, parents):
    sg = supervisor_module
    write_spec(tmp_path, "M1-parent")
    write_spec(tmp_path, "M1", refines=parents)
    write_spec(tmp_path, "M2", depends_on=["M1"], specification={"example": {"child_spec": "M1"}})
    nodes = graph(sg, tmp_path)
    assert (
        sg.validate_linkage_semantics(
            source_node=nodes["M2"], reconciled_node=nodes["M2"], index=nodes
        )
        == []
    )
    assert sg.refining_child_specs(nodes["M2"], list(nodes.values())) == []


def test_reconcile_preserves_dependency_readiness_and_ancestry(supervisor_module, tmp_path):
    sg = supervisor_module
    write_spec(tmp_path, "0024")
    write_spec(tmp_path, "0025", refines=["0024"], status="outlined")
    write_spec(tmp_path, "0026", depends_on=["0025"], refines=["0027"])
    write_spec(tmp_path, "0027")
    result, errors = reconcile(sg, tmp_path, "0026")
    assert errors == []
    assert result["semantic_dependencies_resolved"] is True
    assert result["work_dependencies_ready"] is False
    assert result["cycles"] == []
    nodes = graph(sg, tmp_path)
    assert nodes["0025"].data["refines"] == ["0024"]
    assert nodes["0026"].data["depends_on"] == ["0025"]


def test_runtime_preserves_separate_review_gate(supervisor_module, tmp_path):
    sg = supervisor_module
    write_spec(tmp_path, "A", depends_on=["B"], gate_state="review_pending")
    write_spec(tmp_path, "B", status="reviewed")
    nodes = graph(sg, tmp_path)
    summary, errors = reconcile(sg, tmp_path, "A")
    assert not errors and summary["work_dependencies_ready"]
    assert sg.is_gate_blocking(nodes["A"])
    assert sg.selection_mode_for_node(nodes["A"], list(nodes.values())) != "ancestor_reconcile"


def test_linkage_rejects_missing_dependency(supervisor_module, tmp_path):
    write_spec(tmp_path, "A", depends_on=["B"])
    result, errors = reconcile(supervisor_module, tmp_path, "A")
    assert not result["semantic_dependencies_resolved"]
    assert errors == ["Cannot advance to linked: missing declared dependency nodes B"]


@pytest.mark.parametrize("kind", ["requirement", "code_surface"])
def test_linkage_accepts_ordinary_dependency_kinds(supervisor_module, tmp_path, kind):
    write_spec(tmp_path, "A", depends_on=["B"])
    write_spec(tmp_path, "B", kind=kind)
    result, errors = reconcile(supervisor_module, tmp_path, "A")
    assert not errors and result["semantic_dependencies_resolved"]
    assert not result["work_dependencies_ready"]


@pytest.mark.parametrize("kind", ["requirement", "code_surface"])
def test_linkage_rejects_non_spec_child(supervisor_module, tmp_path, kind):
    write_spec(tmp_path, "A", depends_on=["B"])
    write_spec(tmp_path, "B", kind=kind, refines=["A"])
    _, errors = reconcile(supervisor_module, tmp_path, "A")
    assert any("declared child B must be a spec" in error for error in errors)


@pytest.mark.parametrize("kind", ["intent", "unknown", None])
def test_linkage_rejects_invalid_dependency_kind(supervisor_module, tmp_path, kind):
    write_spec(tmp_path, "A", depends_on=["B"])
    write_spec(tmp_path, "B", kind=kind)
    _, errors = reconcile(supervisor_module, tmp_path, "A")
    assert any("invalid depends_on target kind for B" in error for error in errors)


def test_reconcile_rejects_dependency_cycle(supervisor_module, tmp_path):
    write_spec(tmp_path, "A", depends_on=["B"])
    write_spec(tmp_path, "B", depends_on=["A"])
    result, errors = reconcile(supervisor_module, tmp_path, "A")
    assert result["cycles"] == [["A", "B", "A"]]
    assert any("Dependency cycle detected" in error for error in errors)


@pytest.mark.parametrize("claim", ["governance", "materialization"])
def test_explicit_child_claim_requires_refines(supervisor_module, tmp_path, claim):
    options = {}
    specification = {}
    if claim == "governance":
        specification["child_governance_map"] = [{"child_spec": "B"}]
    else:
        options["materialized_child_id"] = "B"
    write_spec(tmp_path, "A", depends_on=["B"], specification=specification)
    write_spec(tmp_path, "B", refines=["C"])
    write_spec(tmp_path, "C")
    _, errors = reconcile(supervisor_module, tmp_path, "A", **options)
    assert any("declared child B must connect to A through refines" in error for error in errors)
    # SG-SPEC-0016 permits an intermediate spec in an explicit refinement chain.
    write_spec(tmp_path, "C", refines=["A"])
    assert reconcile(supervisor_module, tmp_path, "A", **options)[1] == []


@pytest.mark.parametrize("parent", ["A", "C"])
def test_reconcile_rejects_detached_refinement(supervisor_module, tmp_path, parent):
    sg = supervisor_module
    write_spec(tmp_path, "A", depends_on=["B"])
    write_spec(tmp_path, "C", refines=["A"])
    write_spec(tmp_path, "B", refines=[parent])
    before = graph(sg, tmp_path)
    write_spec(tmp_path, "B", refines=[])
    _, errors = sg.reconcile_graph(
        source_node=before["A"],
        source_specs=list(before.values()),
        worktree_path=tmp_path,
        changed_files=["specs/nodes/B.yaml"],
    )
    assert any("declared child B must connect to A through refines" in error for error in errors)
