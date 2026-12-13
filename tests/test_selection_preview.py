"""Public Supervisor selection interface, including failures before publication."""

import hashlib
import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

COMMAND = [sys.executable, "-B", str(Path(__file__).resolve().parents[1] / "tools/supervisor.py")]
PREVIEW = ["--dry-run", "--selection-preview"]
NODE = "SG-SPEC-0001"
EXPECTED = {
    "selected_id": NODE,
    "selection_mode": "default_refine",
    "pending_gates": [],
    "missing_dependencies": {},
    "missing_inputs": {},
}


@pytest.fixture()
def workspace(tmp_path):
    specs = tmp_path / "specs/nodes"
    specs.mkdir(parents=True)
    (specs / f"{NODE}.yaml").write_text(f"id: {NODE}\nkind: spec\nstatus: outlined\n")
    return tmp_path


def invoke(root, *options, code=0):
    result = subprocess.run(
        [*COMMAND, *options], cwd=root, capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode == code, (result.stderr, result.stdout)
    return result


def preview(root, *options, code=0):
    return json.loads(invoke(root, *PREVIEW, *options, code=code).stdout)


def fixture_executable(root, body):
    path = root / "fake-preflight"
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o700)
    return [
        "--preview-engine",
        "swift",
        "--preview-binary",
        str(path),
        "--preview-sha256",
        hashlib.sha256(path.read_bytes()).hexdigest(),
    ]


def test_preview_default_and_prior_state(workspace):
    first = preview(workspace)
    assert first["engine"] == "python" and first["binary_sha256"] is None
    assert first["observation"] == EXPECTED
    assert not (workspace / "runs").exists()
    guard = ["--preview-state", first["state_sha256"]]
    assert preview(workspace, "--preview-engine", "python", *guard) == first
    (workspace / "runs").mkdir()
    queue = workspace / "runs/refactor_queue.json"
    queue.write_text("[]")
    second = preview(workspace)
    assert second["snapshot_sha256"] == first["snapshot_sha256"]
    assert second["state_sha256"] != first["state_sha256"]
    assert preview(workspace, *guard, code=2) == {"error": "stale_preview"}
    queue.write_text("[")
    assert preview(workspace, code=2) == {"error": "invalid_preview_input"}


@pytest.mark.parametrize(
    "option",
    [
        "--loop",
        "--auto-approve",
        "--target-spec=SG-SPEC-0001",
        "--preview-engine=swift",
        "--preview-binary=/bin/echo",
    ],
)
def test_preview_cannot_enter_another_mode(workspace, option):
    assert not invoke(workspace, *PREVIEW, option, code=2).stdout
    assert not (workspace / "runs").exists()


def test_required_switches_and_pins(workspace):
    marker = workspace / "called"
    flags = fixture_executable(workspace, f"echo ran > {shlex.quote(str(marker))}")
    assert not invoke(workspace, "--selection-preview", *flags, code=2).stdout
    assert not invoke(workspace, "--dry-run", *flags, code=2).stdout
    assert preview(workspace, *flags[:-1], "0" * 64, code=2) == {
        "error": "preflight_digest_mismatch"
    }
    assert preview(workspace, *flags, "--preview-state", "f" * 64, code=2) == {
        "error": "stale_preview"
    }
    assert not marker.exists()


@pytest.mark.parametrize(
    "body, error",
    [
        ("exit 2", "preflight_failed"),
        ("echo '{'", "invalid_preflight_output"),
        ('echo \'{"cycles":[],"cycles":[]}\'', "invalid_preflight_output"),
        ("echo '{}'", "preview_mismatch"),
        (f"echo '{json.dumps(EXPECTED)}'; exit 1", "preview_mismatch"),
    ],
)
def test_swift_failure_never_yields_the_python_candidate(workspace, body, error):
    flags = fixture_executable(workspace, body)
    assert preview(workspace, *flags, code=2) == {"error": error}


@pytest.mark.parametrize("change", ["queue", "node", "input"])
def test_discard_candidate_when_sources_change_during_comparison(workspace, change):
    node = workspace / f"specs/nodes/{NODE}.yaml"
    (workspace / "runs").mkdir()
    queue = workspace / "runs/proposal_queue.json"
    queue.write_text("[]")
    if change == "input":
        node.write_text(node.read_text() + "inputs: [document.md]\n")
    path = {"queue": queue, "node": node, "input": workspace / "document.md"}[change]
    old = preview(workspace)
    flags = fixture_executable(
        workspace,
        f"echo >> {shlex.quote(str(path))}\necho '{json.dumps(old['observation'])}'",
    )
    assert preview(workspace, *flags, code=2) == {"error": "stale_preview"}
    fresh = preview(workspace)
    assert fresh["state_sha256"] != old["state_sha256"]
    assert (fresh["snapshot_sha256"] != old["snapshot_sha256"]) == (change == "input")
