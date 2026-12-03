from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path, PurePosixPath

from decision_nodes import (
    DecisionDocumentError,
    index_decisions,
    parse_decision_document,
)
from spec_node_scenarios import (
    SIDECAR_SUFFIX,
    encode_sidecar,
    native_scenario_sidecar,
    withhold_scenario_content,
)
from spec_yaml import load_yaml_text

DEFAULT_OUTPUT_DIR = Path("dist/specgraph-public")
PUBLISHED_ROOTS = ("specs", "runs")
REQUIRED_RUN_SURFACES = (
    "graph_dashboard.json",
    "graph_backlog_projection.json",
    "graph_next_moves.json",
    "implementation_work_index.json",
    "spec_activity_feed.json",
    "supervisor_executor_adapter_index.json",
    "agent_surface_index.json",
    "known_agent_passport_index.json",
    "agent_passport_verification_report.json",
    "agent_verification_gap_index.json",
    "agent_runtime_enforcement_evidence_index.json",
    "agent_runtime_enforcement_evidence/supervisor-executor-adapter-smoke.json",
    "agent_runtime_enforcement_evidence/supervisor-executor-adapter-redacted-local-summary.json",
    "external_consumer_evidence_index.json",
    "ontology_semantic_review_surface.json",
    "ontology_review_dashboard.json",
    "ontology_decision_import_preview.json",
    "ontology_package_index.json",
    "ontology_gap_review_workflow.json",
    "legacy_spec_ontology_backfill_plan.json",
    "ontology_owner_decision_import_v2.json",
    "spec_ontology_binding_index.json",
    "spec_ontology_validation_report.json",
    "specauthor_invocation_artifact.json",
    "specauthor_invocation_artifact_contract_report.json",
    "specauthor_authoring_flow_report.json",
    "candidate_spec_materialization_report.json",
    "idea_to_spec_promotion_gate.json",
    "idea_maturity_metrics_report.json",
    "idea_maturity_metrics_validation_report.json",
)
PLATFORM_HANDOFF_RUN_SURFACES = (
    "candidate_spec_materialization_report.json",
    "idea_to_spec_promotion_gate.json",
)
ACTIVE_IDEA_TO_SPEC_CANDIDATE_SURFACE = "active_idea_to_spec_candidate.json"
CANDIDATE_APPROVAL_DECISION_SURFACE = "candidate_approval_decision.json"
WORKSPACE_INITIALIZATION_EXECUTION_SURFACE = (
    "platform_product_workspace_initialization_execution_report.json"
)
WORKSPACE_REQUIRED_RUN_SURFACES = (WORKSPACE_INITIALIZATION_EXECUTION_SURFACE,)
PRODUCT_WORKSPACE_ACTIVE_CANDIDATE_REFRESH_ENV = "PRODUCT_WORKSPACE_ACTIVE_CANDIDATE_REFRESH"
PLATFORM_HANDOFF_PLACEHOLDER_REASON = "no_active_candidate"
PLATFORM_HANDOFF_MATERIALIZATION_CONTRACT_REF = (
    "specgraph.idea-to-spec.candidate-spec-materialization.v0.1"
)
PLATFORM_HANDOFF_PROMOTION_GATE_CONTRACT_REF = "specgraph.idea-to-spec.promotion-gate.v0.1"
ACTIVE_IDEA_TO_SPEC_CANDIDATE_CONTRACT_REF = "specgraph.idea-to-spec.active-candidate-source.v0.1"
CANDIDATE_APPROVAL_DECISION_CONTRACT_REF = "specgraph.idea-to-spec.candidate-approval-decision.v0.1"
PRODUCT_WORKSPACE_DECISIONS_SURFACE = "product_workspace_decisions.json"
PRODUCT_WORKSPACE_DECISIONS_CONTRACT_REF = "specgraph.product-workspace-decisions.v0.1"
LOCAL_ONLY_RUN_SURFACES = {
    "local_operator_executor_readiness.json",
    "local_operator_executor_smoke.json",
    "local_operator_executor_task_smoke.json",
    "local_operator_executor_report_contract.json",
    "local_operator_executor_report.json",
    "local_operator_executor_report_review_packet.json",
    "local_operator_executor_analysis_report_review_outcome.json",
    "local_operator_executor_analysis_report_followup_packet.json",
    "local_operator_executor_analysis_report_followup_decision.json",
    "local_operator_executor_proposal_draft_request.json",
    "local_operator_executor_proposal_draft_candidate.json",
    "local_operator_executor_followup_proposal_draft_candidate.json",
    "local_operator_executor_proposal_promotion_packet.json",
    "local_operator_executor_proposal_materialization_report.json",
    "local_operator_executor_public_proposal_materialization_report.json",
    "ontology_term_binding_gate_report.json",
}
LOCAL_ONLY_RUN_PREFIXES = ("local_operator_", "idea_event_storming_seed")
JUNK_FILENAMES = {".DS_Store", ".gitkeep"}
JUNK_DIRNAMES = {"__pycache__", ".pytest_cache", ".ruff_cache"}
LOCAL_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9._~:/?#\[\]@!$&'()*+,;%-])"
    r"(?P<prefix>(?:/Users/|/home/runner/|/github/workspace/|/private/var/|"
    r"/var/folders/|/tmp/))[^\s\\\"'<>]+"
)
LOCAL_PATH_ESCAPED_BACKSLASH_SUFFIX_RE = re.compile(
    r"(?<=\$LOCAL_PATH)(?:(?:\\\\)+(?!\")[^\s\\\"'<>]+)+"
)
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)(?:^|[^A-Z0-9_])(?:[A-Z0-9_]*_)?API_KEY\s*=\s*[^\s\"']+"),
    re.compile(r"(?i)\"(?:api_key|authorization|password)\"\s*:\s*\"[^\"\n]+\""),
)
ONTOLOGY_PUBLIC_REVIEW_SURFACES = {
    "runs/ontology_semantic_review_surface.json",
    "runs/ontology_review_dashboard.json",
    "runs/ontology_decision_import_preview.json",
}
DEMO_ONTOLOGY_FIXTURE_MARKERS = (
    "examcalc",
    "edu.university.examcalc",
    "ExamPolicy",
    "CASFunction",
    "allows policy",
    "ontology-gap-examcalc",
)


@dataclass
class PublishFile:
    path: str
    root: str
    size_bytes: int
    sha256: str


@dataclass
class BuildResult:
    output_dir: Path
    manifest_path: Path
    checksums_path: Path
    manifest: dict[str, object]
    copied_files: list[PublishFile] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    redacted_local_path_occurrences: int = 0


class PublishBundleError(RuntimeError):
    pass


AGENT_PASSPORT_PUBLISH_SURFACES = (
    "supervisor_executor_adapter_index.json",
    "agent_passport_verification_report.json",
    "agent_verification_gap_index.json",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def repo_git_value(root: Path, *args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    value = completed.stdout.strip()
    return value or None


def should_skip_file(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    if path.name in JUNK_FILENAMES:
        return True
    return any(part in JUNK_DIRNAMES for part in rel.parts)


def has_symlink_component(path: Path, stop_at: Path) -> bool:
    current = path
    while current != stop_at:
        if current.is_symlink():
            return True
        current = current.parent
    return False


def resolve_workspace_bootstrap_run_dir(repo_root: Path, value: Path | None) -> Path | None:
    if value is None:
        return None
    runs_root = (repo_root / "runs").resolve()
    candidate = (repo_root / value).resolve() if not value.is_absolute() else value.resolve()
    if candidate == runs_root or runs_root not in candidate.parents:
        raise PublishBundleError("workspace bootstrap run directory must stay below runs/")
    if not candidate.is_dir() or has_symlink_component(candidate, runs_root):
        raise PublishBundleError("workspace bootstrap run directory is missing or symlinked")
    surface = candidate / WORKSPACE_INITIALIZATION_EXECUTION_SURFACE
    if not surface.is_file() or has_symlink_component(surface, runs_root):
        raise PublishBundleError(
            "workspace bootstrap initialization execution report is missing or symlinked"
        )
    try:
        payload = json.loads(surface.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PublishBundleError(
            "workspace bootstrap initialization execution report is malformed"
        ) from exc
    workspace_payload = payload.get("workspace") if isinstance(payload, dict) else None
    workspace_id = (
        workspace_payload.get("workspace_id") if isinstance(workspace_payload, dict) else None
    )
    if workspace_id != candidate.name:
        raise PublishBundleError(
            "workspace bootstrap initialization execution report workspace_id does not "
            "match its run directory"
        )
    return candidate


def _safe_decision_source_ref(value: object, *, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PublishBundleError(f"{label} must be a non-empty repository-relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value or ":" in value:
        raise PublishBundleError(
            f"{label} must be a safe repository-relative POSIX path: {value!r}"
        )
    return path.as_posix()


def _decision_json_value(value: object) -> object:
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _decision_json_value(nested) for key, nested in value.items()}
    if isinstance(value, list):
        return [_decision_json_value(item) for item in value]
    return value


def build_product_workspace_decision_index(
    repo_root: Path,
    workspace_id: str,
    decision_specs_root: Path,
) -> dict[str, object]:
    """Build a public-safe read model from the selected workspace's specs root."""
    selected_root = (
        decision_specs_root
        if decision_specs_root.is_absolute()
        else repo_root / decision_specs_root
    )
    specs_root = Path(os.path.abspath(selected_root))
    published_specs_root = Path(os.path.abspath(repo_root / "specs"))
    if specs_root != published_specs_root and published_specs_root not in specs_root.parents:
        raise PublishBundleError("Decision specs root must stay within the published specs/ tree")
    if (
        published_specs_root.is_symlink()
        or not specs_root.is_dir()
        or has_symlink_component(specs_root, published_specs_root)
    ):
        raise PublishBundleError(
            f"selected workspace Decision specs root is missing or symlinked: {specs_root}"
        )
    records: list[tuple[str, dict[str, object]]] = []
    parsed_nodes = []
    for path in sorted((*specs_root.rglob("*.yaml"), *specs_root.rglob("*.yml"))):
        if (
            has_symlink_component(path, specs_root)
            or not path.is_file()
            or should_skip_file(path, repo_root)
        ):
            continue
        try:
            source_bytes = path.read_bytes()
            source_text = source_bytes.decode("utf-8")
            raw = load_yaml_text(source_text)
        except Exception as exc:
            raise PublishBundleError(
                f"{path}: unable to inspect YAML for canonical Decisions: {exc}"
            ) from exc
        if not isinstance(raw, dict):
            continue
        metadata = raw.get("metadata")
        if not isinstance(metadata, dict) or metadata.get("type") != "decision":
            continue
        if path.relative_to(repo_root).parts[0] not in PUBLISHED_ROOTS:
            raise PublishBundleError(
                f"canonical Decision source is outside published roots: {path}"
            )
        safe_source_text, _ = redact_local_paths(source_text)
        if safe_source_text != source_text:
            raise PublishBundleError(
                f"canonical Decision source requires local-path redaction and cannot be indexed "
                f"without changing its source digest: {path.relative_to(repo_root).as_posix()}"
            )
        source_ref = _safe_decision_source_ref(
            path.relative_to(repo_root).as_posix(), label="Decision source path"
        )
        try:
            node = parse_decision_document(raw, Path(source_ref))
        except DecisionDocumentError as exc:
            raise PublishBundleError(f"invalid canonical Decision: {exc}") from exc
        provenance_raw = raw.get("provenance", {})
        sources: list[dict[str, str]] | None = None
        if provenance_raw.get("sources") is not None:
            sources = []
            for index, source in enumerate(provenance_raw["sources"], start=1):
                source_doc = _safe_decision_source_ref(
                    source.get("doc") if isinstance(source, dict) else None,
                    label=f"{source_ref}: provenance.sources[{index}].doc",
                )
                projected_source = {"doc": source_doc}
                if "section" in source:
                    projected_source["section"] = source["section"]
                sources.append(projected_source)
        provenance: dict[str, object] = {"authority": node.authority}
        if "authoredBy" in provenance_raw:
            provenance["authored_by"] = provenance_raw["authoredBy"]
        if sources is not None:
            provenance["sources"] = sources
        spec = raw["spec"]
        item: dict[str, object] = {
            "id": node.id,
            "key": node.key,
            "title": node.title,
            "status": node.status,
            "created_at": node.created_at,
            "updated_at": node.updated_at,
            "revision": node.revision,
            "statement": node.statement,
            "rationale": node.rationale,
            "provenance": provenance,
            "source_ref": source_ref,
            "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        }
        if "alternativesConsidered" in spec:
            item["alternatives_considered"] = _decision_json_value(spec["alternativesConsidered"])
        if "lifecycle" in raw:
            if contains_adoption_or_approval_field(raw["lifecycle"]):
                raise PublishBundleError(
                    f"{source_ref}: lifecycle must not contain adoption or approval fields"
                )
            item["lifecycle"] = _decision_json_value(raw["lifecycle"])
        records.append((source_ref, item))
        parsed_nodes.append(node)
    try:
        index_decisions(parsed_nodes)
    except Exception as exc:
        raise PublishBundleError(f"canonical Decision index is ambiguous: {exc}") from exc
    decisions = [item for _, item in sorted(records, key=lambda entry: entry[0])]
    artifact = {
        "artifact_kind": "specgraph_product_workspace_decision_index",
        "schema_version": 1,
        "contract_ref": PRODUCT_WORKSPACE_DECISIONS_CONTRACT_REF,
        "workspace_id": workspace_id,
        "status": "ready",
        "summary": {"decision_count": len(decisions)},
        "decisions": decisions,
    }
    artifact_text = json.dumps(artifact, indent=2, sort_keys=True) + "\n"
    safe_artifact_text, artifact_redactions = redact_local_paths(artifact_text)
    if artifact_redactions:
        raise PublishBundleError(
            "canonical Decision projection requires local-path redaction; refusing to publish "
            "a projection that diverges from its source"
        )
    findings = detect_secret_like_content(
        PurePosixPath("runs", PRODUCT_WORKSPACE_DECISIONS_SURFACE), safe_artifact_text
    )
    findings.extend(
        detect_demo_ontology_fixture_content(
            PurePosixPath("runs", PRODUCT_WORKSPACE_DECISIONS_SURFACE), safe_artifact_text
        )
    )
    if findings:
        raise PublishBundleError("; ".join(sorted(set(findings))))
    return artifact


def contains_adoption_or_approval_field(value: object) -> bool:
    if isinstance(value, dict):
        for key, nested in value.items():
            normalized = str(key).replace("_", "").replace("-", "").lower()
            if "adopt" in normalized or "approv" in normalized:
                return True
            if contains_adoption_or_approval_field(nested):
                return True
    elif isinstance(value, list):
        return any(contains_adoption_or_approval_field(item) for item in value)
    return False


def iter_publish_sources(
    repo_root: Path,
    *,
    workspace_bootstrap_run_dir: Path | None = None,
) -> Iterable[tuple[str, Path, PurePosixPath]]:
    selected_run_dir = workspace_bootstrap_run_dir or (repo_root / "runs")
    active_candidate_ready = is_publishable_active_candidate_source(repo_root, selected_run_dir)
    approval_ready = is_publishable_candidate_approval_decision(repo_root, selected_run_dir)
    for root_name in PUBLISHED_ROOTS:
        source_root = selected_run_dir if root_name == "runs" else repo_root / root_name
        if not source_root.exists():
            continue
        for path in sorted(source_root.rglob("*")):
            if (
                has_symlink_component(path, source_root)
                or not path.is_file()
                or should_skip_file(path, repo_root)
            ):
                continue
            rel = PurePosixPath(root_name, path.relative_to(source_root).as_posix())
            if root_name == "specs" and path.name.endswith(SIDECAR_SUFFIX):
                # Sidecars are derived from the published bytes in this build.
                continue
            if root_name == "runs":
                run_rel = rel.relative_to("runs").as_posix()
                if is_local_only_run_path(run_rel) or is_local_only_json_artifact(path):
                    continue
                if run_rel == ACTIVE_IDEA_TO_SPEC_CANDIDATE_SURFACE and not active_candidate_ready:
                    continue
                if run_rel == CANDIDATE_APPROVAL_DECISION_SURFACE and not approval_ready:
                    continue
            yield root_name, path, rel


def is_local_only_run_path(run_rel: str) -> bool:
    rel = PurePosixPath(run_rel)
    if rel.name in LOCAL_ONLY_RUN_SURFACES:
        return True
    return any(part.startswith(LOCAL_ONLY_RUN_PREFIXES) for part in rel.parts)


def is_local_only_json_artifact(path: Path) -> bool:
    if path.suffix != ".json":
        return False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return isinstance(payload, dict) and payload.get("local_only") is True


def safe_repo_relative_path(value: object, *, field: str) -> PurePosixPath:
    if not isinstance(value, str) or not value.strip():
        raise PublishBundleError(f"{field} must be a non-empty relative path")
    rel = PurePosixPath(value.strip())
    if rel.is_absolute() or ".." in rel.parts:
        raise PublishBundleError(f"unsafe {field}: {value}")
    if rel.as_posix() in {"", "."}:
        raise PublishBundleError(f"unsafe {field}: {value}")
    return rel


def ontology_materialized_ir_refs(
    repo_root: Path, run_dir: Path | None = None
) -> list[PurePosixPath]:
    package_index_path = (run_dir or repo_root / "runs") / "ontology_package_index.json"
    if not package_index_path.is_file():
        return []
    try:
        package_index = json.loads(package_index_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PublishBundleError(f"malformed ontology package index: {exc}") from exc
    if not isinstance(package_index, dict):
        raise PublishBundleError("malformed ontology package index: expected object")

    packages = package_index.get("packages")
    if packages is None:
        return []
    if not isinstance(packages, list):
        raise PublishBundleError("ontology_package_index.packages must be a list")

    refs: list[PurePosixPath] = []
    for index, package in enumerate(packages):
        if not isinstance(package, dict):
            raise PublishBundleError(f"ontology_package_index.packages[{index}] must be an object")
        raw_ref = package.get("materialized_ir")
        if raw_ref is None:
            continue
        rel = safe_repo_relative_path(
            raw_ref,
            field=f"ontology_package_index.packages[{index}].materialized_ir",
        )
        if rel.suffix != ".json":
            raise PublishBundleError(f"ontology materialized IR must be JSON: {rel.as_posix()}")
        if rel.as_posix() not in {ref.as_posix() for ref in refs}:
            refs.append(rel)
    return refs


CORE_ONTOLOGY_DIR = PurePosixPath("ontology/packages/specgraph-core")
CORE_LEGACY_IR = CORE_ONTOLOGY_DIR / "generated/ontology.normalized.json"
CORE_LEGACY_GRAPH = CORE_ONTOLOGY_DIR / "generated/ontology.graph.json"


def versioned_core_ontology_paths() -> list[
    tuple[str, PurePosixPath, PurePosixPath, PurePosixPath]
]:
    paths = []
    for version in ("0.3.0", "0.4.0"):
        package = CORE_ONTOLOGY_DIR / "versions" / version
        paths.append(
            (
                version,
                package / "domain-ontology-package.yaml",
                package / "generated/ontology.normalized.json",
                package / "generated/ontology.graph.json",
            )
        )
    return paths


def add_core_ontology_graph_refs(repo_root: Path, refs: list[PurePosixPath]) -> bool:
    """Include available diagrams for an indexed core without inventing an index entry."""
    versions = versioned_core_ontology_paths()
    selected = CORE_LEGACY_IR in refs or any(ir in refs for _, _, ir, _ in versions)
    if not selected:
        return False
    pairs = [(CORE_LEGACY_GRAPH, CORE_LEGACY_IR)]
    pairs.extend((graph, ir) for _, _, ir, graph in versions)
    for graph, ir in pairs:
        source = repo_root / graph
        if source.exists() or source.is_symlink():
            for ref in (graph, ir):
                if ref not in refs:
                    refs.append(ref)
    return True


def validate_core_ontology_artifact(
    repo_root: Path, output_dir: Path, rel_path: PurePosixPath, text: str
) -> None:
    """Bind published core projections to the exact source and package version."""
    if rel_path == CORE_LEGACY_GRAPH:
        source = repo_root / CORE_ONTOLOGY_DIR / "domain-ontology-package.yaml"
        if not source.is_file() or has_symlink_component(source, repo_root):
            raise PublishBundleError("ontology graph source is missing or symlinked")
        graph = json.loads(text)
        expected = "sha256:" + file_sha256(source)
        if (
            not isinstance(graph, dict)
            or graph.get("schemaVersion") != "ontology.diagram-projection/v1"
            or graph.get("id") != "org.0al.specgraph.core"
            or not isinstance(graph.get("sources"), list)
            or not any(
                isinstance(item, dict)
                and item.get("id") == graph.get("id")
                and item.get("sourceByteDigest") == expected
                for item in graph["sources"]
            )
        ):
            raise PublishBundleError("ontology graph projection does not match its source")
        return

    for version, source_ref, ir_ref, graph_ref in versioned_core_ontology_paths():
        if rel_path not in (ir_ref, graph_ref):
            continue
        source = repo_root / source_ref
        if not source.is_file() or has_symlink_component(source, repo_root):
            shutil.rmtree(output_dir)
            raise PublishBundleError("published ontology source is missing or symlinked")
        payload = json.loads(text)
        expected = "sha256:" + file_sha256(source)
        same_package = (
            isinstance(payload, dict)
            and payload.get("id") == "org.0al.specgraph.core"
            and payload.get("namespace") == "sgcore"
            and payload.get("version") == version
        )
        if rel_path == graph_ref:
            valid = (
                same_package
                and payload.get("schemaVersion") == "ontology.diagram-projection/v1"
                and isinstance(payload.get("sources"), list)
                and any(
                    isinstance(item, dict)
                    and item.get("id") == payload.get("id")
                    and item.get("version") == payload.get("version")
                    and item.get("sourceByteDigest") == expected
                    for item in payload["sources"]
                )
            )
            if not valid:
                shutil.rmtree(output_dir)
                raise PublishBundleError("ontology graph projection does not match its source")
        elif not same_package or payload.get("sourceDigest") != expected:
            shutil.rmtree(output_dir)
            raise PublishBundleError("published ontology IR does not match its source")
        return


def require_current_core_ontology(refs: list[PurePosixPath], output_dir: Path) -> None:
    _, _, current_ir, current_graph = versioned_core_ontology_paths()[-1]
    if current_ir not in refs or current_graph not in refs:
        shutil.rmtree(output_dir)
        raise PublishBundleError("current ontology graph projection or IR is missing")


def load_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise PublishBundleError(f"unsupported non-utf8 artifact: {path}") from exc


def validate_json_artifact(path: Path, text: str) -> None:
    try:
        json.loads(text)
    except json.JSONDecodeError as exc:
        raise PublishBundleError(f"malformed JSON artifact: {path}: {exc}") from exc


def redact_local_paths(text: str) -> tuple[str, int]:
    redacted, count = LOCAL_PATH_RE.subn("$LOCAL_PATH", text)
    redacted, suffix_count = LOCAL_PATH_ESCAPED_BACKSLASH_SUFFIX_RE.subn("", redacted)
    return redacted, count + suffix_count


def detect_secret_like_content(path: PurePosixPath, text: str) -> list[str]:
    findings: list[str] = []
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            findings.append(f"secret-like content in {path}")
    return findings


def detect_demo_ontology_fixture_content(path: PurePosixPath, text: str) -> list[str]:
    rel = path.as_posix()
    if rel not in ONTOLOGY_PUBLIC_REVIEW_SURFACES and not (
        rel.startswith("runs/ontology") and rel.endswith(".json")
    ):
        return []
    leaked_markers = sorted(marker for marker in DEMO_ONTOLOGY_FIXTURE_MARKERS if marker in text)
    if not leaked_markers:
        return []
    return [f"demo ontology fixture content in {path}: {', '.join(leaked_markers)}"]


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(text, encoding="utf-8")
    tmp_path.replace(path)


def write_bytes_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_bytes(data)
    tmp_path.replace(path)


def write_json_artifact(path: Path, payload: dict[str, object]) -> None:
    write_text_atomic(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_obj:
        for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scenario_sidecar_is_unsafe(relative: PurePosixPath, content: bytes) -> bool:
    rendered = content.decode("utf-8")
    return bool(redact_local_paths(rendered)[1] or detect_secret_like_content(relative, rendered))


def publish_native_scenario_sidecar(
    output_dir: Path, yaml_ref: PurePosixPath, *, source_redacted: bool
) -> PublishFile | None:
    if yaml_ref.parent != PurePosixPath("specs/nodes") or yaml_ref.suffix != ".yaml":
        return None
    sidecar = native_scenario_sidecar(
        (output_dir / yaml_ref).read_bytes(), source_redacted=source_redacted
    )
    if sidecar is None:
        return None

    relative = yaml_ref.with_suffix(SIDECAR_SUFFIX)
    content = encode_sidecar(sidecar)
    # Decoding a YAML scalar can reveal paths or secret-like text that was
    # escaped in the YAML. Apply the publication checks again to the sidecar.
    if scenario_sidecar_is_unsafe(relative, content):
        content = encode_sidecar(withhold_scenario_content(sidecar))
        if scenario_sidecar_is_unsafe(relative, content):
            return None
    write_bytes_atomic(output_dir / relative, content)
    return PublishFile(
        relative.as_posix(), "specs", len(content), hashlib.sha256(content).hexdigest()
    )


def ensure_required_surfaces(
    output_dir: Path,
    required_surfaces: tuple[str, ...] = REQUIRED_RUN_SURFACES,
) -> dict[str, bool]:
    return {surface: (output_dir / "runs" / surface).is_file() for surface in required_surfaces}


def load_published_run_json(output_dir: Path, relative_path: str) -> dict[str, object]:
    path = output_dir / "runs" / relative_path
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PublishBundleError(
            f"missing Agent Passport publish surface: {relative_path}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise PublishBundleError(
            f"malformed Agent Passport publish surface: {relative_path}: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise PublishBundleError(
            f"malformed Agent Passport publish surface: {relative_path}: expected object"
        )
    return data


def load_run_json_if_present(run_dir: Path, relative_path: str) -> dict[str, object] | None:
    path = run_dir / relative_path
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def require_summary_value(
    *,
    summary: dict[str, object],
    field: str,
    expected: object,
    artifact_path: str,
) -> None:
    observed = summary.get(field)
    if observed != expected:
        raise PublishBundleError(
            f"Agent Passport static publish requires {artifact_path}.summary.{field} "
            f"to be {expected!r}; got {observed!r}"
        )


def validate_agent_passport_publish_surfaces(output_dir: Path) -> None:
    artifacts = {
        relative_path: load_published_run_json(output_dir, relative_path)
        for relative_path in AGENT_PASSPORT_PUBLISH_SURFACES
    }
    for relative_path, artifact in artifacts.items():
        summary = artifact.get("summary")
        if not isinstance(summary, dict):
            raise PublishBundleError(
                f"Agent Passport static publish requires {relative_path}.summary to be an object"
            )
        require_summary_value(
            summary=summary,
            field="agent_passport_cli_status",
            expected="available",
            artifact_path=relative_path,
        )

    verification_summary = artifacts["agent_passport_verification_report.json"]["summary"]
    assert isinstance(verification_summary, dict)
    entry_count = verification_summary.get("entry_count")
    valid_count = verification_summary.get("valid_count")
    if not isinstance(entry_count, int) or entry_count <= 0:
        raise PublishBundleError(
            "Agent Passport static publish requires "
            "agent_passport_verification_report.json.summary.entry_count > 0"
        )
    if valid_count != entry_count:
        raise PublishBundleError(
            "Agent Passport static publish requires all report-only passport validations "
            f"to be valid; got valid_count={valid_count!r}, entry_count={entry_count!r}"
        )
    require_summary_value(
        summary=verification_summary,
        field="tool_unavailable_count",
        expected=0,
        artifact_path="agent_passport_verification_report.json",
    )

    gap_summary = artifacts["agent_verification_gap_index.json"]["summary"]
    assert isinstance(gap_summary, dict)
    require_summary_value(
        summary=gap_summary,
        field="verification_tool_unavailable_count",
        expected=0,
        artifact_path="agent_verification_gap_index.json",
    )
    require_summary_value(
        summary=gap_summary,
        field="verification_not_attempted_count",
        expected=0,
        artifact_path="agent_verification_gap_index.json",
    )


def build_manifest(
    *,
    repo_root: Path,
    output_dir: Path,
    copied_files: list[PublishFile],
    warnings: list[str],
    redacted_local_path_occurrences: int,
    run_dir: Path,
    workspace_mode: bool,
) -> dict[str, object]:
    root_summary: dict[str, dict[str, int]] = {
        root: {"file_count": 0, "byte_count": 0} for root in PUBLISHED_ROOTS
    }
    for file_info in copied_files:
        root_info = root_summary.setdefault(file_info.root, {"file_count": 0, "byte_count": 0})
        root_info["file_count"] += 1
        root_info["byte_count"] += file_info.size_bytes

    required_surfaces = ensure_required_surfaces(
        output_dir,
        WORKSPACE_REQUIRED_RUN_SURFACES if workspace_mode else REQUIRED_RUN_SURFACES,
    )
    active_candidate_source = active_candidate_source_manifest_entry(repo_root, run_dir)
    platform_handoff_surfaces = {
        surface: {
            "path": f"runs/{surface}",
            "present": required_surfaces.get(surface) is True,
        }
        for surface in PLATFORM_HANDOFF_RUN_SURFACES
    }
    platform_handoff_surfaces[ACTIVE_IDEA_TO_SPEC_CANDIDATE_SURFACE] = active_candidate_source
    missing_required = [path for path, present in required_surfaces.items() if not present]
    safety_status = "passed" if not missing_required else "failed"
    if missing_required:
        warnings.append("missing required run surfaces: " + ", ".join(missing_required))

    return {
        "artifact_kind": "specgraph_static_artifact_manifest",
        "schema_version": 1,
        "generated_at": utc_now(),
        "git": {
            "sha": repo_git_value(repo_root, "rev-parse", "HEAD"),
            "ref": repo_git_value(repo_root, "rev-parse", "--abbrev-ref", "HEAD"),
        },
        "published_roots": list(root_summary),
        "roots": root_summary,
        "checksums_path": "checksums.sha256",
        "required_surfaces": required_surfaces,
        "platform_handoff_surfaces": platform_handoff_surfaces,
        "safety_gate": {
            "status": safety_status,
            "redacted_local_path_occurrences": redacted_local_path_occurrences,
            "warnings": warnings,
        },
        "files": [file_info.__dict__ for file_info in copied_files],
    }


def write_checksums(output_dir: Path, copied_files: list[PublishFile]) -> Path:
    checksums_path = output_dir / "checksums.sha256"
    lines = [
        f"{file_info.sha256}  {file_info.path}"
        for file_info in sorted(copied_files, key=lambda f: f.path)
    ]
    write_text_atomic(checksums_path, "\n".join(lines) + "\n")
    return checksums_path


def run_make_target(repo_root: Path, target: str) -> None:
    completed = subprocess.run(
        ["make", target],
        cwd=repo_root,
        text=True,
    )
    if completed.returncode != 0:
        raise PublishBundleError(f"make {target} failed")


def platform_handoff_authority_boundary() -> dict[str, bool]:
    return {
        "may_create_branch_or_commit": False,
        "may_execute_prompt_agent": False,
        "may_mark_candidate_graph_accepted": False,
        "may_mutate_candidate_source_artifacts": False,
        "may_mutate_canonical_specs": False,
        "may_open_pull_request": False,
        "may_publish_read_model": False,
        "may_write_ontology_lockfile": False,
        "may_write_ontology_package": False,
    }


def platform_handoff_privacy_boundary() -> dict[str, bool]:
    return {
        "raw_intent_text_published": False,
        "raw_model_output_published": False,
        "raw_prompt_published": False,
    }


def platform_handoff_placeholder_finding() -> dict[str, object]:
    return {
        "finding_id": PLATFORM_HANDOFF_PLACEHOLDER_REASON,
        "severity": "review_required",
        "source": "static_artifact_publish",
        "message": (
            "No active idea-to-spec candidate is configured for public Platform handoff publishing."
        ),
    }


def platform_handoff_placeholder_readiness() -> dict[str, object]:
    return {
        "ready": False,
        "review_state": PLATFORM_HANDOFF_PLACEHOLDER_REASON,
        "blocked_by": [PLATFORM_HANDOFF_PLACEHOLDER_REASON],
        "next_artifact": "run idea-to-spec authoring flow with an active candidate",
    }


def is_publishable_active_candidate_source(repo_root: Path, run_dir: Path | None = None) -> bool:
    selected_run_dir = run_dir or repo_root / "runs"
    active_source = load_run_json_if_present(
        selected_run_dir, ACTIVE_IDEA_TO_SPEC_CANDIDATE_SURFACE
    )
    if not active_source:
        return False
    readiness = active_source.get("readiness")
    if not isinstance(readiness, dict) or readiness.get("ready") is not True:
        return False
    if active_source.get("artifact_kind") != "active_idea_to_spec_candidate":
        return False
    if active_source.get("contract_ref") != ACTIVE_IDEA_TO_SPEC_CANDIDATE_CONTRACT_REF:
        return False
    if active_source.get("source_mode") != "active_candidate":
        return False
    candidate = active_source.get("candidate")
    if not isinstance(candidate, dict):
        return False
    if candidate.get("target_repository_role") != "product_spec_workspace":
        return False
    if candidate.get("governance_profile") != "product_workspace":
        return False
    materialization = load_run_json_if_present(
        selected_run_dir, "candidate_spec_materialization_report.json"
    )
    promotion_gate = load_run_json_if_present(selected_run_dir, "idea_to_spec_promotion_gate.json")
    for artifact in (materialization, promotion_gate):
        if not isinstance(artifact, dict):
            return False
        readiness = artifact.get("readiness")
        if not isinstance(readiness, dict) or readiness.get("ready") is not True:
            return False
        if artifact.get("source_mode") == "public_placeholder" or artifact.get(
            "placeholder_reason"
        ):
            return False
    return True


def run_file_sha256_if_present(run_dir: Path, surface: str) -> str | None:
    path = run_dir / surface
    return file_sha256(path) if path.is_file() else None


def is_publishable_candidate_approval_decision(
    repo_root: Path, run_dir: Path | None = None
) -> bool:
    selected_run_dir = run_dir or repo_root / "runs"
    approval = load_run_json_if_present(selected_run_dir, CANDIDATE_APPROVAL_DECISION_SURFACE)
    if not approval:
        return False
    if not is_publishable_active_candidate_source(repo_root, selected_run_dir):
        return False
    if approval.get("artifact_kind") != "candidate_approval_decision":
        return False
    if approval.get("contract_ref") != CANDIDATE_APPROVAL_DECISION_CONTRACT_REF:
        return False
    if approval.get("canonical_mutations_allowed") is not False:
        return False
    if approval.get("tracked_artifacts_written") is not False:
        return False
    source_artifacts = approval.get("source_artifacts")
    if not isinstance(source_artifacts, dict):
        return False
    expected_surfaces = {
        "active_candidate": ACTIVE_IDEA_TO_SPEC_CANDIDATE_SURFACE,
        "promotion_gate": "idea_to_spec_promotion_gate.json",
    }
    for key, surface in expected_surfaces.items():
        source = source_artifacts.get(key)
        if not isinstance(source, dict):
            return False
        expected_ref = _relative_run_source_ref(repo_root, selected_run_dir, surface)
        if source.get("source_ref") != expected_ref:
            return False
        if source.get("sha256") != run_file_sha256_if_present(selected_run_dir, surface):
            return False
    return True


def should_refresh_product_workspace_active_candidate(repo_root: Path) -> bool:
    refresh_mode = os.environ.get(PRODUCT_WORKSPACE_ACTIVE_CANDIDATE_REFRESH_ENV, "auto")
    if refresh_mode.strip().lower() in {"1", "true", "force", "always"}:
        return True
    return not is_publishable_active_candidate_source(repo_root)


def _relative_run_source_ref(repo_root: Path, run_dir: Path, surface: str) -> str:
    return (run_dir / surface).resolve().relative_to(repo_root.resolve()).as_posix()


def active_candidate_source_manifest_entry(
    repo_root: Path, run_dir: Path | None = None
) -> dict[str, object]:
    selected_run_dir = run_dir or repo_root / "runs"
    active_source = load_run_json_if_present(
        selected_run_dir, ACTIVE_IDEA_TO_SPEC_CANDIDATE_SURFACE
    )
    if not active_source or not is_publishable_active_candidate_source(repo_root, selected_run_dir):
        return {
            "path": f"runs/{ACTIVE_IDEA_TO_SPEC_CANDIDATE_SURFACE}",
            "present": False,
            "source_mode": "not_configured",
            "ready": False,
        }
    candidate = active_source.get("candidate")
    summary = active_source.get("summary")
    return {
        "path": f"runs/{ACTIVE_IDEA_TO_SPEC_CANDIDATE_SURFACE}",
        "present": True,
        "source_mode": "active_candidate",
        "ready": True,
        "candidate": candidate if isinstance(candidate, dict) else {},
        "summary": summary if isinstance(summary, dict) else {},
    }


def build_platform_handoff_placeholder_surfaces(
    *,
    generated_at: str | None = None,
) -> dict[str, dict[str, object]]:
    generated = generated_at or datetime.now(tz=timezone.utc).isoformat()
    readiness = platform_handoff_placeholder_readiness()
    finding = platform_handoff_placeholder_finding()
    materialization = {
        "artifact_kind": "candidate_spec_materialization_report",
        "schema_version": 1,
        "contract_ref": PLATFORM_HANDOFF_MATERIALIZATION_CONTRACT_REF,
        "proposal_id": "0153",
        "source_mode": "public_placeholder",
        "placeholder_reason": PLATFORM_HANDOFF_PLACEHOLDER_REASON,
        "generated_at": generated,
        "canonical_mutations_allowed": False,
        "tracked_artifacts_written": False,
        "materialization_source": PLATFORM_HANDOFF_PLACEHOLDER_REASON,
        "readiness": readiness,
        "authority_boundary": platform_handoff_authority_boundary(),
        "privacy_boundary": platform_handoff_privacy_boundary(),
        "findings": [finding],
        "warnings": [],
        "local_files_written": [],
        "materialized_files": [],
        "promotion_request": {
            "platform_artifact_kind": "platform_graph_repository_promotion_request",
            "path_argument": "--path",
            "paths": [],
        },
        "summary": {
            "status": PLATFORM_HANDOFF_PLACEHOLDER_REASON,
            "candidate_node_count": 0,
            "materialized_file_count": 0,
            "finding_count": 1,
        },
    }
    promotion_gate = {
        "artifact_kind": "idea_to_spec_promotion_gate",
        "schema_version": 1,
        "contract_ref": PLATFORM_HANDOFF_PROMOTION_GATE_CONTRACT_REF,
        "proposal_id": "0154",
        "source_mode": "public_placeholder",
        "placeholder_reason": PLATFORM_HANDOFF_PLACEHOLDER_REASON,
        "generated_at": generated,
        "canonical_mutations_allowed": False,
        "tracked_artifacts_written": False,
        "readiness": readiness,
        "authority_boundary": platform_handoff_authority_boundary(),
        "privacy_boundary": platform_handoff_privacy_boundary(),
        "findings": [finding],
        "warnings": [],
        "metric_snapshot": {},
        "promotion_request": {
            "platform_artifact_kind": "platform_graph_repository_promotion_request",
            "next_command": "platform.py graph-repository promotion-request",
            "path_argument": "--path",
            "paths": [],
        },
        "source_artifacts": {
            "materialization": {
                "artifact_kind": "candidate_spec_materialization_report",
                "contract_ref": PLATFORM_HANDOFF_MATERIALIZATION_CONTRACT_REF,
                "proposal_id": "0153",
                "source_ref": "runs/candidate_spec_materialization_report.json",
                "readiness": readiness,
            }
        },
        "summary": {
            "status": PLATFORM_HANDOFF_PLACEHOLDER_REASON,
            "finding_count": 1,
            "warning_count": 0,
            "promotion_path_count": 0,
            "materialized_file_count": 0,
        },
    }
    return {
        "candidate_spec_materialization_report.json": materialization,
        "idea_to_spec_promotion_gate.json": promotion_gate,
    }


def write_public_platform_handoff_surfaces(repo_root: Path) -> None:
    if is_publishable_active_candidate_source(repo_root):
        return
    runs_dir = repo_root / "runs"
    for name, payload in build_platform_handoff_placeholder_surfaces().items():
        write_json_artifact(runs_dir / name, payload)


def refresh_publish_surfaces(repo_root: Path) -> None:
    run_make_target(repo_root, "viewer-surfaces")
    run_make_target(repo_root, "implementation-delta")
    run_make_target(repo_root, "implementation-work")
    run_make_target(repo_root, "executor-adapters")
    run_make_target(repo_root, "agent-passports")
    run_make_target(repo_root, "agent-runtime-evidence")
    run_make_target(repo_root, "viewer-surfaces")
    run_make_target(repo_root, "external-handoffs")
    run_make_target(repo_root, "external-consumer-evidence")
    run_make_target(repo_root, "ontology-imports")
    run_make_target(repo_root, "spec-ontology-bindings")
    run_make_target(repo_root, "spec-ontology-validation")
    run_make_target(repo_root, "ontology-gap-review")
    run_make_target(repo_root, "legacy-spec-ontology-backfill-plan")
    run_make_target(repo_root, "ontology-imports-public")
    run_make_target(repo_root, "ontology-owner-decision-import-v2")
    run_make_target(repo_root, "specauthor-authoring-flow")
    if should_refresh_product_workspace_active_candidate(repo_root):
        run_make_target(repo_root, "product-workspace-active-candidate")
    run_make_target(repo_root, "idea-maturity-metrics")
    run_make_target(repo_root, "idea-maturity-metrics-validate")
    run_make_target(repo_root, "candidate-overview")
    write_public_platform_handoff_surfaces(repo_root)


def build_public_bundle(
    *,
    repo_root: Path,
    output_dir: Path,
    refresh_surfaces: bool = False,
    strict_required_surfaces: bool = True,
    require_verified_agent_passports: bool = True,
    workspace_bootstrap_run_dir: Path | None = None,
    workspace_id: str | None = None,
    decision_specs_root: Path | None = None,
) -> BuildResult:
    repo_root = repo_root.resolve()
    output_dir = (
        (repo_root / output_dir).resolve() if not output_dir.is_absolute() else output_dir.resolve()
    )
    workspace_bootstrap_run_dir = resolve_workspace_bootstrap_run_dir(
        repo_root, workspace_bootstrap_run_dir
    )

    if refresh_surfaces and workspace_bootstrap_run_dir is not None:
        raise PublishBundleError("workspace bundle cannot refresh root publish surfaces")

    if refresh_surfaces:
        refresh_publish_surfaces(repo_root)

    git_dir = repo_root / ".git"
    if output_dir == repo_root or output_dir == git_dir or git_dir in output_dir.parents:
        raise PublishBundleError(f"unsafe output directory: {output_dir}")

    selected_workspace_id: str | None = None
    if workspace_bootstrap_run_dir is not None:
        report_path = workspace_bootstrap_run_dir / WORKSPACE_INITIALIZATION_EXECUTION_SURFACE
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PublishBundleError(
                "workspace bootstrap initialization execution report is malformed"
            ) from exc
        workspace = report.get("workspace") if isinstance(report, dict) else None
        selected_workspace_id = (
            workspace.get("workspace_id") if isinstance(workspace, dict) else None
        )
        if not isinstance(selected_workspace_id, str) or not selected_workspace_id.strip():
            raise PublishBundleError(
                "workspace bootstrap initialization execution report is missing workspace_id"
            )
    if (
        selected_workspace_id is not None
        and workspace_id is not None
        and workspace_id != selected_workspace_id
    ):
        raise PublishBundleError("explicit workspace_id does not match workspace bootstrap report")
    selected_workspace_id = workspace_id or selected_workspace_id
    if (
        selected_workspace_id is not None
        and re.fullmatch(r"[a-z0-9][a-z0-9-]{1,62}[a-z0-9]", selected_workspace_id) is None
    ):
        raise PublishBundleError("workspace_id must be a safe lowercase workspace slug")
    decision_index: dict[str, object] | None = None
    if selected_workspace_id is not None:
        if decision_specs_root is None:
            raise PublishBundleError(
                "workspace bundle requires an explicit decision_specs_root for workspace scoping"
            )
        decision_index = build_product_workspace_decision_index(
            repo_root, selected_workspace_id, decision_specs_root
        )

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    copied_files: list[PublishFile] = []
    copied_paths: set[str] = set()
    warnings: list[str] = []
    redacted_total = 0
    secret_findings: list[str] = []
    ontology_fixture_findings: list[str] = []

    decision_source_refs = (
        {
            item["source_ref"]
            for item in decision_index["decisions"]
            if isinstance(item, dict) and isinstance(item.get("source_ref"), str)
        }
        if decision_index is not None
        else set()
    )
    for root_name, source_path, rel_path in iter_publish_sources(
        repo_root,
        workspace_bootstrap_run_dir=workspace_bootstrap_run_dir,
    ):
        preserve_source_bytes = rel_path.as_posix() in decision_source_refs
        source_bytes = source_path.read_bytes() if preserve_source_bytes else None
        try:
            text = (
                source_bytes.decode("utf-8") if source_bytes is not None else load_text(source_path)
            )
        except UnicodeDecodeError as exc:
            raise PublishBundleError(f"unsupported non-utf8 artifact: {source_path}") from exc
        if root_name == "runs" and source_path.suffix == ".json":
            validate_json_artifact(source_path, text)

        redacted_text, redaction_count = redact_local_paths(text)
        redacted_total += redaction_count
        secret_findings.extend(detect_secret_like_content(rel_path, redacted_text))
        ontology_fixture_findings.extend(
            detect_demo_ontology_fixture_content(rel_path, redacted_text)
        )

        target_path = output_dir / rel_path.as_posix()
        if preserve_source_bytes:
            if redacted_text != text:
                raise PublishBundleError(
                    f"canonical Decision source changed during publication: {rel_path.as_posix()}"
                )
            assert source_bytes is not None
            write_bytes_atomic(target_path, source_bytes)
        else:
            write_text_atomic(target_path, redacted_text)
        copied_paths.add(rel_path.as_posix())
        copied_files.append(
            PublishFile(
                path=rel_path.as_posix(),
                root=root_name,
                size_bytes=target_path.stat().st_size,
                sha256=file_sha256(target_path),
            )
        )
        if selected_workspace_id is None and root_name == "specs":
            projection = publish_native_scenario_sidecar(
                output_dir, rel_path, source_redacted=bool(redaction_count)
            )
            if projection is not None:
                copied_files.append(projection)
                copied_paths.add(projection.path)

    if workspace_bootstrap_run_dir is not None:
        # Bound consumers resolve logical run refs under the workspace namespace.
        # Keep the flattened legacy aliases, including bootstrap discovery, while
        # publishing identical sanitized bytes and manifest digests at scoped refs.
        for file_info in tuple(copied_files):
            if (
                file_info.root != "runs"
                or file_info.path == f"runs/{PRODUCT_WORKSPACE_DECISIONS_SURFACE}"
            ):
                continue
            suffix = PurePosixPath(file_info.path).relative_to("runs")
            scoped_path = PurePosixPath("runs", selected_workspace_id, suffix).as_posix()
            if scoped_path in copied_paths:
                raise PublishBundleError(f"workspace artifact alias collision: {scoped_path}")
            source_alias = output_dir / file_info.path
            target_path = output_dir / scoped_path
            write_bytes_atomic(target_path, source_alias.read_bytes())
            copied_paths.add(scoped_path)
            copied_files.append(
                PublishFile(
                    path=scoped_path,
                    root="runs",
                    size_bytes=file_info.size_bytes,
                    sha256=file_info.sha256,
                )
            )

    if decision_index is not None:
        decision_index_path = PurePosixPath("runs", PRODUCT_WORKSPACE_DECISIONS_SURFACE)
        target_path = output_dir / decision_index_path.as_posix()
        write_text_atomic(target_path, json.dumps(decision_index, indent=2, sort_keys=True) + "\n")
        copied_paths.add(decision_index_path.as_posix())
        copied_files = [
            file_info
            for file_info in copied_files
            if file_info.path != decision_index_path.as_posix()
        ]
        copied_files.append(
            PublishFile(
                path=decision_index_path.as_posix(),
                root="runs",
                size_bytes=target_path.stat().st_size,
                sha256=file_sha256(target_path),
            )
        )

    ontology_refs = ontology_materialized_ir_refs(repo_root, workspace_bootstrap_run_dir)
    core_selected = add_core_ontology_graph_refs(repo_root, ontology_refs)

    for rel_path in ontology_refs:
        if rel_path.parts and rel_path.parts[0] == "runs":
            run_rel = rel_path.relative_to("runs").as_posix()
            if is_local_only_run_path(run_rel):
                raise PublishBundleError(
                    f"local-only ontology materialized IR is not publishable: {rel_path.as_posix()}"
                )
        source_path = repo_root / rel_path.as_posix()
        if not source_path.is_file():
            shutil.rmtree(output_dir)
            raise PublishBundleError(f"missing ontology materialized IR: {rel_path.as_posix()}")
        if has_symlink_component(source_path, repo_root):
            shutil.rmtree(output_dir)
            raise PublishBundleError(f"symlinked ontology materialized IR: {rel_path.as_posix()}")

        text = load_text(source_path)
        validate_json_artifact(source_path, text)
        validate_core_ontology_artifact(repo_root, output_dir, rel_path, text)
        redacted_text, redaction_count = redact_local_paths(text)
        redacted_total += redaction_count
        secret_findings.extend(detect_secret_like_content(rel_path, redacted_text))
        ontology_fixture_findings.extend(
            detect_demo_ontology_fixture_content(rel_path, redacted_text)
        )

        if rel_path.as_posix() in copied_paths:
            continue

        target_path = output_dir / rel_path.as_posix()
        write_text_atomic(target_path, redacted_text)
        copied_paths.add(rel_path.as_posix())
        copied_files.append(
            PublishFile(
                path=rel_path.as_posix(),
                root=rel_path.parts[0],
                size_bytes=target_path.stat().st_size,
                sha256=file_sha256(target_path),
            )
        )

    if secret_findings:
        shutil.rmtree(output_dir)
        raise PublishBundleError("; ".join(sorted(set(secret_findings))))
    if ontology_fixture_findings:
        shutil.rmtree(output_dir)
        raise PublishBundleError("; ".join(sorted(set(ontology_fixture_findings))))
    if core_selected:
        require_current_core_ontology(ontology_refs, output_dir)

    manifest = build_manifest(
        repo_root=repo_root,
        output_dir=output_dir,
        copied_files=copied_files,
        warnings=warnings,
        redacted_local_path_occurrences=redacted_total,
        run_dir=workspace_bootstrap_run_dir or repo_root / "runs",
        workspace_mode=workspace_bootstrap_run_dir is not None,
    )
    required_surfaces = manifest["required_surfaces"]
    if not isinstance(required_surfaces, dict):
        raise PublishBundleError("internal manifest error: required_surfaces is not an object")
    missing_required = [path for path, present in required_surfaces.items() if not present]
    if strict_required_surfaces and missing_required:
        shutil.rmtree(output_dir)
        raise PublishBundleError("missing required run surfaces: " + ", ".join(missing_required))
    if require_verified_agent_passports and workspace_bootstrap_run_dir is None:
        try:
            validate_agent_passport_publish_surfaces(output_dir)
        except PublishBundleError:
            shutil.rmtree(output_dir)
            raise

    manifest_path = output_dir / "artifact_manifest.json"
    write_text_atomic(manifest_path, json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    copied_files.append(
        PublishFile(
            path="artifact_manifest.json",
            root=".",
            size_bytes=manifest_path.stat().st_size,
            sha256=file_sha256(manifest_path),
        )
    )
    checksums_path = write_checksums(output_dir, copied_files)

    return BuildResult(
        output_dir=output_dir,
        manifest_path=manifest_path,
        checksums_path=checksums_path,
        manifest=manifest,
        copied_files=copied_files,
        warnings=warnings,
        redacted_local_path_occurrences=redacted_total,
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a static HTTP-ready SpecGraph artifact bundle.",
    )
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument(
        "--workspace-bootstrap-run-dir",
        type=Path,
        help=(
            "Publish the selected workspace initialization execution report at the "
            "top-level runs/ bootstrap path while retaining scoped run artifacts."
        ),
    )
    parser.add_argument(
        "--workspace-id",
        help="Explicit product workspace identity for workspace bundle publication.",
    )
    parser.add_argument(
        "--decision-specs-root",
        type=Path,
        help="Selected workspace canonical specs directory, relative to repo root or absolute.",
    )
    parser.add_argument(
        "--refresh-publish-surfaces",
        action="store_true",
        dest="refresh_publish_surfaces",
        help=(
            "Run publish surface refresh targets before collecting specs/ and runs/: "
            "viewer-surfaces, implementation-delta, implementation-work, executor-adapters, "
            "agent-passports, agent-runtime-evidence, viewer-surfaces, external-handoffs, "
            "external-consumer-evidence, ontology-imports, spec-ontology-bindings, "
            "spec-ontology-validation, ontology-gap-review, "
            "legacy-spec-ontology-backfill-plan, ontology-imports-public, "
            "ontology-owner-decision-import-v2, specauthor-authoring-flow, "
            "then public Platform handoff placeholders."
        ),
    )
    parser.add_argument(
        "--refresh-viewer-surfaces",
        action="store_true",
        dest="refresh_publish_surfaces",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--allow-missing-required-surfaces",
        action="store_true",
        help="Build even if core viewer-facing runs artifacts are missing.",
    )
    parser.add_argument(
        "--allow-unverified-agent-passports",
        action="store_true",
        help=(
            "Build even if Agent Passport CLI verification did not run successfully. "
            "Do not use for public static publishing."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        result = build_public_bundle(
            repo_root=args.repo_root,
            output_dir=args.output_dir,
            refresh_surfaces=args.refresh_publish_surfaces,
            strict_required_surfaces=not args.allow_missing_required_surfaces,
            require_verified_agent_passports=not args.allow_unverified_agent_passports,
            workspace_bootstrap_run_dir=args.workspace_bootstrap_run_dir,
            workspace_id=args.workspace_id,
            decision_specs_root=args.decision_specs_root,
        )
    except PublishBundleError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    summary = {
        "output_dir": str(result.output_dir),
        "manifest_path": str(result.manifest_path),
        "checksums_path": str(result.checksums_path),
        "file_count": len(result.copied_files),
        "redacted_local_path_occurrences": result.redacted_local_path_occurrences,
        "safety_gate": result.manifest["safety_gate"],
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
