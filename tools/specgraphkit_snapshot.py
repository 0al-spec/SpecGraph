"""Export graph facts for the optional S3 reader without selecting or executing work."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path
from typing import Any

import yaml

from spec_yaml import load_yaml_text
from supervisor import SpecNode, parse_iso_datetime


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


def snapshot(root: Path) -> dict[str, Any]:
    root = root.resolve(strict=True)
    for name in ("refactor_queue", "proposal_queue"):
        path = workspace_path(root, f"runs/{name}.json")
        if path.is_symlink() or (
            path.exists() and json.loads(path.read_text(encoding="utf-8")) != []
        ):
            raise ValueError(f"{name}: S3 requires an absent or empty queue")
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
        "schema_version": 1,
        "refactor_queue": [],
        "proposal_queue": [],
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
