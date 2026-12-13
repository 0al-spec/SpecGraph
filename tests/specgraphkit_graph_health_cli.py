"""Compare the read-only Swift graph-health executable with the Python snapshot."""

import json
import os
import subprocess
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
