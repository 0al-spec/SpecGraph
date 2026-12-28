"""Read-only diagnostics for the default native product workspace layout."""

import shutil
import sys
from pathlib import Path

import yaml

from spec_yaml import inspect_yaml, load_yaml_text

from .adoption_checks_spec import SETUP_CHECKS_PASS, AdoptionChecks
from .distribution import project_skill_destination
from .skill_sync import sync_skills


def _check_config(path: Path) -> list[str]:
    if path.is_symlink():
        raise ValueError(f"Unsafe configuration path: {path}")
    try:
        data = load_yaml_text(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError) as error:
        return [f"{path}: {error}"]
    errors = []
    if data.get("artifact_kind") != "specgraph_project_config" or data.get("schema_version") != 1:
        errors.append(f"{path}: expected specgraph_project_config v1")
    if not isinstance(data.get("project_id"), str) or not data["project_id"].strip():
        errors.append(f"{path}: missing project_id")
    workspace = data.get("workspace")
    if not isinstance(workspace, dict) or workspace.get("specs_root") not in ("specs", "specs/"):
        errors.append(f"{path}: doctor supports workspace.specs_root specs/ only")
    return errors


def _check_node(path: Path) -> list[str]:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Unsafe node path: {path}")
    issues = [f"{path}: {issue.message}" for issue in inspect_yaml(path).issues]
    if not issues and load_yaml_text(path.read_text(encoding="utf-8")).get("id") != path.stem:
        issues.append(f"{path}: expected id {path.stem}")
    return issues


def diagnose(project: Path, workspace: Path) -> dict:
    skills = sync_skills(project_skill_destination(project).parent)
    root = workspace.expanduser().resolve()
    issues = _check_config(root / "specgraph.project.yaml")
    nodes = root / "specs" / "nodes"
    if nodes.parent.is_symlink() or nodes.is_symlink():
        raise ValueError(f"Unsafe node directory: {nodes}")
    paths = sorted(nodes.glob("*.yaml"))
    if not paths:
        issues.append(f"{nodes}: no specification YAML files")
    for path in paths:
        issues.extend(_check_node(path))
    statuses = tuple(row["status"] for row in skills["skills"])
    passed = SETUP_CHECKS_PASS.is_satisfied_by(AdoptionChecks(statuses, len(paths), tuple(issues)))
    return {
        "artifact_kind": "specgraph_setup_report",
        "schema_version": 1,
        "status": "passed" if passed else "incomplete",
        "workspace": str(root),
        "environment": {
            "python": sys.version.split()[0],
            "git": shutil.which("git"),
            "node": shutil.which("node"),
            "npm": shutil.which("npm"),
        },
        "skill_preview": skills,
        "node_count": len(paths),
        "issues": issues,
        "skill_preview_command": [
            "specgraph",
            "skill",
            "sync",
            "--project",
            str(project.absolute()),
        ],
        "unchecked": ["supervisor_graph_health", "specspace_rendering", "intent_fidelity"],
    }
