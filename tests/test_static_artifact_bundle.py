from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture()
def bundle_module() -> object:
    module_path = Path(__file__).resolve().parents[1] / "tools" / "build_static_artifact_bundle.py"
    tools_path = str(module_path.parent)
    if tools_path not in sys.path:
        sys.path.insert(0, tools_path)
    spec = importlib.util.spec_from_file_location("test_static_artifact_bundle_module", module_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_workspace_initialization(repo: Path, workspace_id: str = "example") -> None:
    write_json(
        repo
        / "runs"
        / workspace_id
        / "platform_product_workspace_initialization_execution_report.json",
        {"workspace": {"workspace_id": workspace_id}},
    )


def test_bundle_publishes_source_bound_native_scenarios(bundle_module, tmp_path):
    repo = make_repo(tmp_path / "repo")
    nodes = repo / "specs/nodes"
    node_path = nodes / "tray.yaml"
    node_path.write_bytes(
        b"id: EXAMPLE-SPEC-0001\r\nkind: spec\r\nspecification:\r\n"
        b"  bdd_scenarios:\r\n"
        b"  - id: TRAY-02\r\n    scenario: Open the tray\r\n"
        b"    steps: [Given a tray, When it opens, When it opens]\r\n"
        b"  - id: TRAY-01\r\n    steps: [Then the tray is visible]\r\n"
    )
    # The bundle derives sidecars; input files cannot replace them or opt in.
    write_json(nodes / "tray.scenarios.json", {"unused": "authored sidecar"})
    write_json(nodes / "unbound.scenarios.json", {"unused": "without a node"})
    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=tmp_path / "public",
        require_verified_agent_passports=False,
    )
    published = result.output_dir / "specs/nodes/tray.yaml"
    node_sha256 = hashlib.sha256(published.read_bytes()).hexdigest()
    relative = "specs/nodes/tray.scenarios.json"
    raw_sidecar = (result.output_dir / relative).read_bytes()
    assert json.loads(raw_sidecar) == {
        "node_id": "EXAMPLE-SPEC-0001",
        "node_sha256": node_sha256,
        "scenario_projection": {
            "schema_version": "spec_node_scenarios/v1",
            "state": "present",
            "source": {
                "kind": "specgraph_native",
                "ref": "specification.bdd_scenarios",
                "sha256": node_sha256,
            },
            "native": [
                {
                    "id": "TRAY-02",
                    "scenario": "Open the tray",
                    "steps": ["Given a tray", "When it opens", "When it opens"],
                },
                {"id": "TRAY-01", "steps": ["Then the tray is visible"]},
            ],
        },
    }
    entry = next(item for item in result.manifest["files"] if item["path"] == relative)
    digest = hashlib.sha256(raw_sidecar).hexdigest()
    assert entry == {
        "path": relative,
        "root": "specs",
        "size_bytes": len(raw_sidecar),
        "sha256": digest,
    }
    assert f"{digest}  {relative}" in result.checksums_path.read_text()
    assert not (result.output_dir / "specs/nodes/unbound.scenarios.json").exists()
    assert node_path.read_bytes() != published.read_bytes()  # input CRLF canonicalized by publisher


@pytest.mark.parametrize(
    ("declaration", "state", "code"),
    [
        ("bdd_scenarios: []", "empty", None),
        (
            "bdd_scenarios: [{id: TRAY-01, steps: [When moved]}, {id: TRAY-01}]",
            "invalid",
            "invalid_source",
        ),
        (
            "bdd_scenarios: [{id: TRAY-01, id: TRAY-02, steps: [When moved]}]",
            "invalid",
            "invalid_source",
        ),
        (
            "bdd_scenarios: [{id: TRAY-01, steps: [" + "ж" * (34 * 1024) + "]}]",
            "unavailable",
            "size_limit",
        ),
        (
            "bdd_scenarios: [{id: TRAY-01, steps: ['Given /Users/example/notes']}]",
            "unavailable",
            "source_mismatch",
        ),
        (
            'bdd_scenarios: [{id: TRAY-01, steps: ["Given \\u002fUsers/example/notes"]}]',
            "unavailable",
            "source_mismatch",
        ),
        ("scenarios: []", None, None),
    ],
    ids=["empty", "duplicate-id", "duplicate-key", "utf8-size", "redacted", "escaped", "legacy"],
)
def test_bundle_bounds_scenario_projection(bundle_module, tmp_path, declaration, state, code):
    repo = make_repo(tmp_path / "repo")
    rel = "specs/nodes/tray.yaml"
    (repo / rel).write_text(f"id: EXAMPLE-SPEC-0001\nspecification:\n  {declaration}\n", "utf-8")
    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=tmp_path / "public",
        require_verified_agent_passports=False,
    )
    sidecar = result.output_dir / "specs/nodes/tray.scenarios.json"
    if state is None:
        assert not sidecar.exists()
        return
    payload = json.loads(sidecar.read_bytes())
    assert payload["scenario_projection"]["state"] == state
    assert (
        payload["node_sha256"] == hashlib.sha256((result.output_dir / rel).read_bytes()).hexdigest()
    )
    if code:
        assert payload["scenario_projection"] == {
            "schema_version": "spec_node_scenarios/v1",
            "state": state,
            "finding": {"code": code},
        }


def test_product_workspace_bundle_does_not_republish_bootstrap_scenarios(bundle_module, tmp_path):
    repo = make_repo(tmp_path / "repo")
    (repo / "specs/nodes/tray.yaml").write_text("id: TRAY\nspecification: {bdd_scenarios: []}\n")
    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=tmp_path / "product",
        workspace_id="example",
        decision_specs_root=Path("specs"),
        require_verified_agent_passports=False,
    )
    assert not (result.output_dir / "specs/nodes/tray.scenarios.json").exists()


def test_workspace_bundle_publishes_decision_projection_and_manifest(
    bundle_module: object, tmp_path: Path
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_workspace_initialization(repo)
    fixture_specs = Path(__file__).parent / "fixtures" / "product_workspace_decisions" / "specs"
    shutil.copytree(fixture_specs, repo / "specs", dirs_exist_ok=True)
    first_path = repo / "specs" / "nodes" / "decision-alpha.yaml"
    write_json(repo / "runs/example/product_workspace_decisions.json", {"workspace_id": "stale"})

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "workspace",
        workspace_bootstrap_run_dir=Path("runs/example"),
        decision_specs_root=Path("specs"),
        require_verified_agent_passports=False,
    )

    relative = "runs/product_workspace_decisions.json"
    assert not (result.output_dir / "runs/example/product_workspace_decisions.json").exists()
    artifact_path = result.output_dir / relative
    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    assert artifact["artifact_kind"] == "specgraph_product_workspace_decision_index"
    assert artifact["contract_ref"] == "specgraph.product-workspace-decisions.v0.1"
    assert artifact["workspace_id"] == "example"
    assert artifact["summary"] == {"decision_count": 2}
    decisions = artifact["decisions"]
    assert [item["source_ref"] for item in decisions] == [
        "specs/nested/decision-zed.yaml",
        "specs/nodes/decision-alpha.yaml",
    ]
    first = next(item for item in decisions if item["key"] == "decision.alpha")
    assert first["id"] == "01JQ4M8N7QAZP6Y4N2M8T5V9KR"
    assert first["key"] == "decision.alpha"
    assert first["provenance"] == {
        "authority": "authored",
        "authored_by": "workspace-owner",
        "sources": [{"doc": "docs/adr/decision.md", "section": "Choice"}],
    }
    assert first["source_sha256"] == hashlib.sha256(first_path.read_bytes()).hexdigest()
    assert str(repo) not in artifact_path.read_text(encoding="utf-8")
    manifest_entry = next(item for item in result.manifest["files"] if item["path"] == relative)
    assert manifest_entry["sha256"] == hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    assert f"{manifest_entry['sha256']}  {relative}" in result.checksums_path.read_text()


def test_workspace_bundle_publishes_empty_decision_index(
    bundle_module: object, tmp_path: Path
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_workspace_initialization(repo)

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "workspace",
        workspace_bootstrap_run_dir=Path("runs/example"),
        decision_specs_root=Path("specs"),
        require_verified_agent_passports=False,
    )

    artifact = json.loads((result.output_dir / "runs/product_workspace_decisions.json").read_text())
    assert artifact["status"] == "ready"
    assert artifact["summary"] == {"decision_count": 0}
    assert artifact["decisions"] == []


def test_workspace_decision_specs_root_selects_only_its_decisions(
    bundle_module: object, tmp_path: Path
) -> None:
    repo = make_repo(tmp_path / "repo")
    workspace_specs = repo / "specs" / "workspaces" / "team-decision-log"
    workspace_specs.mkdir(parents=True)
    shutil.copy(
        Path(__file__).parent
        / "fixtures/product_workspace_decisions/specs/nodes/decision-alpha.yaml",
        workspace_specs / "decision-alpha.yaml",
    )
    other_workspace_specs = repo / "specs" / "workspaces" / "another-workspace"
    other_workspace_specs.mkdir(parents=True)
    shutil.copy(
        Path(__file__).parent
        / "fixtures/product_workspace_decisions/specs/nested/decision-zed.yaml",
        other_workspace_specs / "decision-zed.yaml",
    )

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist/workspace",
        workspace_id="team-decision-log",
        decision_specs_root=Path("specs/workspaces/team-decision-log"),
        require_verified_agent_passports=False,
    )

    artifact = json.loads((result.output_dir / "runs/product_workspace_decisions.json").read_text())
    assert artifact["workspace_id"] == "team-decision-log"
    assert [item["key"] for item in artifact["decisions"]] == ["decision.alpha"]
    assert artifact["decisions"][0]["source_ref"] == (
        "specs/workspaces/team-decision-log/decision-alpha.yaml"
    )


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        ("yaml_date", "2026-09-23"),
        ("null_sources", None),
        ("url_path", "https://example.com/tmp/design"),
        ("crlf", "preserved"),
    ],
)
def test_public_projection_handles_yaml_dates_null_sources_urls_and_crlf(
    bundle_module: object,
    tmp_path: Path,
    mutation: str,
    expected: str | None,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_workspace_initialization(repo)
    fixture_specs = Path(__file__).parent / "fixtures" / "product_workspace_decisions" / "specs"
    shutil.copytree(fixture_specs, repo / "specs", dirs_exist_ok=True)
    source_path = repo / "specs/nodes/decision-alpha.yaml"
    text = source_path.read_text(encoding="utf-8")
    if mutation == "yaml_date":
        text = text.replace(
            "    - name: Alternative\n", "    - name: Alternative\n      rejectedOn: 2026-09-23\n"
        )
        source_path.write_text(text, encoding="utf-8")
    elif mutation == "null_sources":
        source_path.write_text(
            text.replace(
                "  sources:\n    - doc: docs/adr/decision.md\n      section: Choice\n",
                "  sources: null\n",
            ),
            encoding="utf-8",
        )
    elif mutation == "url_path":
        source_path.write_text(
            text.replace("Rationale decision.alpha", expected or ""), encoding="utf-8"
        )
    elif mutation == "crlf":
        source_path.write_bytes(source_path.read_bytes().replace(b"\n", b"\r\n"))

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist/workspace",
        workspace_bootstrap_run_dir=Path("runs/example"),
        decision_specs_root=Path("specs"),
        require_verified_agent_passports=False,
    )
    artifact = json.loads((result.output_dir / "runs/product_workspace_decisions.json").read_text())
    decision = next(item for item in artifact["decisions"] if item["key"] == "decision.alpha")
    if mutation == "yaml_date":
        assert decision["alternatives_considered"][0]["rejectedOn"] == expected
    elif mutation == "null_sources":
        assert "sources" not in decision["provenance"]
    elif mutation == "url_path":
        assert decision["rationale"] == expected
        assert (result.output_dir / decision["source_ref"]).read_text(encoding="utf-8").find(
            expected or ""
        ) >= 0
    elif mutation == "crlf":
        emitted = (result.output_dir / decision["source_ref"]).read_bytes()
        assert b"\r\n" in emitted and b"\n" not in emitted.replace(b"\r\n", b"")
        assert decision["source_sha256"] == hashlib.sha256(emitted).hexdigest()


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("malformed", "invalid canonical Decision"),
        ("wrong_api_version", "apiVersion must be specgraph.io/v0alpha1"),
        ("wrong_kind", "kind must be Node"),
        ("duplicate_id", "duplicate Decision id"),
        ("duplicate_key", "duplicate Decision key"),
        ("unsafe_source", "safe repository-relative"),
        ("local_path_assignment_tmp", "requires local-path redaction"),
        ("local_path_assignment_users", "requires local-path redaction"),
        ("approval_field", "must not contain adoption or approval"),
    ],
)
def test_workspace_bundle_rejects_invalid_decision_index_without_partial_output(
    bundle_module: object, tmp_path: Path, mutation: str, message: str
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_workspace_initialization(repo)
    fixture_specs = Path(__file__).parent / "fixtures" / "product_workspace_decisions" / "specs"
    shutil.copytree(fixture_specs, repo / "specs", dirs_exist_ok=True)
    first_path = repo / "specs" / "nodes" / "decision-alpha.yaml"
    second_path = repo / "specs" / "nested" / "decision-zed.yaml"
    import yaml

    first = yaml.safe_load(first_path.read_text())
    second = yaml.safe_load(second_path.read_text())
    if mutation == "malformed":
        first_path.write_text(
            "apiVersion: specgraph.io/v0alpha1\nkind: Node\nmetadata:\n  type: decision\n"
        )
    elif mutation in {"wrong_api_version", "wrong_kind"}:
        if mutation == "wrong_api_version":
            first["apiVersion"] = "specgraph.io/v1"
        else:
            first["kind"] = "Specification"
        first_path.write_text(yaml.safe_dump(first, sort_keys=False))
    elif mutation == "unsafe_source":
        first["provenance"]["sources"][0]["doc"] = "../../private.md"
        first_path.write_text(yaml.safe_dump(first, sort_keys=False))
    elif mutation in {"local_path_assignment_tmp", "local_path_assignment_users"}:
        local_path = "/tmp/private" if mutation.endswith("tmp") else "/Users/alice/project"
        prefix = "config=" if mutation.endswith("tmp") else "cwd="
        first["spec"]["rationale"] = f"{prefix}{local_path}"
        first_path.write_text(yaml.safe_dump(first, sort_keys=False))
    elif mutation in {"duplicate_id", "duplicate_key"}:
        if mutation == "duplicate_id":
            second["metadata"]["id"] = first["metadata"]["id"]
        else:
            second["metadata"]["key"] = first["metadata"]["key"]
        second_path.write_text(yaml.safe_dump(second, sort_keys=False))
    elif mutation == "approval_field":
        first["lifecycle"]["approval_state"] = "approved"
        first_path.write_text(yaml.safe_dump(first, sort_keys=False))
    output = repo / "dist" / "workspace"

    with pytest.raises(bundle_module.PublishBundleError, match=message):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=output,
            workspace_bootstrap_run_dir=Path("runs/example"),
            decision_specs_root=Path("specs"),
            require_verified_agent_passports=False,
        )

    assert not output.exists()


def test_workspace_bootstrap_alias_uses_scoped_initialization_report(
    bundle_module: object, tmp_path: Path
) -> None:
    repo = make_repo(tmp_path / "repo")
    surface = "platform_product_workspace_initialization_execution_report.json"
    write_json(repo / "runs" / surface, {"workspace": {"workspace_id": "foreign"}})
    write_json(
        repo / "runs" / "example" / surface,
        {"workspace": {"workspace_id": "example"}},
    )

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "workspace",
        workspace_bootstrap_run_dir=Path("runs/example"),
        decision_specs_root=Path("specs"),
        require_verified_agent_passports=False,
    )

    bootstrap = json.loads((result.output_dir / "runs" / surface).read_text())
    assert bootstrap["workspace"]["workspace_id"] == "example"
    assert [entry["path"] for entry in result.manifest["files"]].count(f"runs/{surface}") == 1


def test_workspace_bundle_uses_only_selected_run_directory(
    bundle_module: object, tmp_path: Path
) -> None:
    repo = make_repo(tmp_path / "repo")
    surface = "platform_product_workspace_initialization_execution_report.json"
    write_json(repo / "runs" / surface, {"workspace": {"workspace_id": "foreign"}})
    write_json(repo / "runs" / "root-only-product.json", {"candidate_id": "foreign"})
    write_json(repo / "runs" / "example" / surface, {"workspace": {"workspace_id": "example"}})
    write_json(repo / "runs" / "example" / "candidate.json", {"candidate_id": "example"})

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "workspace",
        workspace_bootstrap_run_dir=Path("runs/example"),
        decision_specs_root=Path("specs"),
        require_verified_agent_passports=False,
    )

    assert json.loads((result.output_dir / "runs" / "candidate.json").read_text()) == {
        "candidate_id": "example"
    }
    assert not (result.output_dir / "runs" / "root-only-product.json").exists()
    scoped = "runs/example/candidate.json"
    assert json.loads((result.output_dir / scoped).read_text()) == {"candidate_id": "example"}
    entries = {entry["path"]: entry for entry in result.manifest["files"]}
    assert entries[scoped]["sha256"] == entries["runs/candidate.json"]["sha256"]
    assert f"{entries[scoped]['sha256']}  {scoped}" in result.checksums_path.read_text()
    assert not (result.output_dir / "runs/example/root-only-product.json").exists()


def test_workspace_bundle_rejects_mismatched_initialization_identity(
    bundle_module: object, tmp_path: Path
) -> None:
    repo = make_repo(tmp_path / "repo")
    surface = "platform_product_workspace_initialization_execution_report.json"
    write_json(repo / "runs" / "example" / surface, {"workspace": {"workspace_id": "foreign"}})

    with pytest.raises(bundle_module.PublishBundleError, match="workspace_id"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "workspace",
            workspace_bootstrap_run_dir=Path("runs/example"),
            require_verified_agent_passports=False,
        )


def test_workspace_bootstrap_run_dir_must_stay_below_runs(
    bundle_module: object, tmp_path: Path
) -> None:
    repo = make_repo(tmp_path / "repo")

    with pytest.raises(
        bundle_module.PublishBundleError,
        match="must stay below runs",
    ):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "workspace",
            workspace_bootstrap_run_dir=repo / "specs",
        )


def make_repo(root: Path) -> Path:
    specs_dir = root / "specs" / "nodes"
    runs_dir = root / "runs"
    specs_dir.mkdir(parents=True)
    runs_dir.mkdir(parents=True)
    (specs_dir / "SG-SPEC-0001.yaml").write_text(
        "\n".join(
            [
                "id: SG-SPEC-0001",
                "title: Root",
                "kind: spec",
                "status: linked",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    artifacts = {
        "graph_dashboard.json": {"artifact_kind": "graph_dashboard"},
        "graph_backlog_projection.json": {"artifact_kind": "graph_backlog_projection"},
        "graph_next_moves.json": {"artifact_kind": "graph_next_moves"},
        "implementation_work_index.json": {"artifact_kind": "implementation_work_index"},
        "spec_activity_feed.json": {"artifact_kind": "spec_activity_feed"},
        "supervisor_executor_adapter_index.json": {
            "artifact_kind": "supervisor_executor_adapter_index",
            "summary": {"agent_passport_cli_status": "available"},
        },
        "agent_surface_index.json": {"artifact_kind": "agent_surface_index"},
        "known_agent_passport_index.json": {"artifact_kind": "known_agent_passport_index"},
        "agent_passport_verification_report.json": {
            "artifact_kind": "agent_passport_verification_report",
            "summary": {
                "entry_count": 5,
                "valid_count": 5,
                "tool_unavailable_count": 0,
                "agent_passport_cli_status": "available",
            },
        },
        "agent_verification_gap_index.json": {
            "artifact_kind": "agent_verification_gap_index",
            "summary": {
                "verification_tool_unavailable_count": 0,
                "verification_not_attempted_count": 0,
                "agent_passport_cli_status": "available",
            },
        },
        "agent_runtime_enforcement_evidence_index.json": {
            "artifact_kind": "agent_runtime_enforcement_evidence_index"
        },
        "external_consumer_evidence_index.json": {
            "artifact_kind": "external_consumer_evidence_index",
            "entry_count": 5,
            "accepted_count": 5,
        },
        "ontology_semantic_review_surface.json": {
            "artifact_kind": "ontology_semantic_review_surface"
        },
        "ontology_review_dashboard.json": {"artifact_kind": "ontology_review_dashboard"},
        "ontology_decision_import_preview.json": {
            "artifact_kind": "ontology_decision_import_preview"
        },
        "ontology_package_index.json": {
            "artifact_kind": "ontology_package_index",
            "packages": [],
        },
        "ontology_gap_review_workflow.json": {
            "artifact_kind": "ontology_gap_review_workflow",
        },
        "legacy_spec_ontology_backfill_plan.json": {
            "artifact_kind": "legacy_spec_ontology_backfill_plan",
        },
        "ontology_owner_decision_import_v2.json": {
            "artifact_kind": "ontology_owner_decision_import_v2",
        },
        "spec_ontology_binding_index.json": {
            "artifact_kind": "spec_ontology_binding_index",
        },
        "spec_ontology_validation_report.json": {
            "artifact_kind": "spec_ontology_validation_report",
        },
        "specauthor_invocation_artifact.json": {
            "artifact_kind": "specauthor_invocation_artifact",
        },
        "specauthor_invocation_artifact_contract_report.json": {
            "artifact_kind": "specauthor_invocation_artifact_contract_report",
        },
        "specauthor_authoring_flow_report.json": {
            "artifact_kind": "specauthor_authoring_flow_report",
        },
        "candidate_spec_materialization_report.json": {
            "artifact_kind": "candidate_spec_materialization_report",
            "canonical_mutations_allowed": False,
            "tracked_artifacts_written": False,
            "readiness": {"ready": True},
        },
        "idea_to_spec_promotion_gate.json": {
            "artifact_kind": "idea_to_spec_promotion_gate",
            "canonical_mutations_allowed": False,
            "tracked_artifacts_written": False,
            "readiness": {"ready": True},
        },
        "idea_maturity_metrics_report.json": {
            "artifact_kind": "idea_maturity_metrics_report",
            "metric_pack_id": "idea_to_spec_maturity",
            "contract_ref": "specgraph.idea-to-spec.maturity-metrics-report.v0.1",
            "authority_boundary": {
                "may_accept_ontology_terms": False,
                "may_create_branch_or_commit": False,
                "may_execute_prompt_agent": False,
                "may_merge_pull_request": False,
                "may_mutate_canonical_specs": False,
                "may_open_pull_request": False,
                "may_publish_read_model": False,
                "may_write_ontology_package": False,
            },
            "summary": {"status": "partial"},
        },
        "idea_maturity_metrics_validation_report.json": {
            "artifact_kind": "idea_maturity_metrics_validation_report",
            "metric_pack_id": "idea_to_spec_maturity",
            "validator": {"id": "metrics.idea_maturity_metrics.validator.v0.1"},
            "summary": {"status": "ok", "report_count": 1, "valid_count": 1, "invalid_count": 0},
            "authority_boundary": {
                "may_accept_ontology_terms": False,
                "may_create_branch_or_commit": False,
                "may_execute_prompt_agent": False,
                "may_merge_pull_request": False,
                "may_mutate_canonical_specs": False,
                "may_open_pull_request": False,
                "may_publish_read_model": False,
                "may_write_ontology_package": False,
            },
        },
    }
    for name, payload in artifacts.items():
        write_json(runs_dir / name, payload)
    write_json(
        runs_dir / "agent_runtime_enforcement_evidence" / "supervisor-executor-adapter-smoke.json",
        {"artifact_kind": "agent_runtime_enforcement_evidence"},
    )
    write_json(
        runs_dir
        / "agent_runtime_enforcement_evidence"
        / "supervisor-executor-adapter-redacted-local-summary.json",
        {"artifact_kind": "agent_runtime_enforcement_evidence"},
    )
    return root


def write_ready_active_candidate_source(repo: Path) -> None:
    write_json(
        repo / "runs" / "active_idea_to_spec_candidate.json",
        {
            "artifact_kind": "active_idea_to_spec_candidate",
            "candidate": {
                "candidate_id": "team-decision-log",
                "display_name": "Team Decision Log",
                "governance_profile": "product_workspace",
                "public_route": "/team-decision-log",
                "target_repository_role": "product_spec_workspace",
                "workflow_lane": "product_idea_to_spec",
            },
            "contract_ref": "specgraph.idea-to-spec.active-candidate-source.v0.1",
            "readiness": {"ready": True, "review_state": "active_candidate_ready"},
            "schema_version": 1,
            "source_mode": "active_candidate",
            "summary": {
                "candidate_id": "team-decision-log",
                "promotion_path_count": 2,
                "status": "active_candidate_ready",
            },
        },
    )


def write_candidate_approval_decision(repo: Path, bundle_module: object) -> None:
    write_json(
        repo / "runs" / "candidate_approval_decision.json",
        {
            "artifact_kind": "candidate_approval_decision",
            "canonical_mutations_allowed": False,
            "contract_ref": "specgraph.idea-to-spec.candidate-approval-decision.v0.1",
            "decision": {"requested_state": "approved", "state": "approved"},
            "readiness": {"ready": True, "review_state": "promotion_request_approved"},
            "schema_version": 1,
            "source_artifacts": {
                "active_candidate": {
                    "sha256": bundle_module.file_sha256(
                        repo / "runs" / "active_idea_to_spec_candidate.json"
                    ),
                    "source_ref": "runs/active_idea_to_spec_candidate.json",
                },
                "promotion_gate": {
                    "sha256": bundle_module.file_sha256(
                        repo / "runs" / "idea_to_spec_promotion_gate.json"
                    ),
                    "source_ref": "runs/idea_to_spec_promotion_gate.json",
                },
            },
            "tracked_artifacts_written": False,
        },
    )


def test_build_public_bundle_copies_specs_and_runs_with_manifest(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "raw_run.json",
        {"worktree_path": "/Users/egor/Development/GitHub/0AL/SpecGraph/.worktrees/x"},
    )
    write_json(
        repo / "runs" / "custom_public_surface.json",
        {"artifact_kind": "custom_public_surface"},
    )
    write_json(
        repo / "runs" / "idea_event_storming_seed.json",
        {
            "artifact_kind": "idea_event_storming_seed",
            "intent": {"text": "private customer idea"},
        },
    )
    write_json(
        repo / "runs" / "idea_event_storming_seed_custom.json",
        {
            "artifact_kind": "idea_event_storming_seed",
            "intent": {"text": "private custom customer idea"},
        },
    )
    write_json(
        repo / "runs" / "ontology_future_surface.json",
        {"artifact_kind": "ontology_future_surface"},
    )
    write_json(
        repo / "runs" / "ontology_term_binding_gate_report.json",
        {"artifact_kind": "ontology_term_binding_gate_report", "term": "ExamPolicy"},
    )
    write_json(
        repo / "runs" / "local_operator_executor_readiness.json",
        {"artifact_kind": "local_operator_executor_readiness", "local_only": True},
    )
    write_json(
        repo / "runs" / "local_operator_future_probe.json",
        {"artifact_kind": "local_operator_future_probe", "local_only": True},
    )
    write_json(
        repo / "runs" / "local_operator_executor_smoke.json",
        {"artifact_kind": "local_operator_executor_smoke", "local_only": True},
    )
    write_json(
        repo / "runs" / "local_operator_executor_task_smoke.json",
        {"artifact_kind": "local_operator_executor_task_smoke", "local_only": True},
    )
    write_json(
        repo / "runs" / "local_operator_executor_report_contract.json",
        {"artifact_kind": "local_operator_executor_report_contract", "local_only": True},
    )
    write_json(
        repo / "runs" / "local_operator_executor_report.json",
        {"artifact_kind": "local_operator_executor_report", "local_only": True},
    )
    write_json(
        repo / "runs" / "real_idea_smoke" / "local_operator_user_idea_raw_input.json",
        {"artifact_kind": "user_idea_raw_input", "local_only": True, "idea": "private nested idea"},
    )
    write_json(
        repo / "runs" / "real_idea_smoke" / "custom_raw_idea.json",
        {"artifact_kind": "user_idea_raw_input", "local_only": True, "idea": "private custom idea"},
    )
    write_json(
        repo / "runs" / "local_operator_executor_report_review_packet.json",
        {
            "artifact_kind": "local_operator_executor_report_review_packet",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_analysis_report_review_outcome.json",
        {
            "artifact_kind": "local_operator_executor_analysis_report_review_outcome",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_analysis_report_followup_packet.json",
        {
            "artifact_kind": "local_operator_executor_analysis_report_followup_packet",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_analysis_report_followup_decision.json",
        {
            "artifact_kind": "local_operator_executor_analysis_report_followup_decision",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_proposal_draft_request.json",
        {
            "artifact_kind": "local_operator_executor_proposal_draft_request",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_proposal_draft_candidate.json",
        {
            "artifact_kind": "executor_report_proposal_draft_candidate",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_followup_proposal_draft_candidate.json",
        {
            "artifact_kind": "executor_followup_proposal_draft_candidate",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_proposal_promotion_packet.json",
        {
            "artifact_kind": "proposal_draft_candidate_promotion_packet",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_proposal_materialization_report.json",
        {
            "artifact_kind": "proposal_source_draft_materialization_report",
            "local_only": True,
        },
    )
    write_json(
        repo / "runs" / "local_operator_executor_public_proposal_materialization_report.json",
        {
            "artifact_kind": "public_proposal_doc_materialization_report",
            "local_only": True,
        },
    )
    (repo / "runs" / ".DS_Store").write_text("junk", encoding="utf-8")
    (repo / "runs" / ".gitkeep").write_text("", encoding="utf-8")

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
    )

    assert (result.output_dir / "specs" / "nodes" / "SG-SPEC-0001.yaml").is_file()
    assert not (result.output_dir / "runs" / "product_workspace_decisions.json").exists()
    assert (result.output_dir / "runs" / "graph_dashboard.json").is_file()
    assert (result.output_dir / "runs" / "custom_public_surface.json").is_file()
    assert (result.output_dir / "runs" / "ontology_future_surface.json").is_file()
    assert not (result.output_dir / "runs" / "idea_event_storming_seed.json").exists()
    assert not (result.output_dir / "runs" / "idea_event_storming_seed_custom.json").exists()
    assert not (result.output_dir / "runs" / "ontology_term_binding_gate_report.json").exists()
    assert not (result.output_dir / "runs" / "local_operator_executor_readiness.json").exists()
    assert not (result.output_dir / "runs" / "local_operator_future_probe.json").exists()
    assert not (result.output_dir / "runs" / "local_operator_executor_smoke.json").exists()
    assert not (result.output_dir / "runs" / "local_operator_executor_task_smoke.json").exists()
    assert not (
        result.output_dir / "runs" / "local_operator_executor_report_contract.json"
    ).exists()
    assert not (result.output_dir / "runs" / "local_operator_executor_report.json").exists()
    assert not (
        result.output_dir / "runs" / "real_idea_smoke" / "local_operator_user_idea_raw_input.json"
    ).exists()
    assert not (result.output_dir / "runs" / "real_idea_smoke" / "custom_raw_idea.json").exists()
    assert not (
        result.output_dir / "runs" / "local_operator_executor_report_review_packet.json"
    ).exists()
    assert not (
        result.output_dir / "runs" / "local_operator_executor_analysis_report_review_outcome.json"
    ).exists()
    assert not (
        result.output_dir / "runs" / "local_operator_executor_analysis_report_followup_packet.json"
    ).exists()
    assert not (
        result.output_dir
        / "runs"
        / "local_operator_executor_analysis_report_followup_decision.json"
    ).exists()
    assert not (
        result.output_dir / "runs" / "local_operator_executor_proposal_draft_request.json"
    ).exists()
    assert not (
        result.output_dir / "runs" / "local_operator_executor_proposal_draft_candidate.json"
    ).exists()
    assert not (
        result.output_dir
        / "runs"
        / "local_operator_executor_followup_proposal_draft_candidate.json"
    ).exists()
    assert not (
        result.output_dir / "runs" / "local_operator_executor_proposal_promotion_packet.json"
    ).exists()
    assert not (
        result.output_dir / "runs" / "local_operator_executor_proposal_materialization_report.json"
    ).exists()
    assert not (
        result.output_dir
        / "runs"
        / "local_operator_executor_public_proposal_materialization_report.json"
    ).exists()
    assert not (result.output_dir / "runs" / ".DS_Store").exists()
    assert not (result.output_dir / "runs" / ".gitkeep").exists()
    assert "$LOCAL_PATH" in (result.output_dir / "runs" / "raw_run.json").read_text(
        encoding="utf-8"
    )
    assert "/Users/egor" not in (result.output_dir / "runs" / "raw_run.json").read_text(
        encoding="utf-8"
    )
    checksums_text = result.checksums_path.read_text(encoding="utf-8")
    assert "runs/idea_event_storming_seed.json" not in checksums_text
    assert "runs/idea_event_storming_seed_custom.json" not in checksums_text

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["artifact_kind"] == "specgraph_static_artifact_manifest"
    assert manifest["published_roots"] == ["specs", "runs"]
    assert manifest["required_surfaces"]["implementation_work_index.json"] is True
    assert manifest["required_surfaces"]["agent_runtime_enforcement_evidence_index.json"] is True
    assert manifest["required_surfaces"]["external_consumer_evidence_index.json"] is True
    assert manifest["required_surfaces"]["ontology_semantic_review_surface.json"] is True
    assert manifest["required_surfaces"]["ontology_review_dashboard.json"] is True
    assert manifest["required_surfaces"]["ontology_decision_import_preview.json"] is True
    assert manifest["required_surfaces"]["ontology_package_index.json"] is True
    assert manifest["required_surfaces"]["specauthor_invocation_artifact.json"] is True
    assert (
        manifest["required_surfaces"]["specauthor_invocation_artifact_contract_report.json"] is True
    )
    assert manifest["required_surfaces"]["specauthor_authoring_flow_report.json"] is True
    assert manifest["required_surfaces"]["candidate_spec_materialization_report.json"] is True
    assert manifest["required_surfaces"]["idea_to_spec_promotion_gate.json"] is True
    assert manifest["required_surfaces"]["idea_maturity_metrics_report.json"] is True
    assert manifest["required_surfaces"]["idea_maturity_metrics_validation_report.json"] is True
    assert (
        manifest["platform_handoff_surfaces"]["candidate_spec_materialization_report.json"]["path"]
        == "runs/candidate_spec_materialization_report.json"
    )
    assert (
        manifest["platform_handoff_surfaces"]["idea_to_spec_promotion_gate.json"]["present"] is True
    )
    assert (
        manifest["required_surfaces"][
            "agent_runtime_enforcement_evidence/supervisor-executor-adapter-smoke.json"
        ]
        is True
    )
    assert (
        manifest["required_surfaces"][
            "agent_runtime_enforcement_evidence/"
            "supervisor-executor-adapter-redacted-local-summary.json"
        ]
        is True
    )
    assert any(
        file_info["path"] == "runs/implementation_work_index.json"
        for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/custom_public_surface.json" for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/ontology_future_surface.json" for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/specauthor_invocation_artifact.json"
        for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/specauthor_invocation_artifact_contract_report.json"
        for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/idea_maturity_metrics_report.json"
        for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/idea_maturity_metrics_validation_report.json"
        for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/specauthor_authoring_flow_report.json"
        for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/candidate_spec_materialization_report.json"
        for file_info in manifest["files"]
    )
    assert any(
        file_info["path"] == "runs/idea_to_spec_promotion_gate.json"
        for file_info in manifest["files"]
    )
    assert manifest["safety_gate"]["status"] == "passed"
    assert manifest["safety_gate"]["redacted_local_path_occurrences"] == 1
    assert "artifact_manifest.json" in result.checksums_path.read_text(encoding="utf-8")
    assert "runs/implementation_work_index.json" in result.checksums_path.read_text(
        encoding="utf-8"
    )
    assert "runs/custom_public_surface.json" in result.checksums_path.read_text(encoding="utf-8")
    assert "runs/ontology_future_surface.json" in result.checksums_path.read_text(encoding="utf-8")
    assert "runs/ontology_term_binding_gate_report.json" not in result.checksums_path.read_text(
        encoding="utf-8"
    )
    assert "runs/local_operator_executor_readiness.json" not in result.checksums_path.read_text(
        encoding="utf-8"
    )
    assert "runs/local_operator_future_probe.json" not in result.checksums_path.read_text(
        encoding="utf-8"
    )
    assert "runs/local_operator_executor_smoke.json" not in result.checksums_path.read_text(
        encoding="utf-8"
    )
    assert "runs/local_operator_executor_task_smoke.json" not in result.checksums_path.read_text(
        encoding="utf-8"
    )
    assert (
        "runs/local_operator_executor_report_contract.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert "runs/local_operator_executor_report.json" not in result.checksums_path.read_text(
        encoding="utf-8"
    )
    assert (
        "runs/local_operator_executor_report_review_packet.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_analysis_report_review_outcome.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_analysis_report_followup_packet.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_analysis_report_followup_decision.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_proposal_draft_request.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_proposal_draft_candidate.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_followup_proposal_draft_candidate.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_proposal_promotion_packet.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_proposal_materialization_report.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )
    assert (
        "runs/local_operator_executor_public_proposal_materialization_report.json"
        not in result.checksums_path.read_text(encoding="utf-8")
    )


def test_build_public_bundle_skips_symlinked_artifacts(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    outside = tmp_path / "outside-secret.txt"
    outside.write_text("do-not-publish", encoding="utf-8")
    (repo / "runs" / "linked-secret.txt").symlink_to(outside)

    linked_dir_target = tmp_path / "linked-dir-target"
    linked_dir_target.mkdir()
    (linked_dir_target / "nested.json").write_text('{"secret": true}', encoding="utf-8")
    (repo / "runs" / "linked-dir").symlink_to(linked_dir_target, target_is_directory=True)

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
    )

    assert not (result.output_dir / "runs" / "linked-secret.txt").exists()
    assert not (result.output_dir / "runs" / "linked-dir" / "nested.json").exists()
    assert "do-not-publish" not in result.checksums_path.read_text(encoding="utf-8")


def test_build_public_bundle_redacts_linux_absolute_paths(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "linux_paths.json",
        {
            "runner_path": "/home/runner/work/SpecGraph/SpecGraph/runs/x.json",
            "workspace_path": "/github/workspace/runs/y.json",
            "tmp_path": "/tmp/specgraph/z.json",
        },
    )

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
    )

    published = (result.output_dir / "runs" / "linux_paths.json").read_text(encoding="utf-8")
    assert "/home/runner" not in published
    assert "/github/workspace" not in published
    assert "/tmp/specgraph" not in published
    assert published.count("$LOCAL_PATH") == 3


def test_build_public_bundle_preserves_json_escapes_when_redacting_paths(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    specgraph_public = "/Users/egor/Development/GitHub/0AL/SpecGraph/dist/specgraph-public"
    stdout_payload = json.dumps(
        {
            "manifest_path": f"{specgraph_public}/artifact_manifest.json",
            "output_dir": specgraph_public,
            "backslash_path": f"{specgraph_public}/foo\\bar/secret.txt",
        },
        indent=2,
    )
    write_json(
        repo / "runs" / "command_report.json",
        {
            "artifact_kind": "command_report",
            "command_result": {
                "stdout": stdout_payload,
            },
        },
    )

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
    )

    published_path = result.output_dir / "runs" / "command_report.json"
    published = json.loads(published_path.read_text(encoding="utf-8"))
    nested_stdout = json.loads(published["command_result"]["stdout"])
    assert nested_stdout["manifest_path"] == "$LOCAL_PATH"
    assert nested_stdout["output_dir"] == "$LOCAL_PATH"
    assert nested_stdout["backslash_path"] == "$LOCAL_PATH"


def test_build_public_bundle_rejects_malformed_runs_json(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    (repo / "runs" / "broken.json").write_text("{not-json", encoding="utf-8")

    with pytest.raises(bundle_module.PublishBundleError, match="malformed JSON artifact"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_rejects_secret_like_content(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(repo / "runs" / "secret.json", {"api_key": "sk-test"})

    with pytest.raises(bundle_module.PublishBundleError, match="secret-like content"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )

    assert not (repo / "dist" / "specgraph-public").exists()


def test_build_public_bundle_rejects_demo_ontology_fixture_content(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "ontology_review_dashboard.json",
        {"artifact_kind": "ontology_review_dashboard", "term": "ExamPolicy"},
    )

    with pytest.raises(bundle_module.PublishBundleError, match="demo ontology fixture content"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )

    assert not (repo / "dist" / "specgraph-public").exists()


def test_build_public_bundle_rejects_stale_demo_ontology_support_artifact(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "ontology_delta_candidate_review_packet.json",
        {
            "artifact_kind": "ontology_delta_candidate_review_packet",
            "gap_id": "ontology-gap-examcalc",
        },
    )

    with pytest.raises(bundle_module.PublishBundleError, match="demo ontology fixture content"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_publishes_ontology_tombstones(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "ontology_package_index.json",
        {
            "artifact_kind": "retired_public_ontology_artifact",
            "source_mode": "public_tombstone",
            "summary": {"status": "retired_local_only_artifact"},
        },
    )

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
    )

    assert result.manifest["safety_gate"]["status"] == "passed"
    tombstone = result.output_dir / "runs" / "ontology_package_index.json"
    assert tombstone.is_file()
    assert "ExamPolicy" not in tombstone.read_text(encoding="utf-8")
    assert (result.output_dir / "runs" / "ontology_review_dashboard.json").is_file()


def add_current_core_fixture(repo: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    package = Path("ontology/packages/specgraph-core/versions/0.4.0")
    for name in (
        "domain-ontology-package.yaml",
        "generated/ontology.normalized.json",
        "generated/ontology.graph.json",
    ):
        relative = package / name
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, target)


def test_build_public_bundle_publishes_ontology_materialized_ir(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    add_current_core_fixture(repo)
    ir_path = repo / "ontology" / "packages" / "specgraph-core" / "generated"
    write_json(
        ir_path / "ontology.normalized.json",
        {
            "artifact_kind": "ontology_normalized_ir",
            "id": "org.0al.specgraph.core",
            "classes": [{"id": "SpecGraph"}],
            "relations": [],
        },
    )
    write_json(
        repo / "runs" / "ontology_package_index.json",
        {
            "artifact_kind": "ontology_package_index",
            "packages": [
                {
                    "package_id": "org.0al.specgraph.core",
                    "materialized_ir": (
                        "ontology/packages/specgraph-core/generated/ontology.normalized.json"
                    ),
                }
            ],
        },
    )

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
    )

    published_ir = (
        result.output_dir
        / "ontology"
        / "packages"
        / "specgraph-core"
        / "generated"
        / "ontology.normalized.json"
    )
    assert published_ir.is_file()
    assert json.loads(published_ir.read_text(encoding="utf-8"))["id"] == "org.0al.specgraph.core"
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert "ontology" in manifest["published_roots"]
    assert any(
        file_info["path"] == "ontology/packages/specgraph-core/generated/ontology.normalized.json"
        for file_info in manifest["files"]
    )
    assert (
        "ontology/packages/specgraph-core/generated/ontology.normalized.json"
        in result.checksums_path.read_text(encoding="utf-8")
    )


def test_build_public_bundle_publishes_source_bound_core_graph(
    tmp_path: Path, bundle_module: object
) -> None:
    repo = make_repo(tmp_path / "repo")
    add_current_core_fixture(repo)
    folder = repo / "ontology/packages/specgraph-core"
    source = folder / "versions/0.3.0/domain-ontology-package.yaml"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("kind: DomainOntologyPackage\n", encoding="utf-8")
    ir = "ontology/packages/specgraph-core/generated/ontology.normalized.json"
    legacy_graph = "ontology/packages/specgraph-core/generated/ontology.graph.json"
    graph = "ontology/packages/specgraph-core/versions/0.3.0/generated/ontology.graph.json"
    old_source = folder / "domain-ontology-package.yaml"
    old_source.write_text("kind: DomainOntologyPackage\nlegacy: true\n", encoding="utf-8")
    current_ir = (
        "ontology/packages/specgraph-core/versions/0.3.0/generated/ontology.normalized.json"
    )
    identity = {"id": "org.0al.specgraph.core", "namespace": "sgcore", "version": "0.3.0"}
    digest = "sha256:" + bundle_module.file_sha256(source)
    write_json(repo / ir, {"id": "org.0al.specgraph.core", "version": "0.1.0"})
    write_json(
        repo / legacy_graph,
        {
            "schemaVersion": "ontology.diagram-projection/v1",
            "id": "org.0al.specgraph.core",
            "sources": [
                {
                    "id": "org.0al.specgraph.core",
                    "sourceByteDigest": "sha256:" + bundle_module.file_sha256(old_source),
                }
            ],
        },
    )
    write_json(repo / current_ir, {**identity, "sourceDigest": digest})
    write_json(
        repo / graph,
        {
            **identity,
            "schemaVersion": "ontology.diagram-projection/v1",
            "sources": [{**identity, "sourceByteDigest": digest}],
        },
    )
    write_json(
        repo / "runs/ontology_package_index.json",
        {"artifact_kind": "ontology_package_index", "packages": [{"materialized_ir": ir}]},
    )
    result = bundle_module.build_public_bundle(
        repo_root=repo, output_dir=repo / "dist/specgraph-public"
    )
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert (result.output_dir / graph).is_file()
    assert (result.output_dir / legacy_graph).is_file()
    assert (result.output_dir / current_ir).is_file()
    assert any(entry["path"] == graph for entry in manifest["files"])
    assert any(entry["path"] == current_ir for entry in manifest["files"])
    # Selecting the published version must continue to include its diagram.
    package_index = repo / "runs/ontology_package_index.json"
    write_json(
        package_index,
        {"artifact_kind": "ontology_package_index", "packages": [{"materialized_ir": current_ir}]},
    )
    current_only = bundle_module.build_public_bundle(
        repo_root=repo, output_dir=repo / "dist/current-only"
    )
    assert (current_only.output_dir / graph).is_file()
    write_json(
        package_index,
        {"artifact_kind": "ontology_package_index", "packages": [{"materialized_ir": ir}]},
    )
    write_json(repo / current_ir, {**identity, "sourceDigest": "sha256:" + "0" * 64})
    with pytest.raises(bundle_module.PublishBundleError, match="ontology IR does not match"):
        bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/ir-drift")
    write_json(repo / current_ir, {**identity, "sourceDigest": digest})
    source.write_text("kind: DomainOntologyPackage\nchanged: true\n", encoding="utf-8")
    with pytest.raises(bundle_module.PublishBundleError, match="projection does not match"):
        bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/second")


def test_build_public_bundle_includes_source_bound_current_and_historical_core(
    tmp_path, bundle_module
):
    repo = make_repo(tmp_path / "repo")
    root = Path(__file__).resolve().parents[1]
    base = Path("ontology/packages/specgraph-core")
    legacy_ir = base / "generated/ontology.normalized.json"
    write_json(repo / legacy_ir, {"id": "org.0al.specgraph.core", "version": "0.1.0"})
    for version in ("0.3.0", "0.4.0"):
        package = base / "versions" / version
        for name in (
            "domain-ontology-package.yaml",
            "generated/ontology.normalized.json",
            "generated/ontology.graph.json",
        ):
            relative = package / name
            target = repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / relative, target)
    write_json(
        repo / "runs/ontology_package_index.json",
        {
            "artifact_kind": "ontology_package_index",
            "packages": [{"materialized_ir": str(legacy_ir)}],
        },
    )

    result = bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/public")
    for version in ("0.3.0", "0.4.0"):
        for name in ("ontology.normalized.json", "ontology.graph.json"):
            relative = base / "versions" / version / "generated" / name
            assert (result.output_dir / relative).read_bytes() == (root / relative).read_bytes()
            assert any(item["path"] == relative.as_posix() for item in result.manifest["files"])
    graph = json.loads(
        (result.output_dir / base / "versions/0.4.0/generated/ontology.graph.json").read_bytes()
    )
    assert any(item["fqid"] == "sgcore:GraphInvariant" for item in graph["classes"])
    assert not any(item["fqid"] == "sgcore:Invariant" for item in graph["classes"])

    source = repo / base / "versions/0.4.0/domain-ontology-package.yaml"
    original = source.read_bytes()
    source.write_bytes(original + b"\n# changed\n")
    with pytest.raises(bundle_module.PublishBundleError, match="ontology (IR|graph projection)"):
        bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/stale")
    assert not (repo / "dist/stale").exists()
    source.write_bytes(original)
    graph_path = repo / base / "versions/0.4.0/generated/ontology.graph.json"
    original_graph = graph_path.read_bytes()
    graph_path.unlink()
    with pytest.raises(bundle_module.PublishBundleError, match="current ontology graph projection"):
        bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/missing")
    assert not (repo / "dist/missing").exists()
    source.unlink()
    with pytest.raises(bundle_module.PublishBundleError, match="current ontology graph projection"):
        bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/missing-both")
    assert not (repo / "dist/missing-both").exists()
    source.write_bytes(original)
    graph_path.symlink_to(root / base / "versions/0.4.0/generated/ontology.graph.json")
    with pytest.raises(
        bundle_module.PublishBundleError, match="symlinked ontology materialized IR"
    ):
        bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/symlink")
    assert not (repo / "dist/symlink").exists()
    graph_path.unlink()
    graph_path.write_bytes(original_graph)
    (repo / base / "versions/0.4.0/generated/ontology.normalized.json").unlink()
    with pytest.raises(bundle_module.PublishBundleError, match="missing ontology materialized IR"):
        bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/missing-ir")
    assert not (repo / "dist/missing-ir").exists()


def test_build_public_bundle_includes_combined_draft_ontology(tmp_path, bundle_module):
    repo = make_repo(tmp_path / "repo")
    relative = Path("specs/models/review/ontology-overview/generated/ontology.graph.json")
    source = Path(__file__).resolve().parents[1] / relative
    target = repo / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    result = bundle_module.build_public_bundle(repo_root=repo, output_dir=repo / "dist/public")
    published = result.output_dir / relative
    assert published.read_bytes() == source.read_bytes()
    entry = next(item for item in result.manifest["files"] if item["path"] == relative.as_posix())
    assert entry["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()


def test_build_public_bundle_rejects_unsafe_ontology_materialized_ir(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "ontology_package_index.json",
        {
            "artifact_kind": "ontology_package_index",
            "packages": [{"package_id": "org.0al.specgraph.core", "materialized_ir": "../x.json"}],
        },
    )

    with pytest.raises(bundle_module.PublishBundleError, match="unsafe .*materialized_ir"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_rejects_missing_ontology_materialized_ir(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "ontology_package_index.json",
        {
            "artifact_kind": "ontology_package_index",
            "packages": [
                {
                    "package_id": "org.0al.specgraph.core",
                    "materialized_ir": (
                        "ontology/packages/specgraph-core/generated/ontology.normalized.json"
                    ),
                }
            ],
        },
    )

    with pytest.raises(bundle_module.PublishBundleError, match="missing ontology materialized IR"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_rejects_malformed_pre_copied_ontology_materialized_ir(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    ir_path = repo / "specs" / "ontology.normalized.json"
    ir_path.write_text("{not-json", encoding="utf-8")
    write_json(
        repo / "runs" / "ontology_package_index.json",
        {
            "artifact_kind": "ontology_package_index",
            "packages": [
                {
                    "package_id": "org.0al.specgraph.core",
                    "materialized_ir": "specs/ontology.normalized.json",
                }
            ],
        },
    )

    with pytest.raises(bundle_module.PublishBundleError, match="malformed JSON artifact"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_rejects_local_only_ontology_materialized_ir(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "local_operator_executor_report.json",
        {"artifact_kind": "local_operator_executor_report", "local_only": True},
    )
    write_json(
        repo / "runs" / "ontology_package_index.json",
        {
            "artifact_kind": "ontology_package_index",
            "packages": [
                {
                    "package_id": "org.0al.specgraph.core",
                    "materialized_ir": "runs/local_operator_executor_report.json",
                }
            ],
        },
    )

    with pytest.raises(
        bundle_module.PublishBundleError,
        match="local-only ontology materialized IR",
    ):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_requires_core_viewer_surfaces(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    (repo / "runs" / "graph_next_moves.json").unlink()

    with pytest.raises(bundle_module.PublishBundleError, match="missing required run surfaces"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_requires_implementation_work_surface(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    (repo / "runs" / "implementation_work_index.json").unlink()

    with pytest.raises(bundle_module.PublishBundleError, match="implementation_work_index"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_requires_agent_runtime_surface(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    (repo / "runs" / "agent_runtime_enforcement_evidence_index.json").unlink()

    with pytest.raises(
        bundle_module.PublishBundleError,
        match="agent_runtime_enforcement_evidence_index",
    ):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_requires_external_consumer_evidence_surface(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    (repo / "runs" / "external_consumer_evidence_index.json").unlink()

    with pytest.raises(
        bundle_module.PublishBundleError,
        match="external_consumer_evidence_index",
    ):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


@pytest.mark.parametrize(
    "surface_name",
    [
        "ontology_semantic_review_surface.json",
        "ontology_review_dashboard.json",
        "ontology_decision_import_preview.json",
    ],
)
def test_build_public_bundle_requires_ontology_review_surfaces(
    tmp_path: Path,
    bundle_module: object,
    surface_name: str,
) -> None:
    repo = make_repo(tmp_path / "repo")
    (repo / "runs" / surface_name).unlink()

    with pytest.raises(
        bundle_module.PublishBundleError,
        match=surface_name,
    ):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_requires_ontology_package_index(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    (repo / "runs" / "ontology_package_index.json").unlink()

    with pytest.raises(bundle_module.PublishBundleError, match="ontology_package_index"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_requires_agent_passport_cli_available(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "agent_passport_verification_report.json",
        {
            "artifact_kind": "agent_passport_verification_report",
            "summary": {
                "entry_count": 5,
                "valid_count": 0,
                "tool_unavailable_count": 5,
                "agent_passport_cli_status": "missing",
            },
        },
    )

    with pytest.raises(
        bundle_module.PublishBundleError,
        match="agent_passport_verification_report.json.summary.agent_passport_cli_status",
    ):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_requires_all_agent_passports_valid(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "agent_passport_verification_report.json",
        {
            "artifact_kind": "agent_passport_verification_report",
            "summary": {
                "entry_count": 5,
                "valid_count": 4,
                "tool_unavailable_count": 0,
                "agent_passport_cli_status": "available",
            },
        },
    )

    with pytest.raises(bundle_module.PublishBundleError, match="all report-only passport"):
        bundle_module.build_public_bundle(
            repo_root=repo,
            output_dir=repo / "dist" / "specgraph-public",
        )


def test_build_public_bundle_can_opt_out_of_verified_agent_passports_for_local_drafts(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_json(
        repo / "runs" / "agent_passport_verification_report.json",
        {
            "artifact_kind": "agent_passport_verification_report",
            "summary": {
                "entry_count": 5,
                "valid_count": 0,
                "tool_unavailable_count": 5,
                "agent_passport_cli_status": "missing",
            },
        },
    )

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
        require_verified_agent_passports=False,
    )

    assert result.manifest["safety_gate"]["status"] == "passed"


def test_refresh_publish_surfaces_builds_viewer_implementation_and_agent_surfaces(
    tmp_path: Path,
    bundle_module: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_run_make_target(repo_root: Path, target: str) -> None:
        assert repo_root == tmp_path
        calls.append(target)

    monkeypatch.setattr(bundle_module, "run_make_target", fake_run_make_target)

    bundle_module.refresh_publish_surfaces(tmp_path)

    assert calls == [
        "viewer-surfaces",
        "implementation-delta",
        "implementation-work",
        "executor-adapters",
        "agent-passports",
        "agent-runtime-evidence",
        "viewer-surfaces",
        "external-handoffs",
        "external-consumer-evidence",
        "ontology-imports",
        "spec-ontology-bindings",
        "spec-ontology-validation",
        "ontology-gap-review",
        "legacy-spec-ontology-backfill-plan",
        "ontology-imports-public",
        "ontology-owner-decision-import-v2",
        "specauthor-authoring-flow",
        "product-workspace-active-candidate",
        "idea-maturity-metrics",
        "idea-maturity-metrics-validate",
        "candidate-overview",
    ]
    materialization = json.loads(
        (tmp_path / "runs" / "candidate_spec_materialization_report.json").read_text(
            encoding="utf-8"
        )
    )
    promotion_gate = json.loads(
        (tmp_path / "runs" / "idea_to_spec_promotion_gate.json").read_text(encoding="utf-8")
    )
    assert materialization["source_mode"] == "public_placeholder"
    assert materialization["placeholder_reason"] == "no_active_candidate"
    assert materialization["promotion_request"]["paths"] == []
    assert materialization["summary"]["materialized_file_count"] == 0
    assert promotion_gate["source_mode"] == "public_placeholder"
    assert promotion_gate["placeholder_reason"] == "no_active_candidate"
    assert promotion_gate["promotion_request"]["paths"] == []
    assert promotion_gate["summary"]["promotion_path_count"] == 0


def test_refresh_publish_surfaces_preserves_ready_active_candidate_handoff(
    tmp_path: Path,
    bundle_module: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = make_repo(tmp_path)
    write_ready_active_candidate_source(repo)
    materialization_path = repo / "runs" / "candidate_spec_materialization_report.json"
    materialization = json.loads(materialization_path.read_text(encoding="utf-8"))
    materialization["summary"] = {}
    materialization["summary"]["status"] = "real_active_candidate"
    write_json(materialization_path, materialization)
    calls: list[str] = []

    def fake_run_make_target(repo_root: Path, target: str) -> None:
        assert repo_root == repo
        calls.append(target)

    monkeypatch.setattr(bundle_module, "run_make_target", fake_run_make_target)

    bundle_module.refresh_publish_surfaces(repo)

    materialization = json.loads(materialization_path.read_text(encoding="utf-8"))
    assert calls[-1] == "candidate-overview"
    assert "product-workspace-active-candidate" not in calls
    assert calls[-2] == "idea-maturity-metrics-validate"
    assert calls[-3] == "idea-maturity-metrics"
    assert calls[-4] == "specauthor-authoring-flow"
    assert materialization["summary"]["status"] == "real_active_candidate"
    assert "placeholder_reason" not in materialization


def test_refresh_publish_surfaces_rebuilds_ready_candidate_when_requested(
    tmp_path: Path,
    bundle_module: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = make_repo(tmp_path)
    write_ready_active_candidate_source(repo)
    calls: list[str] = []

    def fake_run_make_target(repo_root: Path, target: str) -> None:
        assert repo_root == repo
        calls.append(target)

    monkeypatch.setattr(bundle_module, "run_make_target", fake_run_make_target)
    monkeypatch.setenv("PRODUCT_WORKSPACE_ACTIVE_CANDIDATE_REFRESH", "force")

    bundle_module.refresh_publish_surfaces(repo)

    assert calls[-4:] == [
        "product-workspace-active-candidate",
        "idea-maturity-metrics",
        "idea-maturity-metrics-validate",
        "candidate-overview",
    ]


def test_refresh_publish_surfaces_builds_product_workspace_active_candidate_before_fallback(
    tmp_path: Path,
    bundle_module: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = make_repo(tmp_path)
    calls: list[str] = []

    def fake_run_make_target(repo_root: Path, target: str) -> None:
        assert repo_root == repo
        calls.append(target)
        if target == "product-workspace-active-candidate":
            write_ready_active_candidate_source(repo)

    monkeypatch.setattr(bundle_module, "run_make_target", fake_run_make_target)

    bundle_module.refresh_publish_surfaces(repo)

    active_source = json.loads(
        (repo / "runs" / "active_idea_to_spec_candidate.json").read_text(encoding="utf-8")
    )
    materialization = json.loads(
        (repo / "runs" / "candidate_spec_materialization_report.json").read_text(encoding="utf-8")
    )
    promotion_gate = json.loads(
        (repo / "runs" / "idea_to_spec_promotion_gate.json").read_text(encoding="utf-8")
    )
    assert calls[-4:] == [
        "product-workspace-active-candidate",
        "idea-maturity-metrics",
        "idea-maturity-metrics-validate",
        "candidate-overview",
    ]
    assert active_source["source_mode"] == "active_candidate"
    assert active_source["readiness"]["ready"] is True
    assert "placeholder_reason" not in materialization
    assert "placeholder_reason" not in promotion_gate


def test_build_public_bundle_publishes_ready_active_candidate_source(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_ready_active_candidate_source(repo)

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
        require_verified_agent_passports=False,
    )

    active_source = result.output_dir / "runs" / "active_idea_to_spec_candidate.json"
    assert active_source.is_file()
    assert (
        result.manifest["platform_handoff_surfaces"]["active_idea_to_spec_candidate.json"][
            "present"
        ]
        is True
    )


def test_build_public_bundle_skips_unready_active_candidate_source(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_ready_active_candidate_source(repo)
    active_source_path = repo / "runs" / "active_idea_to_spec_candidate.json"
    active_source = json.loads(active_source_path.read_text(encoding="utf-8"))
    active_source["readiness"]["ready"] = False
    write_json(active_source_path, active_source)

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
        require_verified_agent_passports=False,
    )

    assert not (result.output_dir / "runs" / "active_idea_to_spec_candidate.json").exists()
    assert (
        result.manifest["platform_handoff_surfaces"]["active_idea_to_spec_candidate.json"][
            "present"
        ]
        is False
    )


def test_build_public_bundle_publishes_current_candidate_approval_decision(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_ready_active_candidate_source(repo)
    write_candidate_approval_decision(repo, bundle_module)

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
        require_verified_agent_passports=False,
    )

    assert (result.output_dir / "runs" / "candidate_approval_decision.json").is_file()


def test_build_public_bundle_skips_candidate_approval_without_publishable_active_candidate(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_ready_active_candidate_source(repo)
    write_candidate_approval_decision(repo, bundle_module)
    active_source_path = repo / "runs" / "active_idea_to_spec_candidate.json"
    active_source = json.loads(active_source_path.read_text(encoding="utf-8"))
    active_source["readiness"]["ready"] = False
    write_json(active_source_path, active_source)

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
        require_verified_agent_passports=False,
    )

    assert not (result.output_dir / "runs" / "candidate_approval_decision.json").exists()


def test_build_public_bundle_skips_candidate_approval_with_stale_digest(
    tmp_path: Path,
    bundle_module: object,
) -> None:
    repo = make_repo(tmp_path / "repo")
    write_ready_active_candidate_source(repo)
    write_candidate_approval_decision(repo, bundle_module)
    promotion_gate_path = repo / "runs" / "idea_to_spec_promotion_gate.json"
    promotion_gate = json.loads(promotion_gate_path.read_text(encoding="utf-8"))
    promotion_gate["summary"] = {"status": "regenerated_after_approval"}
    write_json(promotion_gate_path, promotion_gate)

    result = bundle_module.build_public_bundle(
        repo_root=repo,
        output_dir=repo / "dist" / "specgraph-public",
        require_verified_agent_passports=False,
    )

    assert not (result.output_dir / "runs" / "candidate_approval_decision.json").exists()


def test_main_prints_compact_summary(
    tmp_path: Path,
    bundle_module: object,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = make_repo(tmp_path / "repo")

    exit_code = bundle_module.main(
        [
            "--repo-root",
            str(repo),
            "--output-dir",
            str(repo / "dist" / "specgraph-public"),
        ]
    )

    assert exit_code == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["file_count"] >= 6
    assert summary["safety_gate"]["status"] == "passed"


def test_workspace_bundle_make_target_does_not_refresh_root_product_surfaces() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    completed = subprocess.run(
        [
            "make",
            "-n",
            "publish-workspace-bundle",
            "PRODUCT_WORKSPACE_PUBLICATION_RUN_DIR=runs/idea-alpha",
            (
                "PRODUCT_WORKSPACE_PUBLICATION_OUTPUT_DIR="
                "dist/specgraph-public/workspaces/idea-alpha"
            ),
        ],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )

    assert '--workspace-bootstrap-run-dir "runs/idea-alpha"' in completed.stdout
    assert '--output-dir "dist/specgraph-public/workspaces/idea-alpha"' in completed.stdout
    assert "--refresh-publish-surfaces" not in completed.stdout


def test_repaired_handoff_maturity_inputs_follow_workspace_output_scope() -> None:
    makefile = (Path(__file__).resolve().parents[1] / "Makefile").read_text(encoding="utf-8")
    target = makefile.split(".PHONY: product-workspace-repaired-promotion-handoff", 1)[1].split(
        "\n.PHONY: metrics-delivery", 1
    )[0]

    for variable, filename in (
        ("IDEA_MATURITY_METRICS_APPROVAL_INTENT", "idea_to_spec_candidate_approval_intents.json"),
        (
            "IDEA_MATURITY_METRICS_REPAIR_RERUN_EXECUTION",
            "platform_product_repair_rerun_execution_report.json",
        ),
        (
            "IDEA_MATURITY_METRICS_REPAIR_RERUN_PUBLICATION",
            "platform_product_repair_rerun_publication_report.json",
        ),
        ("IDEA_MATURITY_METRICS_CANDIDATE_APPROVAL_DECISION", "candidate_approval_decision.json"),
        ("IDEA_MATURITY_METRICS_PROMOTION_REQUEST", "graph_repository_promotion_request.json"),
        (
            "IDEA_MATURITY_METRICS_REVIEW_STATUS",
            "product_candidate_promotion_review_status_report.json",
        ),
        (
            "IDEA_MATURITY_METRICS_READ_MODEL_PUBLICATION",
            "product_candidate_promotion_read_model_publication_report.json",
        ),
    ):
        assert f"$(call product_workspace_repaired_maturity_output,{variable},{filename})" in target
