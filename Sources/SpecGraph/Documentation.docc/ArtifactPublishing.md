# Artifact Publishing

SpecGraph publishes technical and product-facing surfaces through separate
channels.

## GitHub Pages

GitHub Pages owns the technical surface:

- the repository root technical entrypoint;
- DocC documentation under `documentation/specgraph/`;
- a mixed-case `documentation/SpecGraph/` compatibility redirect for old links;
- future generated technical artifacts that belong next to documentation.

The root page is intentionally not the product landing page.

Stable SpecGraph releases use a tag of the form `vMAJOR.MINOR.PATCH`, matching
the product version reported by `specgraph --version` at the release commit.
The DocC job checks this before building. The native installer continues to
take the tag's resolved commit SHA. Schema and ontology versions are independent.

DocC builds and GitHub Pages publication run only for stable GitHub releases
(`release: released`), including promotion from prerelease. PRs and ordinary
pushes retain the lightweight `make docc-sync` check in Python CI. Drafts and
prereleases do not replace the stable site. The checkout uses the release event's
exact SHA; published `release-source.txt` records its tag and revision without
claiming runtime attestation. The artifact chain is local to the release run.

Release publications share `github-pages` concurrency with
`cancel-in-progress: true`. The environment permits ordinary version tags via a
tag policy `*`, alongside its existing `main` branch policy. The first release must include the new workflow.
Retry failures through Actions **Re-run jobs** for that release, rather than
publishing a moving unreleased branch. The prior site stays until a successful
release deployment. The full operating instructions are in
`docs/static_artifact_publish.md`.

## Static Host

The specgraph.tech static host owns product-facing landing content and generated
public artifact bundles. Static-host uploads must remain non-destructive so
separate jobs do not delete each other's files.

Product workspace bundles name their canonical Decision source root explicitly
with `--decision-specs-root`. The publisher scans only that selected directory
inside `specs/`, so a Decision assigned to one workspace is not repeated in an
unrelated workspace index. Contract
`specgraph.product-workspace-decisions.v0.1` preserves the canonical ID and key
separately, source provenance, a repository-relative source ref, and the source
SHA-256. The artifact is included in the workspace manifest and checksums. Empty
workspaces publish an empty ready index, while malformed or ambiguous Decisions
fail bundle construction. Lifecycle status and provenance authority describe
the source node and do not imply adoption or approval. The artifact provides a
Decision projection and does not replace the general canonical graph.

The bootstrap bundle includes `*.scenarios.json` for flat spec nodes with
explicit native `specification.bdd_scenarios`. The manifest and checksums
index each sidecar, which pins the exact published YAML by SHA-256.

`make publish-bundle` is the canonical build command for the public artifact
bundle. It refreshes product-facing surfaces before packaging `specs/` and
public-safe `runs/`, including the Agent Passport producer artifacts consumed
by SpecSpace: executor adapter index, agent surface index, known passport
index, verification report, verification gap index, runtime evidence index, and
runtime evidence detail artifacts. It also refreshes the compiler-backed
Ontology package, binding, gap, compatibility-diff, governance, and
adapter-smoke artifacts consumed by SpecSpace.

The bundle manifest and safety gate must fail closed when required public
surfaces are missing, so a successful static-host deploy means HTTP consumers
can discover the same product-facing surfaces through `artifact_manifest.json`
that local operators see in `runs/`.

Public static publishing also requires successful report-only Agent Passport
CLI validation. The publish workflow downloads the latest
`0al-spec/agent-passport` Linux release into runner temp storage, verifies the
release checksum, and adds the binary to `PATH` before building the bundle. The
CLI is not committed or copied into the static bundle, and generated JSON must
not persist the runner-local binary path.

The public bundle also includes
`runs/external_consumer_evidence_index.json` so downstream consumer evidence
accepted by SpecGraph is HTTP-readable alongside the handoff and Agent surface
producer artifacts.

The public bundle also includes the Idea-to-Spec maturity metrics report and
its Metrics-owned validation report. Bundle refresh builds
`runs/idea_maturity_metrics_report.json`, then invokes the sibling Metrics CLI
through `make idea-maturity-metrics-validate` to produce
`runs/idea_maturity_metrics_validation_report.json`. The Metrics repository
owns the RFC, schema, and validator; SpecGraph only publishes producer output
and validation evidence.
The metrics report includes proposal `0180` `readiness_explainers` inline, so
downstream consumers can point to concrete Pre-SIB, repair-session,
promotion-gate, stale-ref, policy, and invariant blockers without fetching an
extra artifact. Proposal `0181` adds the Metrics-owned schema, validation-report
schema, validator id/version, and compatibility-policy refs in a `contract`
object so consumers can show contract evidence without treating SpecGraph as the
Metrics authority.

The public bundle publishes `runs/*.json` by default after redaction and safety
scanning. Local-only operator diagnostics are excluded by denylist rather than
requiring every public artifact to be allowlisted.

The public bundle must include the Ontology package and review surfaces that
SpecSpace reads over HTTP: `runs/ontology_package_index.json`,
`runs/ontology_binding_preview.json`, `runs/ontology_import_gap_index.json`,
`runs/ontology_compatibility_diff_preview.json`,
`runs/ontology_semantic_review_surface.json`,
`runs/ontology_review_dashboard.json`, and
`runs/ontology_decision_import_preview.json`. Static publishing runs
`make ontology-imports` first so the compiler-backed SpecGraph Core package
artifacts are present, then runs `make ontology-imports-public` so the
public-unsafe review/lint-context surfaces become valid no-candidates or
no-decisions placeholders and tombstones. When
`runs/ontology_package_index.json` declares `packages[].materialized_ir`, the
referenced JSON file is copied into the bundle at the same relative path and is
listed in `artifact_manifest.json`.

The public bundle also includes the review-only SpecAuthor invocation surfaces
produced by `make specauthor-authoring-flow`:
`runs/specauthor_invocation_artifact.json`,
`runs/specauthor_invocation_artifact_contract_report.json`, and
`runs/specauthor_authoring_flow_report.json`. These artifacts publish sanitized
refs, validation status, findings, warnings, and authority boundaries for the
authoring invocation chain. They must not publish raw prompts, raw model output,
canonical spec mutations, ontology package writes, or owner-decision imports.

The public bundle exposes stable Platform Git Service handoff names through
`artifact_manifest.json` under `platform_handoff_surfaces`:
`runs/candidate_spec_materialization_report.json` and
`runs/idea_to_spec_promotion_gate.json`. Until a real idea-to-spec candidate
publish source exists, static publishing writes public-safe placeholders with
`source_mode: public_placeholder` and `placeholder_reason: no_active_candidate`.
Those placeholders preserve the HTTP contract without publishing fixture-based
promotion paths, materialized files, branches, commits, pull requests, or
canonical spec mutations.

When `runs/candidate_approval_decision.json` exists, it is published as an
ordinary public-safe run artifact. It is not generated as a placeholder:
absence means no explicit operator approval has been recorded. The artifact
records refs, digests, decision state, findings, and authority metadata without
publishing raw prompts, private operator notes, branches, commits, pull
requests, merges, read models, canonical spec mutations, or Ontology writes.
Static publishing skips stale approval artifacts when the active candidate
source is not publishable or when recorded source refs/digests no longer match
the current active-candidate and promotion-gate artifacts.

Project-local ontology package data should materialize below the owning
SpecGraph checkout, for example `ontology/packages/specgraph-core/`, not under
the sibling Ontology repository or `tests/fixtures/`. The sibling Ontology
repository remains the tooling, schema, compiler, stdlib primitive, and example
authority rather than the default storage location for every product ontology.

Local-only operator diagnostics are excluded from the public bundle.
`runs/local_operator_executor_readiness.json` may exist after
`make executor-readiness`, and `runs/local_operator_executor_smoke.json` may
exist after `make executor-smoke`, and
`runs/local_operator_executor_task_smoke.json` may exist after
`make executor-task-smoke`, and
`runs/local_operator_executor_report_contract.json` may exist after
`make executor-report-contract`, and
`runs/local_operator_executor_report.json` may exist after
`make executor-report-smoke`, and
`runs/local_operator_executor_report_review_packet.json` may exist after
`make executor-report-review-packet`, and
`runs/local_operator_executor_proposal_draft_candidate.json` may exist after
`make executor-proposal-draft-candidate`, and
`runs/local_operator_executor_followup_proposal_draft_candidate.json` may exist
after `make executor-followup-proposal-draft-candidate`, and
`runs/local_operator_executor_proposal_promotion_packet.json` may exist after
`make executor-proposal-promotion-packet`, and
`runs/local_operator_executor_proposal_materialization_report.json` may exist
after `make executor-proposal-source-materialize`. The
`executor_report_to_proposal_draft_policy` supervisor policy describes the
local-only boundary for proposal draft candidates, and
`proposal_draft_candidate_promotion_policy` describes only a local promotion
request and promotion-packet boundary. The
`deterministic_proposal_draft_materialization_policy` allows a local
materializer to write only `docs/archive/proposal_sources/...` and a local
report; it does not publish materialization state, invoke executors, write
`docs/proposals/`, or mutate proposal registries. The
`public_proposal_doc_materialization_policy` is only a policy boundary for a
future `docs/proposals/...` materializer; static publishing still must not turn
local materialization reports or source drafts into public proposal docs.
`runs/local_operator_executor_public_proposal_materialization_report.json` may
exist after `make executor-public-proposal-doc-materialize`, but it is a
local-only operator report and must not be uploaded to the static host. These
diagnostics remain private operator artifacts rather than public producer
artifacts. Static publishing must not upload candidates, promotion packets, or
materialization reports, write proposal markdown, or mutate proposal
registries. The `local_operator_executor_*` prefix is treated as local-only for
future local operator diagnostics too. `runs/ontology_term_binding_gate_report.json`
is also local-only because it may carry review-mode generated-term evidence
that is useful to an operator but is not a public producer artifact.

The public safety gate requires:

- `runs/supervisor_executor_adapter_index.json` summary field
  `agent_passport_cli_status: available`;
- `runs/agent_passport_verification_report.json` summary field `valid_count`
  equal to the same artifact's summary field `entry_count`;
- `runs/agent_verification_gap_index.json` summary fields
  `verification_tool_unavailable_count: 0` and
  `verification_not_attempted_count: 0`.

The Python bundle builder defaults to fail-closed verification. The local
Makefile shortcut passes `--allow-unverified-agent-passports` by default for
draft operator builds, and the public publish workflow clears that local flag
with `make publish-bundle PUBLISH_BUNDLE_FLAGS=`.

## Boundary

Do not deploy `landing/` to GitHub Pages root. That can hide the technical
documentation entrypoint behind product navigation and create loops where
documentation links return to a landing page.

## Workspace artifact paths and consumer gate

Proposal `0215` publication keeps a bound product workspace's logical run refs
intact. For `--workspace-bootstrap-run-dir runs/<workspace-id>`, every selected,
public-safe run file is listed at `runs/<workspace-id>/<file>` inside the
workspace bundle. Existing `runs/<file>` aliases retain identical sanitized
bytes and SHA-256 digests for legacy consumers. The bootstrap discovery report
and `runs/product_workspace_decisions.json` keep their existing root addresses.
Only the selected workspace's run files are copied; aliases cannot publish a
foreign workspace, symlink, local-only artifact, or unredacted source.

SpecSpace with a ready binding requires the scoped path to be present in the
manifest and verifies its digest. An HTTP 200 for an unlisted file is not
permission to read it, and a scoped read must not fall back to a flat alias.
Aliases are compatibility locations, not independent readiness evidence.

`make workspace-bundle-consumer-smoke` serves a temporary copy over loopback
HTTP and invokes the real pinned SpecSpace consumer. It verifies a ready Canary
workspace/binding and rejection of missing manifest entries, digest mismatch,
and foreign workspace identity. The static publish workflow runs this check
before uploading the bundle; it also checks the legacy Team Decision Log
workspace with `WORKSPACE_BUNDLE_SMOKE_FLAGS=--legacy-workspace`. A complete
read model may correctly remain domain-blocked; the check records that state
without treating it as a missing artifact or promotion approval. This legacy
check preserves current behavior and does not assert a valid Team Decision Log
binding. The selected consumer commit is explicit and must be refreshed together
with the checkout pin when the consumer changes. Local successful smoke is not
production deployment or execution authority.
