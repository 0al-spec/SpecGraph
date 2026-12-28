"""Initialize a knowledge workspace and install skills in the explicit product root."""

import argparse
import json
import subprocess
from pathlib import Path

from specgraph.distribution import project_skill_destination
from specgraph.skill_sync import sync_skills


def bootstrap(root: Path, workspace: Path, arguments: list[str], env: dict) -> int:
    parser = argparse.ArgumentParser(prog="specgraph-runtime bootstrap", allow_abbrev=False)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--root-intent")
    args = parser.parse_args(arguments)
    product = args.project.expanduser().resolve(strict=True)
    if product == root or root in product.parents:
        raise ValueError("Product must be outside the installed runtime")
    destination = project_skill_destination(product).parent
    retry = [
        str(root / "specgraph-runtime"),
        "--workspace",
        str(workspace),
        "draft",
        "--",
        "skill",
        "sync",
        "--project",
        str(product),
        "--apply",
    ]
    report = {
        "artifact_kind": "specgraph_product_bootstrap",
        "schema_version": 1,
        "project": str(product),
        "workspace": str(workspace),
        "status": "incomplete",
        "initialization": "not_started",
        "agent_discovery": "not_checked",
    }
    try:
        preview = sync_skills(destination)
        if preview["blocked"]:
            report.update(skills=preview, reason="modified_skills")
            return 1
        source = root / "source"
        command = [
            str(root / "venv/bin/python"),
            str(source / "tools/supervisor.py"),
            "--init-product-workspace",
            "--workspace-root",
            str(workspace),
            "--project-id",
            args.project_id,
            "--output-mode",
            "summary",
        ]
        if args.root_intent is not None:
            command.extend(["--root-intent", args.root_intent])
        result = subprocess.run(
            command, cwd=source, env=env, stdout=subprocess.PIPE, text=True, check=False
        )
        report["initialization"] = "failed"
        if result.returncode:
            report.update(reason="initialization_failed", detail=result.stdout)
            return result.returncode
        summary = json.loads(result.stdout)["summary"]
        report["initialization"] = summary
        if (
            summary.get("status") not in ("initialized", "ready")
            or summary.get("project_id") != args.project_id
        ):
            report["reason"] = "unexpected_initialization"
            return 1
        report["retry_skills"] = retry
        report["skills"] = sync_skills(destination, apply=True)
        if report["skills"]["blocked"]:
            report["reason"] = "modified_skills"
            return 1
        report.pop("retry_skills")
        report["status"] = "completed"
        return 0
    except PermissionError as error:
        report.update(reason="permission_denied", detail=str(error))
        return 2
    except (OSError, ValueError, KeyError) as error:
        report.update(reason="bootstrap_error", detail=str(error))
        return 2
    finally:
        print(json.dumps(report, ensure_ascii=False, indent=2))
