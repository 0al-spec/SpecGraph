"""Public loop contract with isolated graph snapshots and no external executor."""

from __future__ import annotations

import pytest


@pytest.fixture
def loop_workspace(supervisor_module, tmp_path, monkeypatch):
    sg = supervisor_module
    monkeypatch.setattr(sg, "ROOT", tmp_path)
    monkeypatch.setattr(sg, "SPECS_DIR", tmp_path / "specs" / "nodes")
    monkeypatch.setattr(sg, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(sg, "WORKTREES_DIR", tmp_path / ".worktrees")

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected selection or execution")

    monkeypatch.setattr(sg, "pick_next_work_item", forbidden)
    monkeypatch.setattr(sg, "_process_one_spec", forbidden)
    return sg


def graph(sg, number, **fields):
    key = f"SG-SPEC-{number:04d}"
    data = dict(id=key, kind="spec", title=f"Узел {number}", status="outlined", maturity=0.2)
    return [sg.SpecNode(path=sg.SPECS_DIR / f"{key}.yaml", data={**data, **fields})]


def test_loop_selects_fresh_nodes_and_counts_completion_status(loop_workspace, monkeypatch, capsys):
    sg = loop_workspace
    gated = graph(sg, 4, gate_state="review_pending", required_human_action="Review this")
    snapshots = iter([graph(sg, 9), graph(sg, 1), graph(sg, 2), graph(sg, 3), gated])
    monkeypatch.setattr(sg, "load_specs", lambda: next(snapshots))
    results = iter(
        [
            (0, "blocked", sg.COMPLETION_STATUS_FAILED, "blocked"),
            (0, "split_required", sg.COMPLETION_STATUS_PROGRESSED, "review_pending"),
            (0, "done", sg.COMPLETION_STATUS_OK, "none"),
        ]
    )
    calls = []

    def execute(options):
        node = options["node"]
        assert node is options["specs"][0]
        assert options["refactor_work_item"] == {"id": node.id}
        calls.append(node.id)
        return next(results)

    def select(specs):
        if specs is gated:
            return None, None
        return specs[0], {"id": specs[0].id}

    monkeypatch.setattr(sg, "pick_next_work_item", select)
    monkeypatch.setattr(sg, "_process_one_spec_with_recoverable_retry", execute)
    assert sg.main(loop=True, auto_approve=True, max_iterations=4) == 0
    assert calls == ["SG-SPEC-0001", "SG-SPEC-0002", "SG-SPEC-0003"]
    output = capsys.readouterr()
    assert output.err == ""
    assert "[1] SG-SPEC-0001 finished with outcome=blocked, gate_state=blocked." in output.out
    assert "[2] SG-SPEC-0002 progressed with outcome=split_required," in output.out
    assert "[3] SG-SPEC-0003 promoted successfully." in output.out
    assert "No more eligible spec gaps. Loop complete." in output.out
    assert "Review this" in output.out
    assert "Safety limit" not in output.out
    assert output.out.endswith("Loop summary: 1 succeeded, 1 progressed, 1 failed\n")


@pytest.mark.parametrize("failure", ["reload", "cycle"])
def test_invalid_next_snapshot_stops_before_selection(loop_workspace, monkeypatch, capsys, failure):
    sg = loop_workspace
    initial = graph(sg, 1)
    fresh = graph(sg, 2)
    cyclic = graph(sg, 3, depends_on=["SG-SPEC-0003"]) + graph(sg, 4, depends_on=["SG-SPEC-0004"])
    snapshots = iter([initial, fresh, cyclic])

    def load():
        specs = next(snapshots)
        if specs is cyclic and failure == "reload":
            raise RuntimeError("reload failed")
        return specs

    def select(specs):
        assert specs is fresh
        return specs[0], None

    monkeypatch.setattr(sg, "load_specs", load)
    monkeypatch.setattr(sg, "pick_next_work_item", select)
    monkeypatch.setattr(
        sg,
        "_process_one_spec_with_recoverable_retry",
        lambda options: (0, "done", sg.COMPLETION_STATUS_OK, "none"),
    )
    assert sg.main(loop=True, auto_approve=True, max_iterations=2) == 1
    output = capsys.readouterr()
    assert "promoted successfully" in output.out
    assert "Loop summary" not in output.out and "Safety limit" not in output.out
    assert output.err == (
        "reload failed\n"
        if failure == "reload"
        else "Dependency cycles detected:\n"
        "  SG-SPEC-0003 -> SG-SPEC-0003\n"
        "  SG-SPEC-0004 -> SG-SPEC-0004\n"
    )


def test_zero_limit_never_selects_or_reloads(loop_workspace, monkeypatch, capsys):
    sg = loop_workspace
    snapshots = iter([graph(sg, 1)])
    monkeypatch.setattr(sg, "load_specs", lambda: next(snapshots))
    assert sg.main(loop=True, auto_approve=True, max_iterations=0) == 0
    assert capsys.readouterr().out == (
        "Starting autonomous loop mode (max_iterations=0)\n"
        "Safety limit reached (0 iterations). Stopping loop.\n"
        "\nLoop summary: 0 succeeded, 0 progressed, 0 failed\n"
    )
