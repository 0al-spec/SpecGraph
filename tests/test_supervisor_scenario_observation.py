"""Read-only Supervisor coverage diagnostics for an explicitly selected call."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

SUPERVISOR = Path(__file__).resolve().parents[1] / "tools/supervisor.py"
OBSERVE = ["--target-spec", "source", "--observe-graph-health"]
CONSUMER = {"actor": "consumer", "call_site": "consumer.update", "effect": "global_write"}
ADAPTER = {"actor": "adapter", "call_site": "adapter.callback", "effect": "hidden_write"}


def write(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def workspace(supervisor_module, tmp_path, monkeypatch):
    nodes = tmp_path / "specs/nodes"
    nodes.mkdir(parents=True)
    node = nodes / "source.yaml"
    node.write_text(
        """id: source
title: Route
kind: spec
specification:
  bdd_scenarios:
  - id: direct
    steps: [Given a reader, When the consumer writes directly, Then the write is visible]
  - id: hidden
    steps: [Given a reader, When the adapter writes elsewhere, Then the write is hidden]
"""
    )
    monkeypatch.setattr(supervisor_module, "ROOT", tmp_path)
    monkeypatch.setattr(supervisor_module, "SPECS_DIR", nodes)
    monkeypatch.setattr(supervisor_module, "RUNS_DIR", tmp_path / "runs")
    obligation = {
        "schema_version": 1,
        "spec_id": "source",
        "node_sha256": hashlib.sha256(node.read_bytes()).hexdigest(),
        "scenario_id": "direct",
        "step_index": 1,
        **CONSUMER,
    }
    report = {
        "schema_version": 1,
        "obligation_sha256": write(tmp_path / "expected.json", obligation),
        "operation_id": "operation-a",
        **CONSUMER,
        "source": "caller-probe",
        "witness": {"operation_id": "operation-a", "effect": "global_write", "source": "store"},
    }
    return obligation, report


def inspect_step(sg, capsys, report=None, *, output_mode="summary"):
    path = sg.ROOT / "report.json"
    if report is not None:
        write(path, report)
    before = {p: p.read_bytes() for p in sg.ROOT.rglob("*") if p.is_file()}
    assert (
        sg.main(
            observe_graph_health_mode=True,
            target_spec="source",
            scenario_inputs=(sg.ROOT / "expected.json", path if report is not None else None),
            output_mode=output_mode,
        )
        == 0
    )
    captured = capsys.readouterr()
    assert not captured.err
    assert before == {p: p.read_bytes() for p in sg.ROOT.rglob("*") if p.is_file()}
    assert not sg.RUNS_DIR.exists()
    payload = json.loads(captured.out[captured.out.index("{") :])
    result = payload.pop("scenario_observation")
    assert result["trust"] == "provider_reported"
    assert result["admission"] == "not_evaluated"
    return payload, result


@pytest.mark.parametrize("mode", ["summary", "full"])
def test_callback_only_write_leaves_review_gap(workspace, supervisor_module, capsys, mode):
    sg = supervisor_module
    _, report = workspace
    # Final counts may agree even though the adapter performed the write.
    report.update(actor="adapter", call_site="adapter.callback")
    structural, result = inspect_step(sg, capsys, report, output_mode=mode)
    assert result["state"] == "review_gap"
    assert result["findings"] == ["actor_mismatch"]
    assert sg.main(observe_graph_health_mode=True, target_spec="source", output_mode=mode) == 0
    out = capsys.readouterr().out
    assert json.loads(out[out.index("{") :]) == structural


def test_direct_call_with_separate_witness(workspace, supervisor_module, capsys):
    _, report = workspace
    _, result = inspect_step(supervisor_module, capsys, report)
    assert result["state"] == "reported_match"
    assert result["findings"] == []
    assert result["obligation_sha256"] == report["obligation_sha256"]


def test_hidden_adapter_has_a_separate_binding(workspace, supervisor_module, capsys):
    sg = supervisor_module
    obligation, report = workspace
    obligation.update(scenario_id="hidden", **ADAPTER)
    pin = write(sg.ROOT / "expected.json", obligation)
    assert inspect_step(sg, capsys, report)[1]["findings"] == ["obligation_mismatch"]
    report.update(obligation_sha256=pin, **ADAPTER)
    report["witness"]["effect"] = ADAPTER["effect"]
    assert inspect_step(sg, capsys, report)[1]["state"] == "reported_match"


@pytest.mark.parametrize(
    ("field", "value", "finding"),
    [
        ("call_site", "adapter.callback", "call_site_mismatch"),
        ("effect", "other", "effect_mismatch"),
        ("witness.operation_id", "operation-b", "witness_operation_mismatch"),
        ("witness.effect", "other", "witness_effect_mismatch"),
        ("witness.source", "caller-probe", "witness_source_reused"),
        ("actor", "", "invalid_observation"),
        ("call_site", None, "invalid_observation"),
        ("schema_version", True, "invalid_observation"),
        ("witness", None, "invalid_observation"),
        ("admission", "passed", "invalid_observation"),
    ],
)
def test_conflicting_observation(workspace, supervisor_module, capsys, field, value, finding):
    _, report = workspace
    target = report["witness"] if "." in field else report
    target[field.split(".")[-1]] = value
    _, result = inspect_step(supervisor_module, capsys, report)
    assert result["state"] == "review_gap"
    assert result["findings"] == [finding]


def test_incomplete_observation(workspace, supervisor_module, capsys):
    _, report = workspace
    del report["actor"], report["call_site"]
    assert inspect_step(supervisor_module, capsys, report)[1]["state"] == "review_gap"
    assert inspect_step(supervisor_module, capsys)[1]["findings"] == ["missing_observation"]


@pytest.mark.parametrize(
    ("change", "finding"),
    [
        ({"spec_id": "other"}, "spec_mismatch"),
        ({"node_sha256": "0" * 64}, "stale_node"),
        ({"scenario_id": "other"}, "unmatched_step"),
        ({"step_index": 3}, "unmatched_step"),
    ],
)
def test_obligation_binding(workspace, supervisor_module, capsys, change, finding):
    obligation, report = workspace
    obligation.update(change)
    report["obligation_sha256"] = write(supervisor_module.ROOT / "expected.json", obligation)
    assert inspect_step(supervisor_module, capsys, report)[1]["findings"] == [finding]


def invoke(root, *args):
    return subprocess.run(
        [sys.executable, "-B", str(SUPERVISOR), *args],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


def test_cli_declared_gap_and_bad_inputs(workspace, tmp_path):
    flags = ["--scenario-obligation", "expected.json"]
    for options in (
        flags,
        [*OBSERVE, "--scenario-observation", "report.json"],
        [*OBSERVE, *flags, "--loop"],
    ):
        assert invoke(tmp_path, *options).returncode == 2
    observe = [*OBSERVE, *flags, "--scenario-observation", "report.json"]
    (tmp_path / "report.json").write_text("{")
    run = invoke(tmp_path, *observe)
    assert run.returncode == 0
    assert "invalid_observation" in run.stdout
    (tmp_path / "expected.json").write_text('{"step_index": 0, "step_index": 1}')
    run = invoke(tmp_path, *observe)
    assert run.returncode == 1
    assert not run.stdout
    assert not (tmp_path / "runs").exists()


def test_duplicate_scenario_cannot_bind(workspace, supervisor_module, capsys):
    obligation, report = workspace
    node = supervisor_module.SPECS_DIR / "source.yaml"
    node.write_text(node.read_text().replace("id: hidden", "id: direct"))
    obligation["node_sha256"] = hashlib.sha256(node.read_bytes()).hexdigest()
    report["obligation_sha256"] = write(supervisor_module.ROOT / "expected.json", obligation)
    assert inspect_step(supervisor_module, capsys, report)[1]["findings"] == ["invalid_scenarios"]


def test_observation_pins_exact_declaration_bytes(workspace, supervisor_module, capsys):
    sg = supervisor_module
    obligation, report = workspace
    (sg.ROOT / "expected.json").write_text(json.dumps(obligation) + "\n")
    assert inspect_step(sg, capsys, report)[1]["findings"] == ["obligation_mismatch"]
    report["obligation_sha256"] = write(sg.ROOT / "expected.json", obligation)
    node = sg.SPECS_DIR / "source.yaml"
    node.write_text(node.read_text() + "\n")
    assert inspect_step(sg, capsys, report)[1]["findings"] == ["stale_node"]
