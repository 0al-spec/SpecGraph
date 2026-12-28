"""Installed facade for portable SpecGraph commands."""

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .distribution import DEFAULT_SKILL, SKILL_FILES, install_skill, project_skill_destination
from .skill_sync import sync_skills


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SpecGraph portable SpecDraft tools")
    parser.add_argument("--version", action="version", version=f"specgraph {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("notes", add_help=False, help="Read or update an explicit sketch")
    commands.add_parser("preview", add_help=False, help="Serve a read-only loopback preview")
    commands.add_parser("ontology-viewer", add_help=False, help="Resolve and project an ontology")
    doctor = commands.add_parser(
        "doctor",
        allow_abbrev=False,
        help="Check project skills, workspace config and node YAML without writing",
    )
    doctor.add_argument(
        "--project", type=Path, default=Path.cwd(), help="Product root (default current directory)"
    )
    doctor.add_argument("--workspace", type=Path, help="Knowledge workspace (default product root)")
    skills = commands.add_parser("skill", help="Install or synchronize SpecGraph skills")
    operations = skills.add_subparsers(dest="operation", required=True)
    sync = operations.add_parser("sync", allow_abbrev=False, help="Report drift without writing")
    sync.add_argument("--name", help="Limit synchronization to one skill")
    sync.add_argument(
        "--apply", action="store_true", help="Install missing and update known copies"
    )
    sync.add_argument("--contributors-from", type=Path, help="Matching SpecGraph checkout")
    location = sync.add_mutually_exclusive_group(required=True)
    location.add_argument("--project", type=Path, help="Existing project for bundled skills")
    location.add_argument("--skills-dir", type=Path, help="Explicit contributor skills directory")
    skill = operations.add_parser("install", help="Install a bundled skill")
    skill.add_argument("--name", choices=tuple(SKILL_FILES), default=DEFAULT_SKILL)
    target = skill.add_mutually_exclusive_group(required=True)
    target.add_argument("--destination", type=Path)
    target.add_argument("--project", type=Path, help="Existing project root for .codex/skills")
    args, remaining = parser.parse_known_args(argv)
    if args.command == "notes":
        from conversation_notes_cli import main as notes_main

        return notes_main(remaining)
    if args.command == "preview":
        from specdraft_preview_cli import main as preview_main

        return preview_main(remaining)
    if args.command == "ontology-viewer":
        from ontology_viewer import main as viewer_main

        return viewer_main(remaining)
    if remaining:
        parser.error(f"unrecognized arguments: {' '.join(remaining)}")
    try:
        if args.command == "doctor":
            from .doctor import diagnose

            report = diagnose(args.project, args.workspace or args.project)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return int(report["status"] != "passed")
        if args.operation == "sync":
            if (args.skills_dir is None) != (args.contributors_from is None):
                raise ValueError("Use --project alone or --skills-dir with --contributors-from")
            root = (
                project_skill_destination(args.project).parent
                if args.project is not None
                else args.skills_dir
            )
            result = sync_skills(
                root, name=args.name, checkout=args.contributors_from, apply=args.apply
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return int(
                result["blocked"]
                or any(row["status"] in ("missing", "outdated") for row in result["skills"])
            )
        destination = (
            args.destination
            if args.destination is not None
            else project_skill_destination(args.project, args.name)
        )
        result = install_skill(destination, args.name)
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
