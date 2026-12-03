"""Adapt the adopted native BDD profile to SpecSpace's optional read projection."""

from __future__ import annotations

import hashlib
import json

import yaml

from native_bdd import BDDResult, BDDScenarioPresence, load_native_bdd

SCHEMA_VERSION = "spec_node_scenarios/v1"
SIDECAR_SUFFIX = ".scenarios.json"
MAX_PROJECTION_BYTES = 64 * 1024


def _json_bytes(payload: dict[str, object]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _finding(state: str, code: str) -> dict[str, object]:
    return {"schema_version": SCHEMA_VERSION, "state": state, "finding": {"code": code}}


def _projection(result: BDDResult) -> dict[str, object]:
    if result.presence is BDDScenarioPresence.INVALID:
        return _finding("invalid", "invalid_source")

    source = {
        "kind": "specgraph_native",
        "ref": "specification.bdd_scenarios",
        "sha256": result.source_sha256,
    }
    if result.presence is BDDScenarioPresence.EMPTY:
        return {"schema_version": SCHEMA_VERSION, "state": "empty", "source": source}

    entries = []
    for scenario in result.scenarios:
        entry: dict[str, object] = {"id": scenario.id, "steps": list(scenario.steps)}
        if scenario.title is not None:
            entry["scenario"] = scenario.title
        entries.append(entry)
    return {
        "schema_version": SCHEMA_VERSION,
        "state": "present",
        "source": source,
        "native": entries,
    }


def native_scenario_sidecar(
    published_yaml: bytes, *, source_redacted: bool
) -> dict[str, object] | None:
    """Bind a projection to a published flat spec node and its exact YAML bytes."""
    text = published_yaml.decode("utf-8")
    try:
        node = yaml.safe_load(text)
    except (ValueError, TypeError, yaml.YAMLError):
        return None
    # Locate the node as the file provider does. The strict loader below
    # validates the original text, never this permissive routing view.
    if not isinstance(node, dict):
        return None

    node_id = node.get("id")
    spec = node.get("specification")
    if not isinstance(node_id, str) or not node_id.strip() or node.get("kind") == "Node":
        return None
    if not isinstance(spec, dict) or "bdd_scenarios" not in spec:
        return None

    try:
        node_id.encode("utf-8")
    except UnicodeEncodeError:
        return None

    if source_redacted:
        projection = _finding("unavailable", "source_mismatch")
    else:
        result = load_native_bdd(text, profile="bdd_scenarios_v1")
        projection = _projection(result)
        try:
            if len(_json_bytes(projection)) > MAX_PROJECTION_BYTES:
                projection = _finding("unavailable", "size_limit")
        except UnicodeEncodeError:
            projection = _finding("invalid", "invalid_source")

    return {
        "node_id": node_id,
        "node_sha256": hashlib.sha256(published_yaml).hexdigest(),
        "scenario_projection": projection,
    }


def encode_sidecar(sidecar: dict[str, object]) -> bytes:
    return _json_bytes(sidecar) + b"\n"


def withhold_scenario_content(sidecar: dict[str, object]) -> dict[str, object]:
    return {**sidecar, "scenario_projection": _finding("unavailable", "source_mismatch")}
