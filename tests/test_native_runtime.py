"""Safety and path boundaries of the native runtime installer."""

import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
SPEC = importlib.util.spec_from_file_location(
    "native_runtime", Path(__file__).resolve().parents[1] / "tools" / "native_runtime.py"
)
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)


def test_existing_installation_is_not_overwritten(tmp_path):
    destination = tmp_path / "existing"
    destination.mkdir()
    marker = destination / "data"
    marker.write_text("keep")
    with pytest.raises(ValueError, match="already exists"):
        runtime.install("unused", "a" * 40, destination)
    assert marker.read_text() == "keep"


def test_unsupported_python_fails_before_destination_creation(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(runtime.sys, "version_info", (3, 9, 6))
    target = tmp_path / "runtime"
    assert (
        runtime.main(
            ["install", "--source", ".", "--revision", "a" * 40, "--destination", str(target)]
        )
        == 2
    )
    error = json.loads(capsys.readouterr().err)["error"]
    assert "Python 3.10 or newer" in error
    assert "3.9.6" in error and runtime.sys.executable in error
    assert not target.exists()


def test_archive_rejects_traversal_before_extracting(tmp_path):
    archive = tmp_path / "bad.tar"
    with tarfile.open(archive, "w") as bundle:
        entry = tarfile.TarInfo("../escaped")
        entry.size = 1
        bundle.addfile(entry, io.BytesIO(b"x"))
    destination = tmp_path / "snapshot"
    destination.mkdir()
    with pytest.raises(ValueError, match="Unsupported archive"):
        runtime.extract_snapshot(archive, destination)
    assert not (tmp_path / "escaped").exists()


def test_incomplete_installation_is_not_usable(tmp_path):
    root = tmp_path / "runtime"
    root.mkdir()
    (root / "runtime.json").write_text(json.dumps({"status": "installing"}))
    with pytest.raises(ValueError, match="not ready"):
        runtime.run(root, tmp_path / "workspace", "supervisor", ["--dry-run"])


def test_non_full_sha_rejected_without_creating_destination(tmp_path):
    target = tmp_path / "runtime"
    with pytest.raises(ValueError, match="full lowercase"):
        runtime.install("unused", "deadbeef", target)
    assert not target.exists()


def test_local_git_sources_use_caller_root_and_remote_syntax_stays_unchanged(tmp_path):
    assert runtime.resolve_git_source(".", tmp_path) == str(tmp_path.resolve())
    assert runtime.resolve_git_source("../repository with spaces", tmp_path) == str(
        (tmp_path / "../repository with spaces").resolve()
    )
    for source in (
        "https://github.com/0al-spec/SpecGraph.git",
        "ssh://git@example.com/repository",
        "git@example.com:owner/repository.git",
        "example.com:owner/repository.git",
        "file:///tmp/source.git",
    ):
        assert runtime.resolve_git_source(source, tmp_path) == source


def test_ready_spec_requires_a_complete_versioned_receipt():
    from native_runtime_context import RuntimeReadyFacts
    from native_runtime_ready_spec import RUNTIME_READY_SPEC

    ready = RuntimeReadyFacts("specgraph_native_runtime", "installed", 1, "a" * 40)
    assert RUNTIME_READY_SPEC.is_satisfied_by(ready)
    assert not RUNTIME_READY_SPEC.is_satisfied_by(
        RuntimeReadyFacts(ready.artifact_kind, ready.status, True, ready.source_commit)
    )
    assert not RUNTIME_READY_SPEC.is_satisfied_by(
        RuntimeReadyFacts(ready.artifact_kind, ready.status, 1, "incomplete")
    )


@pytest.mark.parametrize(
    ("operation", "tool"),
    [
        ("next-move", "product_workspace_next_moves.py"),
        ("lint", "spec_yaml_lint.py"),
        ("format", "spec_yaml_format.py"),
        ("ontology-ref-diff", "ontology_ref_diff.py"),
        ("criterion-evidence", "criterion_evidence_lookup.py"),
        ("ontology-context", "project_ontology_context_cli.py"),
        ("ontology-doctor", "ontology_doctor.py"),
        ("ontology-overview", "ontology_overview_cli.py"),
    ],
)
def test_advisory_route_uses_selected_workspace(tmp_path, monkeypatch, operation, tool):
    root = tmp_path / "runtime"
    root.mkdir()
    (root / "runtime.json").write_text(
        json.dumps(
            {
                "artifact_kind": "specgraph_native_runtime",
                "status": "installed",
                "schema_version": 1,
                "source_commit": "a" * 40,
            }
        )
    )
    workspace = tmp_path / "product"
    workspace.mkdir()
    calls = []
    monkeypatch.setattr(
        runtime.subprocess,
        "run",
        lambda command, **kwargs: (
            calls.append((command, kwargs)) or type("Result", (), {"returncode": 1})()
        ),
    )
    monkeypatch.setenv("PYTHONPATH", "untrusted")
    assert runtime.run(root, workspace, operation, ["--help"]) == 1
    command, options = calls[-1]
    assert command[1].endswith(f"tools/{tool}")
    assert command[2:4] == ["--workspace-root", str(workspace)]
    assert options["cwd"] == workspace and "PYTHONPATH" not in options["env"]
    for supplied in (["--workspace-root", "/elsewhere"], ["--workspace-root=/elsewhere"]):
        with pytest.raises(ValueError, match="selected by --workspace"):
            runtime.run(root, workspace, operation, supplied)
    assert runtime.run(root, workspace, "init", ["--project-id", "demo"]) == 1
    assert calls[-1][0][1].endswith("tools/supervisor.py")


def test_ontology_viewer_routes_through_the_installed_cli(monkeypatch, tmp_path):
    root = tmp_path / "runtime"
    root.mkdir()
    (root / "runtime.json").write_text(
        json.dumps(
            {
                "artifact_kind": "specgraph_native_runtime",
                "status": "installed",
                "schema_version": 1,
                "source_commit": "a" * 40,
            }
        )
    )
    workspace = tmp_path / "project"
    workspace.mkdir()
    calls = []

    def run_command(command, *, cwd, env, check):
        calls.append((command, cwd))
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(runtime.subprocess, "run", run_command)
    assert runtime.run(root, workspace, "ontology-viewer", ["package.yaml"]) == 1
    assert calls == [
        (
            [
                str(root / "venv/bin/python"),
                "-I",
                "-m",
                "specgraph",
                "ontology-viewer",
                "package.yaml",
            ],
            workspace,
        )
    ]


@pytest.fixture
def lint_runtime(tmp_path):
    installation = tmp_path / "runtime"
    installation.mkdir()
    source = Path(__file__).resolve().parents[1]
    (installation / "source").symlink_to(source, target_is_directory=True)
    (installation / "venv").symlink_to(Path(sys.prefix), target_is_directory=True)
    (installation / "runtime.json").write_text(
        json.dumps(
            {
                "artifact_kind": "specgraph_native_runtime",
                "status": "installed",
                "schema_version": 1,
                "source_commit": "a" * 40,
            }
        )
    )
    workspace = tmp_path / "project with spaces"
    (workspace / "specs/nodes").mkdir(parents=True)
    (workspace / "docs/drafts").mkdir(parents=True)
    command = [
        sys.executable,
        str(source / "tools" / "native_runtime.py"),
        "run",
        "--installation",
        str(installation),
        "--workspace",
        str(workspace),
        "lint",
        "--",
    ]
    return workspace, command


def test_native_lint_reports_executed_checks_for_each_workspace_file(lint_runtime):
    workspace, command = lint_runtime
    node = workspace / "specs/nodes/PRODUCT-SPEC-0001.yaml"
    source = (
        "id: PRODUCT-SPEC-0001\n"
        "kind: spec\n"
        "created_at: '2026-11-16T06:00:00Z'\n"
        "updated_at: '2026-11-16T06:00:00Z'\n"
        "acceptance:\n"
        "- One criterion.\n"
    )
    node.write_text(source)
    draft = workspace / "docs/drafts/PRODUCT-SPEC-0002.yaml"
    node_arg, draft_arg = (str(path.relative_to(workspace)) for path in (node, draft))

    passed = subprocess.run(
        [*command, node_arg], cwd=workspace.parent, capture_output=True, text=True
    )
    assert passed.returncode == 0, passed.stderr
    report = json.loads(passed.stdout)
    assert report["artifact_kind"] == "specgraph_yaml_lint"
    assert report["schema_version"] == 1
    assert report["status"] == "passed"
    checks = [
        "yaml_mapping_and_unique_keys",
        "evidence_claim_declarations",
        "spec_timestamps",
        "acceptance_shape",
        "acceptance_evidence_shape",
        "scope_shape",
        "canonical_format",
    ]
    assert report["files"] == [{"path": node_arg, "checks_run": checks, "issues": []}]

    draft.write_text("id: one\nid: two\n")
    failed = subprocess.run(
        [*command, node_arg, draft_arg], cwd=workspace.parent, capture_output=True, text=True
    )
    assert failed.returncode == 1, failed.stderr
    report = json.loads(failed.stdout)
    assert report["status"] == "failed"
    assert report["files"] == [
        {"path": node_arg, "checks_run": checks, "issues": []},
        {
            "path": draft_arg,
            "checks_run": ["yaml_mapping_and_unique_keys"],
            "issues": ["duplicate key: 'id'"],
        },
    ]

    draft_source = source.replace("0001", "0002").replace(
        "updated_at: '2026-11-16T06:00:00Z'\n", ""
    )
    draft_source = "# Noncanonical formatting\n" + draft_source
    draft.write_text(draft_source)
    failed = subprocess.run([*command, draft_arg], capture_output=True, text=True)
    assert failed.returncode == 1
    result = json.loads(failed.stdout)["files"][0]
    assert result["checks_run"] == checks
    assert result["issues"] == [
        "updated_at must be a non-empty ISO 8601 timestamp string",
        "file is not canonically formatted",
    ]
    assert draft.read_text() == draft_source
    assert node.read_text() == source
    assert not (workspace / "runs").exists()


def test_native_lint_refuses_unselected_and_escaping_paths(lint_runtime):
    workspace, command = lint_runtime
    external = workspace.parent / "outside.yaml"
    external.write_text("private: value\n")
    (workspace / "specs/nodes/link.yaml").symlink_to(external)
    (workspace / "docs/drafts/linked").symlink_to(workspace.parent, target_is_directory=True)
    for arguments in (
        [],
        [str(external)],
        ["docs/drafts/../../outside.yaml"],
        ["specs/nodes/link.yaml"],
        ["docs/drafts/linked/outside.yaml"],
        ["--workspace-r", str(workspace.parent)],
    ):
        result = subprocess.run([*command, *arguments], capture_output=True, text=True)
        assert result.returncode == 2 and not result.stdout
        assert "error:" in result.stderr


def test_native_format_corrects_lint_and_is_idempotent(lint_runtime):
    import hashlib

    import yaml

    workspace, lint = lint_runtime
    relative = "specs/nodes/PRODUCT-SPEC-0001.yaml"
    path = workspace / relative
    original = (
        b"id: PRODUCT-SPEC-0001\nkind: spec\n"
        b"created_at: '2026-11-23T00:00:00Z'\nupdated_at: '2026-11-23T00:00:00Z'\n"
        b"acceptance: ['Read the current activity.']\n"
    )
    path.write_bytes(original)
    path.chmod(0o640)
    linted = subprocess.run([*lint, relative], capture_output=True, text=True)
    assert linted.returncode == 1
    suggestion = json.loads(linted.stdout)["format_command"]
    assert suggestion == [
        "specgraph-runtime",
        "--workspace",
        str(workspace),
        "format",
        "--",
        relative,
    ]
    command = [*lint[:-2], "format", "--", relative]
    changed = subprocess.run(command, cwd=workspace.parent, capture_output=True, text=True)
    assert changed.returncode == 0, changed.stderr
    canonical = path.read_bytes()
    assert yaml.safe_load(original) == yaml.safe_load(canonical)
    assert original != canonical
    assert path.stat().st_mode & 0o777 == 0o640
    report = json.loads(changed.stdout)
    assert report["artifact_kind"] == "specgraph_yaml_format"
    assert report["status"] == "complete"
    assert report["not_attempted"] == []
    assert report["files"] == [
        {
            "path": relative,
            "status": "changed",
            "before_sha256": hashlib.sha256(original).hexdigest(),
            "after_sha256": hashlib.sha256(canonical).hexdigest(),
        }
    ]
    assert subprocess.run([*lint, relative], capture_output=True).returncode == 0
    unchanged = subprocess.run([*command, relative], capture_output=True, text=True)
    assert unchanged.returncode == 0
    assert json.loads(unchanged.stdout)["files"] == [
        {
            "path": relative,
            "status": "unchanged",
            "before_sha256": hashlib.sha256(canonical).hexdigest(),
            "after_sha256": hashlib.sha256(canonical).hexdigest(),
        }
    ]


def test_native_format_preflights_entire_selection(lint_runtime):
    workspace, lint = lint_runtime
    valid = "specs/nodes/PRODUCT-SPEC-0001.yaml"
    broken = "docs/drafts/PRODUCT-SPEC-0002.yaml"
    source = "kind: spec\nacceptance: ['One criterion.']\n"
    (workspace / valid).write_text(source)
    (workspace / broken).write_text("id: one\nid: two\n")
    command = [*lint[:-2], "format", "--"]
    for invalid in (broken, "specs/nodes/missing.yaml", "../outside.yaml", str(workspace / valid)):
        process = subprocess.run([*command, valid, invalid], capture_output=True, text=True)
        assert process.returncode == 2 and not process.stdout
        assert (workspace / valid).read_text() == source
    (workspace / "specs/nodes/link.yaml").symlink_to(workspace / valid)
    process = subprocess.run([*command, "specs/nodes/link.yaml"], capture_output=True, text=True)
    assert process.returncode == 2 and not process.stdout
    assert (workspace / valid).read_text() == source


def test_native_format_reports_partial_write_failure(lint_runtime, monkeypatch, capsys):
    import spec_yaml_format

    workspace, _ = lint_runtime
    names = [f"specs/nodes/PRODUCT-SPEC-000{i}.yaml" for i in range(1, 4)]
    for name in names:
        (workspace / name).write_text("kind: spec\nacceptance: ['Criterion']\n")
    replace = spec_yaml_format.os.replace

    def fail_second(source, destination):
        if destination.name == "PRODUCT-SPEC-0002.yaml":
            raise OSError("disk write failed")
        replace(source, destination)

    monkeypatch.setattr(spec_yaml_format.os, "replace", fail_second)
    assert spec_yaml_format.main(["--workspace-root", str(workspace), *names]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "failed"
    assert [entry["status"] for entry in report["files"]] == ["changed", "failed"]
    assert report["files"][1]["error"] == "disk write failed"
    assert report["files"][1]["after_sha256"] is None
    assert report["not_attempted"] == [names[2]]
    for name in names[1:]:
        assert (workspace / name).read_text() == "kind: spec\nacceptance: ['Criterion']\n"
    assert sorted(path.name for path in (workspace / "specs/nodes").iterdir()) == [
        Path(name).name for name in names
    ]


def test_ontology_context_launcher_runs_in_external_workspace(tmp_path):
    import subprocess

    root = tmp_path / "runtime"
    root.mkdir()
    (root / "runtime.json").write_text(
        json.dumps(
            {
                "artifact_kind": "specgraph_native_runtime",
                "status": "installed",
                "schema_version": 1,
                "source_commit": "a" * 40,
            }
        )
    )
    source = Path(__file__).resolve().parents[1]
    (root / "source").symlink_to(source, target_is_directory=True)
    interpreter_root = Path(sys.prefix)
    assert (interpreter_root / "bin" / "python").is_file()
    (root / "venv").symlink_to(interpreter_root, target_is_directory=True)
    workspace = tmp_path / "product"
    workspace.mkdir()
    process = subprocess.run(
        [
            sys.executable,
            str(source / "tools" / "native_runtime.py"),
            "run",
            "--installation",
            str(root),
            "--workspace",
            str(workspace),
            "ontology-context",
            "--project-id",
            "demo",
        ],
        capture_output=True,
        text=True,
    )
    assert process.returncode == 1, process.stderr
    assert json.loads(process.stdout)["outcome"] == "unavailable"
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    for target in (foreign, root):
        (target / "specgraph.project.yaml").write_text(
            "artifact_kind: specgraph_project_config\nproject_id: foreign\n"
        )
        for option in ("--workspace-r", f"--workspace-r={target}"):
            forwarded = [option, str(target)] if option == "--workspace-r" else [option]
            attack = subprocess.run(
                [
                    sys.executable,
                    str(source / "tools" / "native_runtime.py"),
                    "run",
                    "--installation",
                    str(root),
                    "--workspace",
                    str(workspace),
                    "ontology-context",
                    *forwarded,
                    "--output",
                    "report.json",
                ],
                capture_output=True,
                text=True,
            )
            assert attack.returncode == 2
            assert not attack.stdout and "unrecognized arguments" in attack.stderr
            assert not (target / "report.json").exists()
            assert not (workspace / "report.json").exists()


@pytest.fixture
def overview_runtime(tmp_path):
    """Copy only the required engine modules; product commands cannot use the checkout."""
    installation = tmp_path / "runtime with spaces"
    tools = installation / "source/tools"
    tools.mkdir(parents=True)
    source = Path(__file__).resolve().parents[1] / "tools"
    for name in (
        "native_runtime.py",
        "native_runtime_context.py",
        "native_runtime_ready_spec.py",
        "ontology_overview_cli.py",
        "ontology_snapshot.py",
    ):
        shutil.copyfile(source / name, tools / name)
    shutil.copytree(
        source / "ontology_overview",
        tools / "ontology_overview",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (installation / "venv").symlink_to(Path(sys.prefix), target_is_directory=True)
    (installation / "runtime.json").write_text(
        json.dumps(
            {
                "artifact_kind": "specgraph_native_runtime",
                "status": "installed",
                "schema_version": 1,
                "source_commit": "a" * 40,
            }
        )
    )
    workspace, caller = tmp_path / "product with spaces", tmp_path / "caller"
    workspace.mkdir()
    caller.mkdir()
    (workspace / "selection.hc").write_text("Selected\n")
    (workspace / "selection.hcs").write_text("Selected:\n")
    # A wrong cwd must not accidentally find usable inputs.
    for directory in (installation, caller):
        (directory / "selection.hc").write_bytes(b"\xff")
    command = [
        sys.executable,
        str(tools / "native_runtime.py"),
        "run",
        "--installation",
        str(installation),
        "--workspace",
        str(workspace),
        "ontology-overview",
        "--",
    ]
    arguments = [
        "--hc",
        "selection.hc",
        "--hcs",
        "selection.hcs",
        "--hypercode",
        str(tmp_path / "missing-hypercode"),
        "--ontologyc",
        str(tmp_path / "missing-ontologyc"),
        "--output-dir",
        "review-output",
    ]
    return installation, workspace, caller, command, arguments


def test_native_overview_forwards_help_and_unavailable_status(overview_runtime):
    installation, workspace, caller, command, arguments = overview_runtime
    help_result = subprocess.run([*command, "--help"], cwd=caller, capture_output=True, text=True)
    assert help_result.returncode == 0
    assert "--hc" in help_result.stdout and "--output-dir" in help_result.stdout
    result = subprocess.run([*command, *arguments], cwd=caller, capture_output=True, text=True)
    assert result.returncode == 1 and not result.stdout
    assert json.loads(result.stderr)["status"] == "unavailable"
    assert not (workspace / "review-output").exists()
    assert not (caller / "review-output").exists()
    assert not (installation / "review-output").exists()


@pytest.mark.parametrize(
    "option", ["--workspace-root", "--workspace-root=", "--workspace-r", "--workspace-r="]
)
def test_native_overview_cannot_forward_a_foreign_workspace(overview_runtime, option):
    installation, workspace, caller, command, arguments = overview_runtime
    override = [option + str(caller)] if option.endswith("=") else [option, str(caller)]
    result = subprocess.run(
        [*command, *arguments, *override], cwd=caller, capture_output=True, text=True
    )
    assert result.returncode == 2 and not result.stdout
    if option.startswith("--workspace-root"):
        assert "selected by --workspace" in json.loads(result.stderr)["error"]
    else:
        assert "unrecognized arguments" in result.stderr
    for directory in (installation, workspace, caller):
        assert not (directory / "review-output").exists()


def test_native_overview_preserves_an_existing_output(overview_runtime):
    _, workspace, caller, command, arguments = overview_runtime
    output = workspace / "review-output"
    output.mkdir()
    marker = output / "context.hc"
    marker.write_bytes(b"Existing\n")
    result = subprocess.run([*command, *arguments], cwd=caller, capture_output=True, text=True)
    assert result.returncode == 2 and not result.stdout
    assert json.loads(result.stderr)["status"] == "invalid"
    assert marker.read_bytes() == b"Existing\n"


@pytest.mark.parametrize("case", ["modified", "failed", "wrong_id", "denied", "unsafe"])
def test_bootstrap_failure_does_not_redirect_skills(tmp_path, monkeypatch, capsys, case):
    import product_skill_bootstrap as adapter

    root = tmp_path / "runtime"
    product = tmp_path / "product with spaces"
    product.mkdir()
    knowledge = product / "knowledge"
    args = ["--project", str(product), "--project-id", "demo"]
    if case == "unsafe":
        with pytest.raises(ValueError, match="outside"):
            root.mkdir()
            adapter.bootstrap(root, knowledge, ["--project", str(root), "--project-id", "demo"], {})
        return
    local = product / ".codex/skills/specgraph-adopt/SKILL.md"
    if case == "modified":
        local.parent.mkdir(parents=True)
        local.write_text("user-owned")
    calls = []

    def initialize(command, **kwargs):
        calls.append(command)
        summary = {"status": "initialized", "project_id": "other" if case == "wrong_id" else "demo"}
        return subprocess.CompletedProcess(
            command, int(case == "failed"), json.dumps({"summary": summary})
        )

    monkeypatch.setattr(adapter.subprocess, "run", initialize)
    if case == "denied":
        real_mkdir = Path.mkdir

        def guard(path, *args, **kwargs):
            if path == product / ".codex" or product / ".codex" in path.parents:
                raise PermissionError("sandbox")
            return real_mkdir(path, *args, **kwargs)

        monkeypatch.setattr(Path, "mkdir", guard)
    assert adapter.bootstrap(root, knowledge, args, {}) == (2 if case == "denied" else 1)
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "incomplete"
    assert report["agent_discovery"] == "not_checked"
    assert not (knowledge / ".codex").exists()
    if case == "modified":
        assert not calls and local.read_text() == "user-owned"
        assert report["reason"] == "modified_skills"
    else:
        assert len(calls) == 1 and not (product / ".codex").exists()
    if case == "denied":
        assert report["reason"] == "permission_denied"
        assert report["retry_skills"] == [
            str(root / "specgraph-runtime"),
            "--workspace",
            str(knowledge),
            "draft",
            "--",
            "skill",
            "sync",
            "--project",
            str(product),
            "--apply",
        ]
    else:
        assert "retry_skills" not in report
