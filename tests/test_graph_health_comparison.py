"""Public Supervisor comparison failures must never publish a partial observation."""

import hashlib
import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

COMMAND = [
    sys.executable,
    "-B",
    str(Path(__file__).resolve().parents[1] / "tools/supervisor.py"),
    "--compare-swift",
]
OBSERVE = ["--observe-graph-health", "--target-spec", "source"]
EXPECTED = {
    "topology": {
        "source_spec_id": "source",
        "source_title": "Source",
        "diagnostic_outcome": "retry",
        "subtree_spec_ids": ["source"],
        "historical_descendant_ids": ["old"],
    },
    "missing_dependency_target_ids": ["z", "a", "z"],
}


@pytest.fixture
def workspace(tmp_path):
    nodes = tmp_path / "specs/nodes"
    nodes.mkdir(parents=True)
    (nodes / "source.yaml").write_text(
        "id: source\ntitle: Source\nkind: spec\ngate_state: retry_pending\n"
        "depends_on: [z, old, a, z]\nsupersedes: old\n"
    )
    (nodes / "old.yaml").write_text("id: old\nkind: spec\nrefines: [source]\n")
    (nodes / "note.yaml").write_text("id: note\nkind: note\n")
    return tmp_path


def executable(root, body):
    path = root / "probe"
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o700)
    return [
        "--preview-binary",
        str(path),
        "--preview-sha256",
        hashlib.sha256(path.read_bytes()).hexdigest(),
    ]


def invoke(root, *args, code=2):
    had_runs = (root / "runs").exists()
    run = subprocess.run(
        [*COMMAND, *args], cwd=root, capture_output=True, text=True, timeout=15, check=False
    )
    assert run.returncode == code, (run.stderr, run.stdout)
    assert (root / "runs").exists() == had_runs
    assert not (root / ".worktrees").exists()
    return run.stdout


def test_one_target_one_snapshot_and_prior_state(workspace):
    flags = executable(workspace, f"echo '{json.dumps(EXPECTED)}'")
    first = json.loads(invoke(workspace, *OBSERVE, *flags, code=0))
    assert first["comparison"] == "matched"
    assert first["observation"] == EXPECTED
    assert first["binary_sha256"] == flags[-1]
    guard = ["--preview-state", first["state_sha256"]]
    assert json.loads(invoke(workspace, *OBSERVE, *flags, *guard, code=0)) == first

    # A different target or even an edit outside the Swift projection invalidates the token.
    changed = json.loads(invoke(workspace, *OBSERVE[:-1], "old", *flags, *guard))
    assert changed == {"error": "stale_preview"}
    with (workspace / "specs/nodes/note.yaml").open("a") as stream:
        stream.write("# local edit\n")
    assert json.loads(invoke(workspace, *OBSERVE, *flags, *guard)) == {"error": "stale_preview"}
    fresh = json.loads(invoke(workspace, *OBSERVE, *flags, code=0))
    assert fresh["snapshot_sha256"] == first["snapshot_sha256"]
    assert fresh["state_sha256"] != first["state_sha256"]


def test_closed_grammar_and_pins_precede_invocation(workspace):
    marker = workspace / "called"
    flags = executable(workspace, f"echo ran > {shlex.quote(str(marker))}")
    for args in (
        [],
        OBSERVE[1:],
        OBSERVE[:1],
        [*OBSERVE, "--target-spec=old"],
        [*OBSERVE, "--preview-sha256=" + "a" * 64],
        [*OBSERVE, "--loop"],
        [*OBSERVE, "--auto-approve"],
        [*OBSERVE, "--operator-request-packet=packet.json"],
        [*OBSERVE, "--dry-run", "--selection-preview"],
        [*OBSERVE, "--run-authority", "materialize_one_child"],
    ):
        assert not invoke(workspace, *args, *flags)
    assert not invoke(workspace, *OBSERVE, *flags[:2])
    assert not invoke(workspace, *OBSERVE, flags[0], "probe", *flags[2:])
    assert not invoke(workspace, *OBSERVE, *flags[:-1], "bad")
    assert not invoke(workspace, *OBSERVE, *flags, "--preview-state=bad")
    assert json.loads(invoke(workspace, *OBSERVE, *flags, "--preview-state", "0" * 64)) == {
        "error": "stale_preview"
    }
    assert json.loads(invoke(workspace, *OBSERVE, *flags[:-1], "0" * 64)) == {
        "error": "graph_health_digest_mismatch"
    }
    for target in ("unknown", "note"):
        assert json.loads(invoke(workspace, *OBSERVE[:-1], target, *flags)) == {
            "error": "invalid_graph_health_input"
        }
    assert not marker.exists()


@pytest.mark.parametrize("name", ["proposal_queue.json", "refactor_queue.json"])
def test_comparison_respects_supervisor_queue_integrity(workspace, name):
    runs = workspace / "runs"
    runs.mkdir()
    queue = runs / name
    queue.write_text("[")
    marker = workspace / "called"
    flags = executable(workspace, f"echo ran > {shlex.quote(str(marker))}")
    assert json.loads(invoke(workspace, *OBSERVE, *flags)) == {
        "error": "invalid_graph_health_input"
    }
    assert not marker.exists()
    assert queue.read_text() == "["

    queue.write_text("[]")
    flags = executable(workspace, f"echo '{json.dumps(EXPECTED)}'")
    first = json.loads(invoke(workspace, *OBSERVE, *flags, code=0))
    queue.write_text("[{}]")
    guard = ["--preview-state", first["state_sha256"]]
    assert json.loads(invoke(workspace, *OBSERVE, *flags, *guard, code=0)) == first
    assert queue.read_text() == "[{}]"
    assert list(runs.iterdir()) == [queue]

    # Simulate an external writer corrupting a queue while the probe runs.
    flags = executable(
        workspace, f"echo '[' > {shlex.quote(str(queue))}\necho '{json.dumps(EXPECTED)}'"
    )
    assert json.loads(invoke(workspace, *OBSERVE, *flags)) == {"error": "stale_preview"}


@pytest.mark.parametrize(
    "body, diagnostic",
    [
        ("echo '{'", "invalid_graph_health_output"),
        ("""echo '{"topology":{}, "topology":{}}'""", "invalid_graph_health_output"),
        (f"echo '{json.dumps(EXPECTED)}'; exit 1", "graph_health_failed"),
        (f"echo '{json.dumps(EXPECTED)}'; echo warning >&2", "graph_health_failed"),
    ],
)
def test_no_partial_output_or_fallback(workspace, body, diagnostic):
    flags = executable(workspace, body)
    assert json.loads(invoke(workspace, *OBSERVE, *flags)) == {"error": diagnostic}


@pytest.mark.parametrize(
    "response, field",
    [
        ({}, "report"),
        ({**EXPECTED, "extra": True}, "report"),
        ({**EXPECTED, "topology": {}}, "topology"),
        (
            {**EXPECTED, "topology": {**EXPECTED["topology"], "diagnostic_outcome": "done"}},
            "topology.diagnostic_outcome",
        ),
        (
            {**EXPECTED, "missing_dependency_target_ids": ["z", "a"]},
            "missing_dependency_target_ids",
        ),
    ],
)
def test_disagreement_names_the_field_without_either_observation(workspace, response, field):
    flags = executable(workspace, f"echo '{json.dumps(response)}'")
    assert json.loads(invoke(workspace, *OBSERVE, *flags)) == {
        "error": "graph_health_mismatch",
        "fields": [field],
    }


@pytest.mark.parametrize("change", ["edit", "add", "remove"])
def test_change_after_export_invalidates_a_matching_report(workspace, change):
    nodes = workspace / "specs/nodes"
    note = shlex.quote(str(nodes / "note.yaml"))
    command = {
        "edit": f"echo '# edit' >> {note}",
        "add": f"echo 'id: another' > {shlex.quote(str(nodes / 'another.yaml'))}",
        "remove": f"/bin/rm {note}",
    }[change]
    flags = executable(workspace, f"{command}\necho '{json.dumps(EXPECTED)}'")
    assert json.loads(invoke(workspace, *OBSERVE, *flags)) == {"error": "stale_preview"}
