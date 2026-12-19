"""Compare one Supervisor graph-health observation with a pinned Swift reader (RFC 0242)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import supervisor as sg
from selection_preview_freshness_spec import PREVIEW_FRESH_SPEC, PreviewFreshness
from swift_preview import (
    INPUT_ERRORS,
    PreviewError,
    digest,
    encoded,
    file_digest,
    regular_bytes,
    swift_observation,
    validate_preview_options,
)

TOPOLOGY_FIELDS = (
    "source_spec_id",
    "source_title",
    "diagnostic_outcome",
    "subtree_spec_ids",
    "historical_descendant_ids",
)


def node_facts(spec: sg.SpecNode) -> dict[str, Any]:
    refines = spec.data.get("refines")
    return {
        "id": spec.id,
        "title": spec.title,
        "kind": str(spec.data.get("kind", "")),
        "depends_on": spec.depends_on,
        "refines": [str(item) for item in refines] if isinstance(refines, list) else [],
        "supersedes": sg.relation_ids(spec.data, "supersedes"),
        "superseded_by": sg.relation_ids(spec.data, "superseded_by"),
        "presence_state": sg.presence_state(spec.data),
        "gate_state": spec.gate_state,
        "last_outcome": str(spec.data.get("last_outcome", "")),
    }


def reference(node: sg.SpecNode, specs: list[sg.SpecNode]) -> dict[str, Any]:
    report = sg.inspect_canonical_graph_health(node=node, specs=specs)
    missing = next(
        (
            item["details"]
            for item in report["graph_health"]["observations"]
            if item["kind"] == "missing_dependency_target"
        ),
        [],
    )
    return {
        "topology": {key: report[key] for key in TOPOLOGY_FIELDS},
        "missing_dependency_target_ids": missing,
    }


def read_sources() -> dict[Path, bytes]:
    if sg.SPECS_DIR.parent.is_symlink() or sg.SPECS_DIR.is_symlink():
        raise ValueError("Expected local spec directories")
    return {path: regular_bytes(path) for path in sorted(sg.SPECS_DIR.glob("*.yaml"))}


def graph_state(target: str, sources: dict[Path, bytes]) -> str:
    # The ordinary observation checks queue integrity before inspecting a target.
    # Valid work items do not participate in graph-health calculations.
    if sg.RUNS_DIR.is_symlink():
        raise ValueError("Expected a local runs directory")
    for path in (sg.proposal_queue_path(), sg.refactor_queue_path()):
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Expected a regular queue file: {path.name}")
    if errors := sg.runtime_artifact_integrity_errors():
        raise ValueError("\n".join(errors))
    if sg.load_supervisor_policy()[1] != sg.SUPERVISOR_POLICY_SHA256:
        raise PreviewError("stale_preview")
    files = {path.name: digest(content) for path, content in sources.items()}
    return digest(encoded([target, files, file_digest(sg.supervisor_policy_path())]))


def load_graph(sources: dict[Path, bytes]) -> list[sg.SpecNode]:
    # Parse the bytes bound to the state token once for both implementations.
    specs = []
    for path, content in sources.items():
        data = sg.get_yaml_module().safe_load(content.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Invalid graph node: {path.name}")
        dependencies = data.get("depends_on", [])
        if not isinstance(dependencies, list) or not all(isinstance(d, str) for d in dependencies):
            raise ValueError(f"Invalid depends_on in {path.name}")
        specs.append(sg.SpecNode(path, data))
    return specs


def require_fresh(target: str, state: str, expected: str | None) -> None:
    try:
        current = graph_state(target, read_sources())
    except INPUT_ERRORS as error:
        raise PreviewError("stale_preview") from error
    if not PREVIEW_FRESH_SPEC.is_satisfied_by(PreviewFreshness(state, current, expected)):
        raise PreviewError("stale_preview")


def mismatched_fields(expected: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    """Only name known fields. Never echo unverified keys or report values."""
    if actual.keys() != expected.keys():
        return ["report"]
    topology = actual["topology"]
    if not isinstance(topology, dict) or topology.keys() != expected["topology"].keys():
        return ["topology"]
    fields = [
        f"topology.{key}" for key in TOPOLOGY_FIELDS if topology[key] != expected["topology"][key]
    ]
    if actual["missing_dependency_target_ids"] != expected["missing_dependency_target_ids"]:
        fields.append("missing_dependency_target_ids")
    return fields


def compare(args: argparse.Namespace) -> dict[str, Any]:
    target = args.target_spec.strip()
    sources = read_sources()
    state = graph_state(target, sources)
    if args.preview_state is not None and args.preview_state != state:
        raise PreviewError("stale_preview")
    specs = load_graph(sources)
    node = sg.graph_health_target(specs, target)
    payload = encoded({"target": node.id, "nodes": [node_facts(spec) for spec in specs]})
    expected = reference(node, specs)
    require_fresh(target, state, args.preview_state)
    _, actual = swift_observation(
        args.preview_binary, args.preview_sha256, payload, operation="graph-health"
    )
    require_fresh(target, state, args.preview_state)
    if actual != expected:
        return {"error": "graph_health_mismatch", "fields": mismatched_fields(expected, actual)}
    return {
        "comparison": "matched",
        "state_sha256": state,
        "snapshot_sha256": digest(payload),
        "policy_sha256": sg.SUPERVISOR_POLICY_SHA256,
        "binary_sha256": args.preview_sha256,
        "observation": expected,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare topology and missing dependency targets without starting a run.",
        allow_abbrev=False,
    )
    parser.add_argument("--observe-graph-health", action="store_true", required=True)
    parser.add_argument("--compare-swift", action="store_true", required=True)
    parser.add_argument("--target-spec", required=True)
    parser.add_argument(
        "--preview-binary", type=Path, required=True, help="Trusted s4-graph-health"
    )
    parser.add_argument("--preview-sha256", required=True, help="Expected executable SHA-256")
    parser.add_argument("--preview-state", help="Require state_sha256 from an earlier comparison")
    args = parser.parse_args()
    # argparse otherwise silently replaces an earlier explicit target or trusted pin.
    options = [arg.split("=", 1)[0] for arg in sys.argv[1:] if arg.startswith("--")]
    if len(options) != len(set(options)):
        parser.error("Specify each comparison option once")
    validate_preview_options(parser, args, swift=True)
    try:
        response = compare(args)
    except PreviewError as error:
        response = {"error": str(error)}
    except subprocess.TimeoutExpired:
        response = {"error": "graph_health_timeout"}
    except INPUT_ERRORS as error:
        print(f"Cannot compare graph health: {error}", file=sys.stderr)
        response = {"error": "invalid_graph_health_input"}
    print(json.dumps(response, sort_keys=True, allow_nan=False))
    return 2 if "error" in response else 0
