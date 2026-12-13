"""Public main() contract around the untargeted single-pass selection seam."""

from __future__ import annotations

import json

import pytest


@pytest.fixture
def supervisor(supervisor_module, tmp_path, monkeypatch):
    sg = supervisor_module
    specs = tmp_path / "specs" / "nodes"
    specs.mkdir(parents=True)
    monkeypatch.setattr(sg, "ROOT", tmp_path)
    monkeypatch.setattr(sg, "SPECS_DIR", specs)
    monkeypatch.setattr(sg, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(sg, "WORKTREES_DIR", tmp_path / ".worktrees")
    for number in (1, 2):
        key = f"SG-SPEC-{number:04d}"
        (specs / f"{key}.yaml").write_text(
            json.dumps(
                {"id": key, "kind": "spec", "title": f"Узел {number}", "status": "outlined"}
            ),
            encoding="utf-8",
        )
    monkeypatch.setattr(sg, "_process_one_spec", forbidden)
    return sg


def forbidden(*args, **kwargs):
    pytest.fail("unexpected selection, rendering or execution")


def test_dry_run_uses_only_the_checked_choice_and_preserves_queue_context(
    supervisor, monkeypatch, capsys
):
    sg = supervisor
    selection = []
    item = {
        "id": "repair",
        "spec_id": "SG-SPEC-0002",
        "work_item_type": "graph_refactor",
        "signal": "missing_dependency_target",
        "recommended_action": "Правка",
        "source_run_id": "run-1",
        "internal": "omit",
    }
    overlay = {"prompt_text": "extra"}
    monkeypatch.setattr(sg, "pick_next_work_item", forbidden)
    monkeypatch.setattr(sg, "resolve_supervisor_prompt_overlay", lambda **kwargs: overlay)

    def select(nodes):
        selection.append(nodes[1])
        return nodes[1], item

    def render(node, work, *, supervisor_prompt_overlay):
        assert selection == [node] and item is work and supervisor_prompt_overlay is overlay
        return "Prompt body"

    monkeypatch.setattr(sg, "build_prompt", render)
    assert sg.main(dry_run=True, dry_run_selector=select, execution_profile="standard") == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "Selected spec node: SG-SPEC-0002 — Узел 2"
    assert lines[3] == "Would execute prompt for: SG-SPEC-0002"
    context = json.loads(lines[5].removeprefix("Selection context: "))
    assert context["selection_mode"] == "graph_refactor"
    assert context["execution_profile"] == "standard"
    assert context["refactor_work_item"] == {
        k: item[k]
        for k in ("id", "work_item_type", "signal", "recommended_action", "source_run_id")
    }
    assert lines[-1] == "Prompt body"


@pytest.mark.parametrize(
    ("requested", "mode"),
    [("targeted_refine", "explicit_target_refine"), ("split_proposal", "split_refactor_proposal")],
)
def test_operator_preview_preserves_request_fields_without_syncing_intent(
    supervisor, monkeypatch, capsys, requested, mode
):
    sg = supervisor
    path = sg.SPECS_DIR / "SG-SPEC-0001.yaml"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["acceptance"] = [f"criterion-{i}" for i in range(7)]
    path.write_text(json.dumps(data), encoding="utf-8")
    packet = sg.ROOT / "request.json"
    packet.write_text(
        json.dumps(
            {
                "artifact_kind": sg.OPERATOR_REQUEST_PACKET_ARTIFACT_KIND,
                "schema_version": sg.OPERATOR_REQUEST_PACKET_SCHEMA_VERSION,
                "user_intent": {"source_kind": "chat_instruction", "source_summary": "Preview."},
                "operator_request": {
                    "target_spec_id": "SG-SPEC-0001",
                    "run_mode": requested,
                    "operator_note": "  Проверить  ",
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(sg, "pick_next_work_item", forbidden)
    monkeypatch.setattr(sg, "sync_intent_layer_from_operator_request", forbidden)
    monkeypatch.setattr(sg, "build_prompt", lambda *args, **kw: kw["operator_note"].strip())
    assert sg.main(operator_request_packet_path=str(packet), dry_run=True) == 0
    lines = capsys.readouterr().out.splitlines()
    context = json.loads(lines[5].removeprefix("Selection context: "))
    assert context["selection_mode"] == mode
    assert context["operator_note"] == lines[-1] == "Проверить"
    assert context["user_intent_handle"] == context["operator_request_handle"] == ""
    assert "operator_request_packet" not in context


def test_linked_preview_explains_why_the_node_can_continue(supervisor, monkeypatch, capsys):
    sg = supervisor
    for path in sg.SPECS_DIR.glob("*.yaml"):
        spec = json.loads(path.read_text(encoding="utf-8"))
        spec.update(status="linked", maturity=0.5)
        if spec["id"] == "SG-SPEC-0001":
            spec["depends_on"] = ["SG-SPEC-0002"]
        path.write_text(json.dumps(spec), encoding="utf-8")
    monkeypatch.setattr(sg, "build_prompt", lambda *a, **kw: "Prompt body")

    assert sg.main(dry_run=True) == 0
    lines = capsys.readouterr().out.splitlines()
    context = json.loads(lines[5].removeprefix("Selection context: "))
    assert context["selection_mode"] == "linked_continuation"
    assert context["status_filter"] == ["linked", "outlined", "specified"]
    assert context["continuation_reasons"] == [
        "latent_graph_improvement_candidate",
        "weak_structural_linkage_candidate",
    ]


def test_no_selection_prints_pending_actions_without_rendering(supervisor, monkeypatch, capsys):
    sg = supervisor
    monkeypatch.setattr(sg, "build_prompt", forbidden)
    monkeypatch.setattr(sg, "infer_ordinary_execution_profile_name", forbidden)
    monkeypatch.setattr(sg, "pick_next_work_item", forbidden)
    expected = sg.format_pending_gate_actions(sg.pending_gate_actions(sg.load_specs()))
    assert sg.main(dry_run=True, dry_run_selector=lambda nodes: (None, None)) == 0
    assert capsys.readouterr().out == expected + "\n"


@pytest.mark.parametrize("loop", [False, True])
def test_live_selection_ignores_dry_run_callback_and_keeps_retry_inputs(
    supervisor, monkeypatch, loop
):
    sg = supervisor
    calls = []
    item = {"id": "repair", "work_item_type": "graph_refactor"}
    monkeypatch.setattr(sg, "build_prompt", forbidden)
    monkeypatch.setattr(sg, "pick_next_work_item", lambda nodes: (nodes[0], item))
    overlay = {"prompt_text": "extra"}
    monkeypatch.setattr(sg, "resolve_supervisor_prompt_overlay", lambda **kwargs: overlay)

    def retry(options):
        calls.append(options)
        return 0, "ok", sg.COMPLETION_STATUS_OK, "none"

    monkeypatch.setattr(sg, "_process_one_spec_with_recoverable_retry", retry)
    assert (
        sg.main(
            executor=forbidden,
            dry_run_selector=forbidden,
            auto_approve=True,
            loop=loop,
            max_iterations=1,
            execution_profile="standard",
            child_model="model",
            child_timeout_seconds=61,
            verbose=True,
        )
        == 0
    )
    (options,) = calls
    assert options["node"] is options["specs"][0]
    assert options["refactor_work_item"] is item and options["executor"] is forbidden
    assert options["supervisor_prompt_overlay"] is overlay
    assert options["verbose"] and options["auto_approve"]
    assert options["execution_profile"] == "standard"
    assert options["child_model"] == "model" and options["child_timeout_seconds"] == 61


@pytest.mark.parametrize("stage", ["profile", "prompt"])
def test_allocation_error_retains_output_order(supervisor, monkeypatch, capsys, stage):
    def fail(*args, **kwargs):
        raise RuntimeError("Malformed spec-id policy: test")

    name = "build_prompt" if stage == "prompt" else "infer_ordinary_execution_profile_name"
    monkeypatch.setattr(supervisor, name, fail)
    assert supervisor.main(dry_run=True) == 1
    output = capsys.readouterr()
    assert output.err == "Malformed spec-id policy: test\n"
    assert ("Selection context:" in output.out) == (stage == "prompt")
    assert ("Selected spec node:" in output.out) == (stage == "prompt")
