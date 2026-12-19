"""Trusted executable and JSON transport shared by read-only Supervisor previews."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Literal

import yaml

import specgraphkit_snapshot as exporter

INPUT_ERRORS = (OSError, ValueError, TypeError, RuntimeError, OverflowError, yaml.YAMLError)


class PreviewError(Exception):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encoded(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()


def regular_bytes(path: Path) -> bytes:
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Expected regular file: {path.name}")
    return path.read_bytes()


def file_digest(path: Path, *, optional: bool = False) -> str | None:
    try:
        return digest(regular_bytes(path))
    except FileNotFoundError:
        if optional:
            return None
        raise


def validate_preview_options(
    parser: argparse.ArgumentParser, args: argparse.Namespace, *, swift: bool
) -> None:
    if args.preview_state is not None and not re.fullmatch("[0-9a-f]{64}", args.preview_state):
        parser.error("--preview-state requires a lowercase SHA-256")
    if not swift:
        if args.preview_binary is not None or args.preview_sha256 is not None:
            parser.error("Swift binary options require --preview-engine swift")
        return
    if not (
        args.preview_binary
        and args.preview_binary.is_absolute()
        and re.fullmatch("[0-9a-f]{64}", args.preview_sha256 or "")
    ):
        parser.error("Swift requires an absolute --preview-binary and --preview-sha256")


def swift_observation(
    binary: Path, pin: str, payload: bytes, *, operation: Literal["preflight", "graph-health"]
) -> tuple[int, dict[str, Any]]:
    label = operation.replace("-", "_")
    # Run the verified bytes, even if the operator later replaces the original path.
    if not stat.S_ISREG(binary.stat().st_mode) or not os.access(binary, os.X_OK):
        raise PreviewError(f"invalid_{label}")
    executable = binary.read_bytes()
    if digest(executable) != pin:
        raise PreviewError(f"{label}_digest_mismatch")
    with TemporaryDirectory(prefix="sg-preview-") as scratch:
        command = Path(scratch).resolve() / f"s4-{operation}"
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
    # Only selection has a valid negative decision (a dependency cycle).
    accepted_codes = (0, 1) if operation == "preflight" else (0,)
    if run.returncode not in accepted_codes or run.stderr:
        raise PreviewError(f"{label}_failed")
    try:
        value = json.loads(
            run.stdout.decode(),
            object_pairs_hook=exporter.unique_object,
            parse_constant=exporter.reject_constant,
        )
    except (ValueError, RecursionError) as exc:
        raise PreviewError(f"invalid_{label}_output") from exc
    if not isinstance(value, dict):
        raise PreviewError(f"invalid_{label}_output")
    return run.returncode, value
