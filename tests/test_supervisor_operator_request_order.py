"""Validation, intent and dispatch order for the public OperatorRequest path."""

import pytest


@pytest.mark.parametrize(
    ("options", "outcome", "expected_events", "error"),
    [
        (
            {"loop": True, "target_spec": "SG-SPEC-0001"},
            1,
            [],
            "cannot be combined with",
        ),
        ({"target_spec": "SG-SPEC-0001"}, 1, [], "sole steering surface"),
        ({}, 1, ["normalize"], "invalid packet"),
        ({"dry_run": True}, 0, ["normalize", "authorize", "preflight", "render"], ""),
        ({}, 0, ["normalize", "sync", "authorize", "preflight", "execute"], ""),
        ({}, 1, ["normalize", "sync", "authorize"], "target blocked by project governance"),
    ],
    ids=["mode-conflict", "steering-conflict", "invalid", "preview", "live", "governance-denied"],
)
def test_packet_validation_and_write_order(
    supervisor_module, tmp_path, monkeypatch, capsys, options, outcome, expected_events, error
):
    sg = supervisor_module
    node = sg.SpecNode(
        path=tmp_path / "source.yaml",
        data={"kind": "spec", "id": "SG-SPEC-0001", "title": "Source", "status": "outlined"},
    )
    packet = tmp_path / "request.json"
    events = []
    monkeypatch.setattr(sg, "ROOT", tmp_path)
    monkeypatch.setattr(sg, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(sg, "load_specs", lambda: [node])

    def normalize(path, *, specs):
        events.append("normalize")
        assert path == packet and specs == [node]
        if error == "invalid packet":
            return None, [error]
        return {
            "operator_request": {
                "target_spec_id": node.id,
                "operator_note": "Validate the target.",
                "run_mode": "targeted_refine",
            }
        }, []

    def sync(context):
        events.append("sync")
        assert context["operator_request"]["target_spec_id"] == node.id
        return {"operator_request_handle": "operator_request::test"}

    def authorize(target):
        events.append("authorize")
        assert target is node
        return {"authorized": error != "target blocked by project governance"}

    def preflight(**kwargs):
        events.append("preflight")
        assert kwargs["node"] is node and kwargs["operator_target"] is True
        return []

    def execute(**kwargs):
        events.append("execute")
        context = kwargs["operator_request_context"]
        assert context["operator_request_handle"] == "operator_request::test"
        assert kwargs["node"] is node
        return 0, "done", "ok", "none"

    def render(*args, **kwargs):
        events.append("render")
        assert args == (node,)
        assert kwargs["operator_note"] == "Validate the target."
        return "Preview"

    monkeypatch.setattr(sg, "normalize_operator_request_packet", normalize)
    monkeypatch.setattr(sg, "sync_intent_layer_from_operator_request", sync)
    monkeypatch.setattr(sg, "project_workspace_target_authorization_for_node", authorize)
    monkeypatch.setattr(sg, "child_materialization_preflight_errors", preflight)
    monkeypatch.setattr(sg, "_process_one_spec", execute)
    monkeypatch.setattr(sg, "build_prompt", render)
    assert sg.main(operator_request_packet_path=str(packet), **options) == outcome
    assert events == expected_events
    stderr = capsys.readouterr().err
    if error:
        assert error in stderr
    else:
        assert stderr == ""
