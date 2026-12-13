"""Keep standalone dispatch errors local to each command and in their original order."""

import pytest


@pytest.mark.parametrize(
    "command",
    [
        "build_implementation_delta_snapshot",
        "build_supervisor_evidence_packet",
        "build_spec_activity_feed",
    ],
)
def test_standalone_rejects_each_operational_option(
    supervisor_module, tmp_path, monkeypatch, capsys, command
):
    sg = supervisor_module
    monkeypatch.setattr(sg, "ROOT", tmp_path)
    monkeypatch.setattr(sg, "RUNS_DIR", tmp_path / "runs")
    node = sg.SpecNode(path=tmp_path / "example.yaml", data={"id": "SG-SPEC-0001", "kind": "spec"})
    monkeypatch.setattr(sg, "load_specs", lambda: [node])

    def forbidden(*args, **kwargs):
        pytest.fail("standalone command ran despite incompatible options")

    monkeypatch.setattr(sg, command, forbidden)
    flags = {
        "dry_run": True,
        "auto_approve": True,
        "loop": True,
        "resolve_gate": node.id,
        "decision": "approve",
        "note": "check",
        "target_spec": node.id,
        "split_proposal": True,
        "apply_split_proposal": True,
        "operator_note": "check",
        "mutation_budget": ("title",),
        "run_authority": ("materialize_one_child",),
        "execution_profile": "standard",
        "child_model": "model",
        "child_timeout_seconds": 31,
        "verbose": True,
        "list_stale_runtime": True,
        "clean_stale_runtime": True,
        "observe_graph_health_mode": True,
        "operator_request_packet_path": "request.json",
    }
    request: dict[str, object] = {f"{command}_mode": True}
    if command == "build_supervisor_evidence_packet":
        request["supervisor_run_path"] = "runs/example.json"
    expected = f"--{command.replace('_', '-')} must be used as a standalone command\n"
    for key, value in flags.items():
        assert sg.main(**request, **{key: value}) == 1, key
        captured = capsys.readouterr()
        assert captured.out == "", key
        assert captured.err == expected, key


def test_missing_evidence_run_path_precedes_conflicting_option(supervisor_module, capsys):
    assert supervisor_module.main(build_supervisor_evidence_packet_mode=True, verbose=True) == 1
    assert capsys.readouterr().err == (
        "--build-supervisor-evidence-packet requires --supervisor-run-path\n"
    )
