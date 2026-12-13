"""Read-only selection preview for an operator-selected engine (RFC 0243)."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import yaml

import specgraphkit_snapshot as exporter
import supervisor as sg
from selection_preview_freshness_spec import PREVIEW_FRESH_SPEC, PreviewFreshness

INPUT_ERRORS = (OSError, ValueError, TypeError, RuntimeError, OverflowError, yaml.YAMLError)


class PreviewError(Exception):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encoded(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()


def file_digest(path: Path, *, optional: bool = False) -> str | None:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        if optional:
            return None
        raise
    if not stat.S_ISREG(mode):
        raise ValueError(f"Expected regular file: {path.name}")
    return digest(path.read_bytes())


def source_digest() -> str:
    # The selection snapshot deliberately omits prose and non-ranking queue fields.
    if any(p.is_symlink() for p in (sg.SPECS_DIR.parent, sg.SPECS_DIR, sg.RUNS_DIR)):
        raise ValueError("Expected local spec and queue directories")
    paths = sorted(p for p in sg.SPECS_DIR.iterdir() if p.suffix == ".yaml")
    sources = {p.name: file_digest(p) for p in paths}
    queues = {
        p.name: file_digest(p, optional=True)
        for p in (sg.refactor_queue_path(), sg.proposal_queue_path())
    }
    policy = sg.supervisor_policy_path()
    if sg.load_supervisor_policy()[1] != sg.SUPERVISOR_POLICY_SHA256:
        raise PreviewError("stale_preview")
    return digest(encoded([sources, queues, file_digest(policy)]))


@dataclass(frozen=True)
class Capture:
    snapshot: bytes
    state: str


def capture() -> Capture:
    before = source_digest()
    payload = encoded(exporter.snapshot(sg.ROOT))
    if before != source_digest():
        raise PreviewError("stale_preview")
    return Capture(payload, digest(encoded([before, digest(payload)])))


def python_observation() -> tuple[int, dict[str, Any]]:
    """Use the installed selector, including its global cycle veto and queue semantics."""
    specs = sg.load_specs()
    cycles = sg.detect_cycles(specs)
    if cycles:
        return 1, {"error": "dependency_cycle", "cycles": cycles}
    node, item = sg.pick_next_work_item(specs)
    ids = {s.id for s in specs}
    missing = {s.id: sorted({p for p in s.inputs if not (sg.ROOT / p).is_file()}) for s in specs}
    result = {
        "selected_id": node.id if node else None,
        "selection_mode": sg.selection_mode_for_node(node, specs, item) if node else None,
        "pending_gates": [
            {"spec_id": g["spec_id"], "gate_state": g["gate_state"]}
            for g in sg.pending_gate_actions(specs)
        ],
        "missing_dependencies": {
            s.id: sorted(set(s.depends_on) - ids) for s in specs if set(s.depends_on) - ids
        },
        "missing_inputs": {k: v for k, v in missing.items() if v},
    }
    if item:
        result["selected_work_item_id"] = item["id"]
    return 0, result


def swift_observation(binary: Path, pin: str, payload: bytes) -> tuple[int, dict[str, Any]]:
    # Run the verified bytes, even if the operator later replaces the original path.
    if not stat.S_ISREG(binary.stat().st_mode) or not os.access(binary, os.X_OK):
        raise PreviewError("invalid_preflight")
    executable = binary.read_bytes()
    if digest(executable) != pin:
        raise PreviewError("preflight_digest_mismatch")
    with TemporaryDirectory(prefix="sg-preview-") as scratch:
        command = Path(scratch).resolve() / "s4-preflight"
        command.write_bytes(executable)
        command.chmod(0o500)
        run = subprocess.run(
            [str(command)],
            input=payload,
            cwd=scratch,
            env={"PATH": "/unavailable"},
            capture_output=True,
            timeout=30,
            check=False,
        )
    if run.returncode not in (0, 1) or run.stderr:
        raise PreviewError("preflight_failed")
    try:
        value = json.loads(
            run.stdout.decode(),
            object_pairs_hook=exporter.unique_object,
            parse_constant=exporter.reject_constant,
        )
    except (ValueError, RecursionError) as exc:
        raise PreviewError("invalid_preflight_output") from exc
    if not isinstance(value, dict):
        raise PreviewError("invalid_preflight_output")
    return run.returncode, value


def require_fresh(state: str, expected: str | None = None) -> None:
    try:
        end = capture()
    except INPUT_ERRORS as exc:
        raise PreviewError("stale_preview") from exc
    if not PREVIEW_FRESH_SPEC.is_satisfied_by(PreviewFreshness(state, end.state, expected)):
        raise PreviewError("stale_preview")


def preview(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    start = capture()
    if args.preview_state is not None and args.preview_state != start.state:
        raise PreviewError("stale_preview")

    reference = python_observation()
    result = reference
    if args.preview_engine == "swift":
        result = swift_observation(args.preview_binary, args.preview_sha256, start.snapshot)
    require_fresh(start.state, args.preview_state)
    if result != reference:
        raise PreviewError("preview_mismatch")
    code, observation = result
    return code, {
        "engine": args.preview_engine,
        "state_sha256": start.state,
        "snapshot_sha256": digest(start.snapshot),
        "policy_sha256": sg.SUPERVISOR_POLICY_SHA256,
        "binary_sha256": args.preview_sha256,
        "observation": observation,
    }


def dry_run_choice(
    specs: list[sg.SpecNode], observation: dict[str, Any]
) -> tuple[sg.SpecNode | None, dict[str, Any] | None]:
    """Rebind only the verified IDs. Prompt metadata always comes from Python."""
    if "selected_id" not in observation:
        # The Supervisor handles cycles before reaching single-pass selection.
        raise PreviewError("preview_mismatch")
    selected = observation["selected_id"]
    if selected is None:
        return None, None
    node = sg.index_specs(specs).get(selected)
    if node is None:
        raise PreviewError("stale_preview")
    item_id = observation.get("selected_work_item_id")
    if item_id is None:
        return node, None
    items = [row for row in sg.load_refactor_queue() if row.get("id") == item_id]
    if len(items) != 1:
        raise PreviewError("stale_preview")
    bound = sg.pick_next_refactor_work_item(specs, queue_items=items)
    if bound is None or bound[0].id != selected:
        raise PreviewError("preview_mismatch")
    return bound


def full_dry_run(response: dict[str, Any]) -> int:
    # Buffer even the early selection line and cycle diagnostics until the final check.
    output, errors = io.StringIO(), io.StringIO()
    with redirect_stdout(output), redirect_stderr(errors):
        code = sg.main(
            dry_run=True,
            dry_run_selector=lambda specs: dry_run_choice(specs, response["observation"]),
        )
    require_fresh(response["state_sha256"])
    sys.stdout.write(output.getvalue())
    sys.stderr.write(errors.getvalue())
    return code


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect one untargeted selection without executing or writing a run.",
        allow_abbrev=False,
    )
    parser.add_argument("--dry-run", action="store_true", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--selection-preview", action="store_true", help="JSON observation only")
    mode.add_argument("--selection-engine", choices=("python", "swift"), help="Full dry-run prompt")
    parser.add_argument("--preview-engine", choices=("python", "swift"), help="JSON mode only")
    parser.add_argument("--preview-binary", type=Path, help="Absolute path to trusted s4-preflight")
    parser.add_argument("--preview-sha256", help="Expected SHA-256 of the Swift executable")
    parser.add_argument("--preview-state", help="Require state_sha256 from an earlier preview")
    args = parser.parse_args()
    if args.selection_engine and args.preview_engine:
        parser.error("--preview-engine requires --selection-preview")
    args.preview_engine = args.selection_engine or args.preview_engine or "python"
    if args.preview_state is not None and not re.fullmatch("[0-9a-f]{64}", args.preview_state):
        parser.error("--preview-state requires a lowercase SHA-256")
    if args.preview_engine == "swift":
        if not (
            args.preview_binary
            and args.preview_binary.is_absolute()
            and re.fullmatch("[0-9a-f]{64}", args.preview_sha256 or "")
        ):
            parser.error("Swift requires an absolute --preview-binary and --preview-sha256")
    elif args.preview_binary is not None or args.preview_sha256 is not None:
        parser.error("Swift binary options require --preview-engine swift")
    try:
        code, response = preview(args)
        if args.selection_engine:
            return full_dry_run(response)
    except PreviewError as error:
        code, response = 2, {"error": str(error)}
    except subprocess.TimeoutExpired:
        code, response = 2, {"error": "preflight_timeout"}
    except INPUT_ERRORS as error:
        print(f"Cannot preview selection: {error}", file=sys.stderr)
        code, response = 2, {"error": "invalid_preview_input"}
    if args.selection_engine:
        print(f"Dry-run selection failed: {response['error']}", file=sys.stderr)
    else:
        print(json.dumps(response, sort_keys=True, allow_nan=False))
    return code
