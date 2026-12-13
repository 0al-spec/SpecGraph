"""Confirm the shared topology corpus against the actual Python observation route."""

import json
from pathlib import Path

CORPUS = (
    Path(__file__).resolve().parents[1]
    / "tools/swift/SpecGraphKit/Tests/SpecGraphKitTests/Fixtures/graph-health-topology.json"
)


def test_python_graph_health_topology_corpus(supervisor_module, tmp_path, monkeypatch, capsys):
    sg = supervisor_module
    fixture = json.loads(CORPUS.read_text(encoding="utf-8"))
    nodes = tmp_path / "specs" / "nodes"
    nodes.mkdir(parents=True)
    for attr, path in {
        "ROOT": tmp_path,
        "RUNS_DIR": tmp_path / "runs",
        "SPECS_DIR": nodes,
        "WORKTREES_DIR": tmp_path / ".worktrees",
    }.items():
        monkeypatch.setattr(sg, attr, path)
    for raw in fixture["nodes"]:
        data = dict(raw)
        if "presence_state" in data:
            data["presence"] = {"state": data.pop("presence_state")}
        (nodes / f"{data['id']}.yaml").write_text(json.dumps(data), encoding="utf-8")
    before = {path: path.read_bytes() for path in nodes.iterdir()}
    for case in fixture["cases"]:
        status = sg.main(
            observe_graph_health_mode=True, target_spec=case["target"], output_mode="full"
        )
        out = capsys.readouterr()
        if "expected" in case:
            assert status == 0 and out.err == ""
            payload = json.loads(out.out[out.out.index("\n{") + 1 :])
            assert {key: payload[key] for key in case["expected"]} == case["expected"]
        else:
            assert status == 1 and out.out == ""
            message = {
                "missing_target": "Spec not found",
                "target_not_spec": "Explicit target is not a spec node",
            }[case["error"]]
            assert out.err == f"{message}: {case['target']}\n"
    assert {path: path.read_bytes() for path in nodes.iterdir()} == before
    assert not sg.RUNS_DIR.exists()
