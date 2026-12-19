"""Compare the read-only Swift graph-health executable with the Python snapshot."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


def invoke(request, cwd, *args):
    return subprocess.run(
        [os.environ["SPECGRAPH_KIT_GRAPH_HEALTH"], *args],
        input=json.dumps(request).encode(),
        cwd=cwd,
        capture_output=True,
        timeout=10,
        check=False,
    )


def test_canonical_graph_health_cli(tmp_path):
    snapshot = json.loads(Path(os.environ["SPECGRAPH_KIT_GRAPH_HEALTH_SNAPSHOT"]).read_bytes())
    assert snapshot["cases"]
    for example in snapshot["cases"]:
        request = {"target": example["target"], "nodes": snapshot["nodes"]}
        result = invoke(request, tmp_path)
        assert result.returncode == 0, (example["target"], result.stdout, result.stderr)
        assert json.loads(result.stdout) == {
            "topology": example["expected"],
            "missing_dependency_target_ids": example["missing_dependency_target_ids"],
        }, example["target"]
    assert not list(tmp_path.iterdir())


def test_graph_health_cli_reports_missing_targets(tmp_path):
    result = invoke(
        {
            "target": "source",
            "nodes": [
                {"id": "source", "title": "Source", "kind": "spec", "depends_on": ["absent"]}
            ],
        },
        tmp_path,
    )
    assert result.returncode == 0, result.stdout
    assert json.loads(result.stdout)["missing_dependency_target_ids"] == ["absent"]
    assert not list(tmp_path.iterdir())


def test_graph_health_cli_reports_invalid_inputs(tmp_path):
    absent = {"target": "unavailable", "nodes": []}
    for request, args, diagnostic in [
        (absent, [], "missing_target"),
        (absent, ["--unknown"], "invalid_arguments"),
        ({"target": False, "nodes": []}, [], "invalid_snapshot"),
    ]:
        result = invoke(request, tmp_path, *args)
        assert result.returncode == 2
        assert json.loads(result.stdout) == {"error": diagnostic}
    assert not list(tmp_path.iterdir())


def compare_via_supervisor(root, target):
    supervisor = Path(__file__).resolve().parents[1] / "tools/supervisor.py"
    binary = Path(os.environ["SPECGRAPH_KIT_GRAPH_HEALTH"])
    pin = hashlib.sha256(binary.read_bytes()).hexdigest()
    run = subprocess.run(
        [
            sys.executable,
            "-B",
            str(supervisor),
            "--observe-graph-health",
            "--target-spec",
            target,
            "--compare-swift",
            "--preview-binary",
            str(binary),
            "--preview-sha256",
            pin,
        ],
        cwd=root,
        capture_output=True,
        timeout=45,
        check=False,
    )
    assert run.returncode == 0 and not run.stderr, (run.stderr, run.stdout)
    result = json.loads(run.stdout)
    assert result["comparison"] == "matched"
    assert result["binary_sha256"] == pin
    return result["observation"]


def test_supervisor_compares_canonical_target():
    snapshot = json.loads(Path(os.environ["SPECGRAPH_KIT_GRAPH_HEALTH_SNAPSHOT"]).read_bytes())
    example = next(case for case in snapshot["cases"] if case["target"] == "SG-SPEC-0003")
    assert compare_via_supervisor(Path(__file__).resolve().parents[1], example["target"]) == {
        "topology": example["expected"],
        "missing_dependency_target_ids": example["missing_dependency_target_ids"],
    }


def test_supervisor_preserves_missing_targets_and_history(tmp_path):
    nodes = tmp_path / "specs/nodes"
    nodes.mkdir(parents=True)
    (nodes / "root.yaml").write_text(
        "id: root\nkind: spec\nsupersedes: old\ndepends_on: [z, old, a, z]\n"
    )
    (nodes / "old.yaml").write_text("id: old\nkind: spec\nrefines: [root]\n")
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    result = compare_via_supervisor(tmp_path, "root")
    assert result["topology"]["historical_descendant_ids"] == ["old"]
    assert result["topology"]["subtree_spec_ids"] == ["root"]
    assert result["missing_dependency_target_ids"] == ["z", "a", "z"]
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before
    assert not (tmp_path / "runs").exists()
