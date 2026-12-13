"""Public main() contract for ordinary and explicitly targeted Supervisor passes."""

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


@pytest.mark.parametrize(
    ("dry_run", "options"),
    [
        (True, {}),
        (False, {}),
        (True, {"split_proposal": True}),
        (False, {"split_proposal": True}),
        (False, {"apply_split_proposal": True}),
    ],
)
def test_target_denial_stops_before_any_operation(
    supervisor, monkeypatch, capsys, dry_run, options
):
    sg = supervisor
    checked = []

    def deny(node):
        checked.append(node.id)
        return {"authorized": False, "reason": "test denial"}

    monkeypatch.setattr(sg, "project_workspace_target_authorization_for_node", deny)
    for name in (
        "pick_next_work_item",
        "child_materialization_preflight_errors",
        "validate_split_refactor_target",
        "build_prompt",
        "_apply_split_proposal",
        "_process_split_refactor_proposal",
        "_process_one_spec_with_recoverable_retry",
    ):
        monkeypatch.setattr(sg, name, forbidden)

    assert sg.main(target_spec=" SG-SPEC-0002 ", dry_run=dry_run, **options) == 1
    assert checked == ["SG-SPEC-0002"]
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == (
        'target blocked by project governance: {"authorized": false, "reason": "test denial"}\n'
    )


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("failure", ["errors", "allocation", "unexpected"])
def test_target_preflight_precedes_render_and_retry(
    supervisor, monkeypatch, capsys, dry_run, failure
):
    sg = supervisor
    events = []

    def authorize(node):
        events.append("authorize")
        return {"authorized": True}

    def preflight(*, node, specs, operator_target, operator_note, run_authority):
        events.append("preflight")
        assert node is specs[1] and operator_target
        assert operator_note == "Уточнить" and run_authority == ("materialize_one_child",)
        if failure == "unexpected":
            raise RuntimeError("unexpected failure")
        if failure == "allocation":
            raise RuntimeError("Malformed spec-id policy: test")
        return ["first error", "second error"]

    monkeypatch.setattr(sg, "project_workspace_target_authorization_for_node", authorize)
    monkeypatch.setattr(sg, "child_materialization_preflight_errors", preflight)
    monkeypatch.setattr(sg, "build_prompt", forbidden)
    monkeypatch.setattr(sg, "_process_one_spec_with_recoverable_retry", forbidden)
    request = dict(
        dry_run=dry_run,
        target_spec="SG-SPEC-0002",
        operator_note="Уточнить",
        run_authority=("materialize_one_child",),
    )
    if failure == "unexpected":
        with pytest.raises(RuntimeError, match="unexpected failure"):
            sg.main(**request)
    else:
        assert sg.main(**request) == 1
    assert events == ["authorize", "preflight"]
    output = capsys.readouterr()
    assert output.out == "Selected spec node: SG-SPEC-0002 — Узел 2\n"
    assert (
        output.err
        == {
            "errors": "first error\nsecond error\n",
            "allocation": "Malformed spec-id policy: test\n",
            "unexpected": "",
        }[failure]
    )


@pytest.mark.parametrize("result", [7, (7, "failed", "failed", "none")])
def test_target_forwards_steering_and_returns_retry_exit_code(supervisor, monkeypatch, result):
    sg = supervisor
    calls = []
    overlay = {"prompt_text": "extra"}
    monkeypatch.setattr(sg, "resolve_supervisor_prompt_overlay", lambda **kwargs: overlay)
    monkeypatch.setattr(sg, "pick_next_work_item", forbidden)
    monkeypatch.setattr(sg, "build_prompt", forbidden)

    def retry(options):
        calls.append(options)
        return result

    monkeypatch.setattr(sg, "_process_one_spec_with_recoverable_retry", retry)
    assert (
        sg.main(
            target_spec="SG-SPEC-0002",
            executor=forbidden,
            auto_approve=True,
            operator_note="Уточнить",
            mutation_budget=("title",),
            run_authority=("materialize_one_child",),
            execution_profile="standard",
            child_model="model",
            child_timeout_seconds=47,
            verbose=True,
        )
        == 7
    )
    (options,) = calls
    assert options["node"] is options["specs"][1]
    assert options["operator_target"] and options["auto_approve"]
    assert options["operator_note"] == "Уточнить"
    assert options["mutation_budget"] == ("title",)
    assert options["run_authority"] == ("materialize_one_child",)
    assert options["executor"] is forbidden and options["execution_profile"] == "standard"
    assert options["child_timeout_seconds"] == 47 and options["child_model"] == "model"
    assert options["supervisor_prompt_overlay"] is overlay and options["verbose"]
    assert options["operator_request_context"] is None


@pytest.mark.parametrize("split", [False, True])
def test_target_preview_scopes_materialization_authority_to_refinement(
    supervisor, monkeypatch, capsys, split
):
    sg = supervisor
    path = sg.SPECS_DIR / "SG-SPEC-0002.yaml"
    spec = json.loads(path.read_text(encoding="utf-8"))
    spec["acceptance"] = [f"criterion-{i}" for i in range(7)]
    path.write_text(json.dumps(spec), encoding="utf-8")
    authority = (sg.RUN_AUTHORITY_MATERIALIZE_ONE_CHILD,)

    def render(node, item=None, **kwargs):
        assert (item is not None) == split
        assert kwargs.get("run_authority", ()) == (() if split else authority)
        return "Prompt body"

    monkeypatch.setattr(sg, "build_prompt", render)
    assert (
        sg.main(target_spec=spec["id"], split_proposal=split, dry_run=True, run_authority=authority)
        == 0
    )
    lines = capsys.readouterr().out.splitlines()
    context = json.loads(lines[5].removeprefix("Selection context: "))
    assert context["run_authority"] == list(authority)
    expected = (
        sg.DEFAULT_EXECUTION_PROFILE_NAME if split else sg.AUTO_CHILD_MATERIALIZATION_PROFILE_NAME
    )
    assert context["execution_profile"] == expected
