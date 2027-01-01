"""Read one pinned operator declaration and an optional provider observation."""

import re
from pathlib import Path

from intent_decision_review.sources import encoded, strict_json
from native_bdd import load_native_bdd
from scenario_observation_spec import SCENARIO_OBSERVATION_SPEC, Call, ObservationFacts
from traceability.criterion_inputs import fields, read_regular, sha256
from traceability.publication import text


def _document(raw: bytes, names: str, label: str) -> dict:
    data = fields(strict_json(raw), f"schema_version {names}", label)
    encoded(data).encode()  # Reject isolated surrogate escapes before comparing text.
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError(f"unsupported {label} schema_version")
    return data


def _call(data: dict) -> Call:
    return Call(
        text(data["actor"], "actor"),
        text(data["call_site"], "call_site"),
        text(data["effect"], "effect"),
    )


def _obligation(raw: bytes) -> tuple[dict, Call]:
    obligation = _document(
        raw,
        "spec_id node_sha256 scenario_id step_index actor call_site effect",
        "scenario obligation",
    )
    for key in ("spec_id", "scenario_id"):
        text(obligation[key], key)
    expected = _call(obligation)
    if not re.fullmatch(r"[0-9a-f]{64}", text(obligation["node_sha256"], "node_sha256")):
        raise ValueError("node_sha256 must be 64 lowercase hex digits")
    index = obligation["step_index"]
    if type(index) is not int or index < 0:
        raise ValueError("step_index must be a nonnegative integer")
    return obligation, expected


def _binding_gap(spec_id: str, node_path: Path, obligation: dict) -> str | None:
    if obligation["spec_id"] != spec_id:
        return "spec_mismatch"
    source = load_native_bdd(read_regular(node_path).decode(), profile="bdd_scenarios_v1")
    if source.source_sha256 != obligation["node_sha256"]:
        return "stale_node"
    if source.findings:
        return "invalid_scenarios"
    for scenario in source.scenarios:
        if scenario.id == obligation["scenario_id"] and obligation["step_index"] < len(
            scenario.steps
        ):
            return None
    return "unmatched_step"


def _observation_gap(path: Path | None, pin: str, expected: Call) -> str | None:
    if path is None:
        return "missing_observation"
    try:
        report = _document(
            read_regular(path),
            "obligation_sha256 operation_id actor call_site effect source witness",
            "scenario observation",
        )
        if report["obligation_sha256"] != pin:
            return "obligation_mismatch"
        witness = fields(report["witness"], "operation_id effect source", "witness")
        facts = ObservationFacts(
            expected=expected,
            observed=_call(report),
            operation_id=text(report["operation_id"], "operation_id"),
            source=text(report["source"], "source"),
            witness_operation_id=text(witness["operation_id"], "witness.operation_id"),
            witness_effect=text(witness["effect"], "witness.effect"),
            witness_source=text(witness["source"], "witness.source"),
        )
    except (OSError, ValueError, RecursionError):
        return "invalid_observation"
    decision = SCENARIO_OBSERVATION_SPEC.decide(facts)
    return decision.value if decision.matched else "unresolved_observation"


def scenario_observation(
    spec_id: str, node_path: Path, obligation_path: Path, observation_path: Path | None
) -> dict:
    raw = read_regular(obligation_path)
    obligation, expected = _obligation(raw)
    pin = sha256(raw)
    gap = _binding_gap(spec_id, node_path, obligation)
    if not gap:
        gap = _observation_gap(observation_path, pin, expected)
    return {
        "obligation_sha256": pin,
        "node_sha256": obligation["node_sha256"],
        "scenario_id": obligation["scenario_id"],
        "step_index": obligation["step_index"],
        "state": "review_gap" if gap else "reported_match",
        "findings": [gap] if gap else [],
        "trust": "provider_reported",
        "admission": "not_evaluated",
    }
