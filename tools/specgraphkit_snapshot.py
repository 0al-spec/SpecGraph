"""Export graph facts for the optional S3 reader without selecting or executing work."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import stat
import sys
from pathlib import Path
from typing import Any

import yaml

from spec_yaml import load_yaml_text
from supervisor import SpecNode, parse_iso_datetime, policy_lookup


def timestamp_us(value: object) -> int | None:
    timestamp = parse_iso_datetime(value)
    if timestamp is None:
        return None
    epoch = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    return (timestamp - epoch) // dt.timedelta(microseconds=1)


def node_facts(path: Path) -> dict[str, Any]:
    data = load_yaml_text(path.read_text(encoding="utf-8"))
    node = SpecNode(path, data)
    if not isinstance(data.get("id"), str) or node.id != path.stem:
        raise ValueError(f"{path.name}: missing or mismatched id")
    for field in ("depends_on", "inputs"):
        values = data.get(field, [])
        if not isinstance(values, list) or not all(
            isinstance(v, str) and v.strip() for v in values
        ):
            raise ValueError(f"{path.name}: expected a list of strings for {field}")
    maturity = data.get("maturity", 0.0)
    if isinstance(maturity, bool) or not math.isfinite(float(maturity)):
        raise ValueError(f"{path.name}: invalid maturity")
    return {
        "id": node.id,
        "status": node.status,
        "gate_state": node.gate_state,
        "maturity": node.maturity,
        "depends_on": node.depends_on,
        "inputs": node.inputs,
        "last_outcome": str(data.get("last_outcome", "")).strip(),
        "last_gate_decision": str(data.get("last_gate_decision", "")).strip().lower(),
        "last_gate_at_us": timestamp_us(data.get("last_gate_at")),
        "last_run_at_us": timestamp_us(data.get("last_run_at")),
    }


def workspace_path(root: Path, relative: str) -> Path:
    path = root / relative
    if Path(relative).is_absolute() or not path.resolve().is_relative_to(root):
        raise ValueError(f"expected a workspace path: {relative}")
    return path


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def reject_constant(value: str) -> None:
    raise ValueError(f"not a JSON number: {value}")


def selection_fields(row: dict[str, Any], *, refactor: bool) -> dict[str, str]:
    """Copy only raw selector inputs. In particular, ignore cached execution_policy."""
    if not isinstance(row, dict):
        raise ValueError("expected a queue object")
    fields = {
        "spec_id": row.get("spec_id"),
        "signal": row.get("signal"),
        "status": row.get("status", "proposed"),
    }
    if refactor:
        fields.update(
            id=row.get("id"),
            work_item_type=row.get("work_item_type"),
            refactor_kind=row.get("refactor_kind", ""),
        )
    facts = {}
    for key, value in fields.items():
        if not isinstance(value, str) or (key != "refactor_kind" and not value.strip()):
            raise ValueError(f"invalid queue field {key}")
        # Ranking uses the original signal and work-item ID. Matching trims the signal.
        facts[key] = value if key in {"id", "signal"} else value.strip()
    return facts


def read_queue(root: Path, name: str) -> list[dict[str, str]]:
    path = workspace_path(root, f"runs/{name}.json")
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError(f"{name}: expected a local queue file")
    try:
        mode = path.stat().st_mode
    except FileNotFoundError:
        return []
    if not stat.S_ISREG(mode):
        raise ValueError(f"{name}: expected a regular queue file")
    try:
        rows = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
        if not isinstance(rows, list):
            raise ValueError("expected a JSON array")
        return [selection_fields(row, refactor=name == "refactor_queue") for row in rows]
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error


def queue_facts(root: Path) -> dict[str, Any]:
    refactors = read_queue(root, "refactor_queue")
    proposals = read_queue(root, "proposal_queue")
    if len({row["id"] for row in refactors}) != len(refactors):
        raise ValueError("duplicate refactor_queue id")
    queues = {"refactor_queue": refactors, "proposal_queue": proposals}
    if not refactors and not proposals:
        return {"schema_version": 1, **queues}
    # Use the exporting engine's policy, as the Python selector does.
    return {
        "schema_version": 2,
        **queues,
        "queue_policy": {
            "refactor_signal_priority": policy_lookup(
                "selection_priorities.refactor_signal_priority"
            ),
            "subtree_shape_signals": policy_lookup("queue_policy.subtree_shape_signals"),
            "lower_boundary_handoff_signals": policy_lookup(
                "queue_policy.lower_boundary_handoff_signals"
            ),
        },
    }


def snapshot(root: Path) -> dict[str, Any]:
    root = root.resolve(strict=True)
    queues = queue_facts(root)
    directory = workspace_path(root, "specs/nodes")
    nodes = [
        node_facts(workspace_path(root, path.relative_to(root).as_posix()))
        for path in sorted(directory.iterdir())
        if path.suffix == ".yaml"
    ]
    if not nodes:
        raise ValueError("no canonical nodes")
    inputs = {item for node in nodes for item in node["inputs"]}
    return {
        **queues,
        "nodes": nodes,
        "available_inputs": sorted(item for item in inputs if workspace_path(root, item).is_file()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        print(json.dumps(snapshot(args.workspace), allow_nan=False, sort_keys=True))
    except (OSError, RuntimeError, ValueError, TypeError, OverflowError, yaml.YAMLError) as error:
        print(f"Cannot export S3 snapshot: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
