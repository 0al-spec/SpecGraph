"""Replay the S0 proposal tracking gate with a fixed Python engine."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

SUPERVISOR = Path(__file__).resolve().parents[1] / "tools" / "supervisor.py"


def test_proposal_tracking_gate_replays_workspace_policy(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    node = workspace / "specs/nodes/SG-SPEC-0003.yaml"
    node.parent.mkdir(parents=True)
    node.write_text("id: SG-SPEC-0003\nkind: spec\ntitle: S0 replay\n", encoding="utf-8")
    proposal = workspace / "docs/proposals/0001_replay.md"
    proposal.parent.mkdir(parents=True)
    proposal.write_text("# Replay\n\n## Status\n\nDraft proposal\n", encoding="utf-8")
    tools = workspace / "tools"
    tools.mkdir()
    workspace_supervisor = tools / "supervisor.py"
    workspace_supervisor.write_text("raise SystemExit('workspace engine used')\n", encoding="utf-8")
    runtime_registry = tools / "proposal_runtime_registry.json"
    runtime_registry.write_bytes(b'[{"proposal_id": "0001"}]\n')
    promotion_registry = tools / "proposal_promotion_registry.json"
    promotion_registry.write_bytes(b'[{"proposal_id": "0001"}]\n')
    policy = tools / "proposal_tracking_policy.json"
    promotion_source = "proposal_promotion_registry"
    baseline_statuses = ["document_only_untracked", "missing_tracking"]
    rule = {
        "blocking_statuses": baseline_statuses,
        "required_tracking_sources": [promotion_source],
    }
    original_policy = (json.dumps({"gate_contract": rule}, indent=2) + "\n").encode()
    policy.write_bytes(original_policy)

    # The native launcher lets the same fixture run against a restored S0 installation.
    launcher = os.environ.get("SPECGRAPH_BOOTSTRAP_LAUNCHER")
    command = (
        [str(Path(launcher).resolve()), "--workspace", str(workspace), "supervisor", "--"]
        if launcher
        else [sys.executable, str(SUPERVISOR)]
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)

    input_paths = (
        node,
        proposal,
        workspace_supervisor,
        runtime_registry,
        promotion_registry,
        policy,
    )

    def gate(phase: str, expected_exit: int):
        inputs = {path: path.read_bytes() for path in input_paths}
        result = subprocess.run(
            [*command, "--check-proposal-tracking-gate", "--output-mode", "full"],
            cwd=workspace,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == expected_exit, (result.stdout, result.stderr)
        assert {path: path.read_bytes() for path in inputs} == inputs
        decision = json.loads(result.stdout)
        decision.pop("generated_at")
        assert decision["artifact_kind"] == "proposal_tracking_gate"
        assert decision["ok"] is (expected_exit == 0)
        assert decision["status"] == ("passed" if expected_exit == 0 else "failed")
        assert decision["required_tracking_sources"] == [promotion_source]
        assert decision["canonical_mutations_allowed"] is False
        assert decision["tracked_artifacts_written"] is False
        report_path = decision["source_artifacts"]["proposal_tracking_report"]
        assert report_path == "runs/proposal_tracking_report.json"
        report = json.loads((workspace / report_path).read_text(encoding="utf-8"))
        (workspace / "runs").rename(tmp_path / phase)
        return decision, report["entries"]

    baseline, entries = gate("baseline", 0)
    assert baseline["blocking_statuses"] == baseline_statuses
    assert baseline["blocking_entries"] == []
    assert baseline["blocking_proposal_ids"] == []
    assert baseline["blocking_count"] == 0
    (entry,) = entries
    assert entry["proposal_id"] == "0001"
    assert entry["tracking_status"] == "tracked"
    assert promotion_source in entry["tracking_sources"]

    try:
        rule["blocking_statuses"] = [*baseline_statuses, "tracked"]
        policy.write_text(json.dumps({"gate_contract": rule}), encoding="utf-8")
        stricter, same_entries = gate("stricter", 1)
        assert same_entries == entries
        assert stricter["blocking_statuses"] == rule["blocking_statuses"]
        assert stricter["blocking_proposal_ids"] == ["0001"]
        assert stricter["blocking_count"] == 1
        (blocker,) = stricter["blocking_entries"]
        assert blocker["proposal_id"] == "0001"
        assert blocker["path"] == proposal.relative_to(workspace).as_posix()
        assert blocker["tracking_status"] == "tracked"
        assert blocker["blocking_reasons"] == ["blocking_status:tracked"]
    finally:
        policy.write_bytes(original_policy)

    assert policy.read_bytes() == original_policy
    assert gate("restored", 0) == (baseline, entries)

    # Change registration data under the restored rule. The runtime entry still tracks 0001.
    promotion_registry.write_bytes(b"[]\n")
    negative, _ = gate("missing-registration", 1)
    assert negative["blocking_statuses"] == baseline_statuses
    assert negative["blocking_proposal_ids"] == ["0001"]
    assert negative["blocking_count"] == 1
    (blocker,) = negative["blocking_entries"]
    assert blocker["proposal_id"] == "0001"
    assert blocker["tracking_status"] == "tracked"
    assert blocker["tracking_sources"] == ["proposal_runtime_registry"]
    assert blocker["blocking_reasons"] == [f"missing_source:{promotion_source}"]
