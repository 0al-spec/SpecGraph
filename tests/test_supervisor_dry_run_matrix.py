"""Exercise the public dry-run CLI against an isolated graph and detect attempted writes."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = Path(__file__).with_name("supervisor_cli_observation_worker.py")
CLI = ROOT / "tools" / "supervisor.py"


@dataclass(frozen=True)
class Case:
    flags: tuple[str, ...]
    status: int
    output_fragment: str


def standalone_commands(cli: Path) -> tuple[str, ...]:
    """Use the dispatcher registry so new standalone modes are exercised automatically."""
    tree = ast.parse(cli.read_bytes(), filename=str(cli))
    main = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    registry = next(
        assignment.value
        for assignment in main.body
        if isinstance(assignment, ast.Assign)
        and any(
            isinstance(name, ast.Name) and name.id == "standalone_modes"
            for name in assignment.targets
        )
    )
    assert isinstance(registry, ast.Dict), "standalone CLI registry must enumerate command flags"
    commands = tuple(ast.literal_eval(key) for key in registry.keys)
    assert len(commands) == len(set(commands)) and all(
        isinstance(flag, str) and flag.startswith("--") for flag in commands
    )
    # These controls must still be tested even if the registry changes.
    assert {"--build-proposal-work-claim-report", "--check-proposal-work-claim-gate"} <= set(
        commands
    )
    return commands


def cases(cli: Path) -> list[Case]:
    first = "--target-spec", "SG-SPEC-0001"
    second = "--target-spec", "SG-SPEC-0002"
    prerequisites = {
        "--build-branch-rewrite-preview": second,
        "--validate-transition-packet": ("transition.json",),
        "--build-project-ontology-context-check": second,
        "--build-supervisor-evidence-packet": ("--supervisor-run-path", "runs/example.json"),
        "--build-supervisor-stalled-run-salvage": (
            "--salvage-worktree-path",
            ".worktrees/isolated",
        ),
    }
    cases = []
    for flag in standalone_commands(cli):
        argv = (flag, *prerequisites.get(flag, ()))
        if flag == "--allocate-proposal-id":
            cases.append(Case(argv, 0, '"next_proposal_id"'))
        elif flag == "--build-project-ontology-context-check":
            cases.append(Case(argv, 2, "ontology context check cannot be combined"))
        elif flag == "--build-branch-rewrite-preview":
            cases.append(
                Case(
                    argv, 1, f"{flag} must be used as a standalone command with --target-spec only"
                )
            )
        else:
            cases.append(Case(argv, 1, f"{flag} must be used as a standalone command"))
    return cases + [
        Case((), 0, "Would execute prompt for: SG-SPEC-0002"),
        Case(first, 0, "Would execute prompt for: SG-SPEC-0001"),
        Case((*first, "--split-proposal"), 0, '"selection_mode": "split_refactor_proposal"'),
        Case(
            ("--operator-request-packet", "request.json"),
            0,
            "Would execute prompt for: SG-SPEC-0002",
        ),
        Case(("--auto-approve",), 0, "Would execute prompt for: SG-SPEC-0002"),
        Case(("--selection-preview",), 0, '"state_sha256"'),
        Case(("--selection-engine", "python"), 0, "Would execute prompt for: SG-SPEC-0002"),
        Case(("--list-stale-runtime",), 0, "No stale gate states or worktrees found."),
        Case(
            ("--resolve-gate", "SG-SPEC-0001", "--decision", "retry"),
            1,
            "--resolve-gate cannot be combined with --dry-run",
        ),
        Case(
            (*first, "--apply-split-proposal"),
            1,
            "--apply-split-proposal cannot be combined with --dry-run",
        ),
        Case(("--loop", "--auto-approve"), 1, "--loop cannot be combined with --dry-run"),
        Case(
            ("--clean-stale-runtime",), 1, "--dry-run cannot be combined with --clean-stale-runtime"
        ),
        Case(
            (*first, "--observe-graph-health"),
            1,
            "--observe-graph-health must be used only with --target-spec",
        ),
        Case(
            ("--operator-request-packet", "missing.json", "--loop"),
            1,
            "--operator-request-packet cannot be combined with gate, loop",
        ),
        Case(
            ("--selection-preview", "--build-proposal-work-claim-report"),
            2,
            "unrecognized arguments",
        ),
        Case(
            ("--selection-engine", "python", "--check-proposal-work-claim-gate"),
            2,
            "unrecognized arguments",
        ),
    ]


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def setup_workspace(root: Path) -> None:
    nodes = root / "specs" / "nodes"
    nodes.mkdir(parents=True)
    write_json(
        nodes / "SG-SPEC-0001.yaml",
        {
            "id": "SG-SPEC-0001",
            "kind": "spec",
            "title": "Pending node",
            "status": "specified",
            "maturity": 0.3,
            "refines": ["SG-SPEC-0002"],
            "gate_state": "review_pending",
            "proposed_status": "linked",
            "acceptance": [f"Criterion {number}" for number in range(9)],
        },
    )
    write_json(
        nodes / "SG-SPEC-0002.yaml",
        {
            "id": "SG-SPEC-0002",
            "kind": "spec",
            "title": "Ordinary node",
            "status": "specified",
            "maturity": 0.3,
        },
    )
    tools = root / "tools"
    tools.mkdir()
    for registry in (
        "proposal_work_claims",
        "proposal_runtime_registry",
        "proposal_promotion_registry",
    ):
        write_json(tools / f"{registry}.json", [])
    write_json(
        root / "request.json",
        {
            "artifact_kind": "operator_request_packet",
            "schema_version": 1,
            "user_intent": {
                "source_kind": "chat_instruction",
                "source_summary": "Inspect one node.",
            },
            "operator_request": {"target_spec_id": "SG-SPEC-0002", "run_mode": "targeted_refine"},
        },
    )


def snapshot(root: Path) -> dict[Path, bytes | None]:
    return {
        path.relative_to(root): path.read_bytes() if path.is_file() else None
        for path in root.rglob("*")
    }


def run_case(case: Case, root: Path) -> str | None:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
    result = subprocess.run(
        [sys.executable, "-B", str(WORKER), str(CLI), "--dry-run", *case.flags],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    output = result.stdout if case.status == 0 else result.stderr
    other_stream = result.stderr if case.status == 0 else result.stdout
    if result.returncode == case.status and case.output_fragment in output and not other_stream:
        return None
    diagnostic = result.stderr.strip().splitlines()
    excerpt = diagnostic[-1] if diagnostic else result.stdout[:220]
    flags = " ".join(("--dry-run", *case.flags))
    return (
        f"{flags}\n"
        f"  expected exit {case.status} and {case.output_fragment!r}\n"
        f"  observed exit {result.returncode}: {excerpt}"
    )


def test_supervisor_dry_run_matrix(tmp_path):
    root = tmp_path.resolve() / "workspace"
    setup_workspace(root)
    before = snapshot(root)
    matrix = cases(CLI)
    with ThreadPoolExecutor(max_workers=4) as workers:
        failures = [
            failure for failure in workers.map(lambda case: run_case(case, root), matrix) if failure
        ]
    unchanged = snapshot(root) == before
    assert unchanged and not failures, (
        f"{len(failures)} of {len(matrix)} dry-run cases failed, workspace unchanged={unchanged}\n"
        + "\n".join(failures)
    )
    print(f"{len(matrix)} Supervisor dry-run CLI cases passed with unchanged workspace.")
