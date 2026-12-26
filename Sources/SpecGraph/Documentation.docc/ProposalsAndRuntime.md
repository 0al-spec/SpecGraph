# Proposals and Runtime Evidence

SpecGraph treats proposal records and runtime evidence as connected surfaces.

## PR evidence fields

`Spec-ID:` and `Proposal-ID:` contain machine-readable IDs. Keep explanatory
prose in another paragraph. A local check using only commit trailers does not
validate the PR body; reproduce the hosted check with the prepared text:

```sh
.venv/bin/python tools/spec_evidence_gate.py --base-ref origin/main --head-ref HEAD \
  --pr-body-file /path/to/prepared-pr-body.md
```

For packages under `tools/swift/<package>/`, cite evidence when a PR changes
`Sources/**/*.swift`, `Plugins/**/*.swift`, `Package.swift` (including
version-specific manifests) or `Package.resolved`. Moving a source to `Tests/`
still removes production code. Swift tests and DocC examples alone do not
trigger the gate. The citation identifies the governing spec or proposal.
Verifying that a Swift rule implements the intended behavior takes a separate check.

Editing the description creates a fresh PR CI event. Rerunning an older event
continues to use its original body.

## Read-only Swift selection pilot

For the S3 comparison in RFC 0242, run `python tools/specgraphkit_snapshot.py`
from a stable SpecGraph checkout and pipe its JSON to `s3-next` from SpecGraphKit.
The exporter keeps version 1 for absent or empty queues. Populated queues
use version 2 with `queue_policy` from the exporting engine. Malformed queues
stop the comparison. Swift suggests one node or returns a null selection.
An eligible direct refactor takes priority and includes `selected_work_item_id`.
An active proposal for the same node and signal defers that direct update.
Proposals never run automatically. The query exposes `pending_gates`,
`missing_dependencies` and `missing_inputs` separately. A missing input
file alone does not change the recommendation. Python retains control of
execution, approvals and writes. See `tools/swift/SpecGraphKit/README.md`
for the build and comparison commands.

For the optional RFC 0243 comparison, send the same snapshot to
`s4-preflight`. It checks all `depends_on` paths before queue selection.
On a cycle, it reports `dependency_cycle` and the closed paths, exits 1 and
omits the candidate. The raw `s3-next` query still supports inspection.
On an acyclic graph the observation matches S3. An invalid input exits 2.
Discard partial output. The installed Python Supervisor continues to own
`--dry-run` and the decision to proceed.

Run `tools/supervisor.py --dry-run --selection-preview` for a JSON
observation without a prompt. Python is the default. For one comparison,
add `--preview-engine swift`, `--preview-binary` with a trusted absolute
path, and `--preview-sha256` with the executable digest. The binary runs
with the operator's permissions. Python checks its complete response.
The preview checks the raw graph, queues, policy and exported snapshot
again before returning. Pass the previous `state_sha256` as
`--preview-state` across calls. On `stale_preview`, discard the candidate
and inspect the changed inputs. These comparisons assume a stable workspace.
Read `observation` for selection (exit 0) or cycle refusal (exit 1).
An error (exit 2) supplies no candidate. Omit the Swift options to return
to Python. The ordinary dry run, permissions and execution path stay unchanged.

To preview the full prompt on the same inputs, use
`--dry-run --selection-engine swift` with the same binary, executable
digest and optional state token. Leave off both JSON selection flags.
Python verifies the observation, binds the selected IDs to local records
and renders the usual prompt. Output is released only after rechecking
selection inputs. On disagreement or drift the command exits 2 without
a prompt. Use `--dry-run --selection-engine python` for a checked return.
This is an opt-in inspection of a single untargeted choice. There is no
persistent switch or automatic fallback.

For a caller review, add `--scenario-obligation step.json` and optionally
`--scenario-observation call.json` to Python graph-health inspection with
an explicit target. Pin a native scenario step to the exact YAML and the
report to the exact obligation. Read `scenario_observation` beside
`graph_health`. A count without actor and call site leaves a `review_gap`.
A `reported_match` requires the requested actor, call site and effect plus a
distinct witness source on the same operation and effect. Both outcomes are
provider-reported advisories with admission unevaluated. For the JSON fields
see `docs/supervisor_manual.md` under graph-health observation.

For a targeted comparison use `--observe-graph-health --target-spec SG-SPEC-0003`
with `--compare-swift`, a trusted absolute `--preview-binary` path to
`s4-graph-health` and the expected `--preview-sha256`. Python and Swift
share a snapshot. Exit 0 confirms agreement on the source ID, title,
diagnostic outcome, active subtree, historical descendants and ordered
missing dependency IDs. Missing targets can be present in a matching
report. The `--preview-state` token covers the target, raw graph and policy.
On `stale_preview` or `graph_health_mismatch` the command exits 2 and
withholds the observation. Plain graph-health inspection stays in Python.

The `specgraphkit-consumer.yml` workflow exercises one-day release archives
in separate jobs without a checkout. Verify the tested revision, both
SHA-256 digests, dependencies and consumer logs for macOS 15 arm64 and
Ubuntu 24.04 x86_64. The macOS sandbox restricts installed tools. Linux
uses a container without Python or a Swift toolchain. Each consumer checks
v1 selection, v2 queue priority, cycle refusal, truncated input and replay.

Handover of untargeted selection requires owner approval. Python still
exports the snapshot and owns the operating route. On interruption or
disagreement, discard the preview, verify the graph, queues and policy,
then reproduce the pinned Python decision on the same state. Re-export
changed inputs. A valid empty choice or cycle ends the preview.

## Tooling defects and false warnings

Confirmed false warnings are source-bound defect observations, with graph links
through existing intent/proposal lanes to the affected contract, reproduction,
fix and regression evidence. A `.0al` note is coordination rather than defect
closure. Prepared fixes stay review-pending until merged; original run results
and later replays remain distinct. This uses existing graph kinds and does not
introduce a canonical Defect kind. See the bounded observation under
`docs/reviews/executor_diagnostic_defect_20261029/`. Codex runs use JSONL stdout
events while protocol markers come from the final-message file. Only native
`error` and `turn.failed` messages are projected as diagnostics; retained
agent/tool transcript items are excluded from environment classification.
`EXECUTOR_DIAGNOSTIC_EVIDENCE_SPEC` owns this admission policy in a separate
module with immutable origin/event facts. JSON decoding and field projection
remain adapter mechanics; the stable policy trace is
`executor.diagnostic_evidence_admitted`.

## Stacked PR comparison freshness

After changing a PR base, verify `refs/pull/<PR>/merge`: `merge^2` must match
the current head SHA; `merge^1` must be the current base or a verified
base-equivalent virtual merge as described below. GitHub can retain a
stale snapshot in a base-edit event; rerunning that event keeps its pinned
inputs. Refresh the task branch from `origin/main`, push a new head and verify
the new comparison/checks. A normal merge preserves branch history. Keep the
snapshot guard in `tools/check_rule_reuse_merge.sh`; old successful checks
do not establish readiness for a changed comparison. See repository
`CONTRIBUTING.md`, Branches and PRs.

Native GitHub stacks can use a virtual lower-PR merge snapshot as an upper
PR's first merge parent. The rule-reuse gate requires that virtual merge to have
exactly two parents, the declared base as second parent, and a tree identical to
the base. The PR head must descend from the base. Live GitHub base, head and
merge identities must match the event before and after analysis. Rerunning a
stale event cannot refresh its pinned identities. Refresh bound decision-review
records and check CI after the stack's base changes.

## Intent decision review

`specgraph.intent-decision-review/v1` joins added, removed and modified Intent
Atoms to source-bound dispositions. The blocking `python-quality` PR job invokes
the gate through the existing quality entry point; `make intent-decision-review`
provides an explicit local comparison. `Intent-Decision-Review:` selects a tracked
record under `tools/intent_decision_reviews/`. Exact base, intent delta, changed
source snapshot and PR-description digests prevent stale coverage.

Both `specs/nodes` and declared YAML under `docs/proposals` are scanned
automatically, including CI event mode. Proposal changes carry scope-bound
change digests and require individual dispositions. Canonical and proposal
summaries remain separate; the gate's changed-obligation count is not a combined
canonical Intent metric. An absent optional proposal directory is empty; a
non-directory root or malformed declaration is invalid. Missing canonical roots
remain invalid. Unannotated Markdown remains outside the trigger.

Prefer existing Specification reuse; new definitions, justified mechanics,
contract-only work and retirement are explicit alternatives. Unresolved rows
remain `needs_review`; missing or malformed inputs remain `invalid`. A net-zero
atom count does not imply no changes. Missing specification roots are invalid,
not zero. `covered` is structural trace coverage, not semantic approval or human
attestation, and does not alter S/U or invoke a model. Code-only policies still
require architectural review. See `docs/intent_decision_review.md` and its bounded
PR773 / SG-SPEC-0071 regression.

Decision delta profile `intent-decision-obligations-v1` also observes parsed
explicit intent attributes while preserving the historical text-only counter.
Reference arrays are bounded before Git/AST work (16 per array, 256 total), with
per-run source/declaration caches. Contract-only detection includes supported
shell extensions and tracked executable shebang scripts on either revision,
including deletions. The ordinary guide lists the exact paths and extensions.

## Compositional test bindings

RFC 0224 prepares an execution-binding follow-up to RFC 0223. A proposed
`SpecificationTest` composition retains immutable provenance and local bindings
across evaluation, assertions and snapshot artifacts. SDK realization remains
deferred; document checks do not establish runtime conformance or accepted
evidence. Stable correlation edges connect evaluations to assertions, and a
root pass alone cannot verify a declared target. Late attributed failures
invalidate prior success by revision. The current `tests_verified` evaluator
is unavailable, so the pilot is limited to producer-observation inspection.
See <doc:CompositionalTestContext> and
`docs/proposals/0224_compositional_test_context_and_evidence_binding.md`.

## `tests_verified` evidence admission plan

Proposal 0225 prepares a bounded plan for a future `tests_verified_v1`
evaluator. The claim remains `unknown / evidence_evaluator_unavailable`; the
plan requires explicit bound assertions, pinned test-run artifacts and a
trusted accepted receipt, and does not implement or activate admission. See
<doc:TestsVerifiedEvidencePlan> and
`docs/proposals/0225_tests_verified_evidence_admission_plan.md`.

## Proposal Records

For retained pilot gaps and resumable work, see <doc:PilotFollowups>. Proposal
0229 joins existing source records to supervisor return points while leaving
the stronger runtime and metric contracts deferred.

Proposal markdown under `docs/proposals/` describes bounded changes and their
intended relationship to canonical specifications. Changes that affect proposal
documents should include matching tracking material or an explicit
documentation-only classification.

Before assigning a proposal ID, update the checkout that `make proposal-id`
will scan. Fetching alone is not sufficient: `git fetch origin --prune` updates
remote-tracking refs, but a stale local branch can still allocate an ID that
already exists on `origin/main`.

Use `make proposal-id` only after updating `main` with `git pull --ff-only`, or
after rebasing or merging the task branch onto `origin/main`. Then check the
candidate ID across local files, remote refs, local worktrees, and open GitHub
PRs. The open-PR check should inspect PR metadata, changed proposal/source
paths, and diffs for PRs that touch proposal registries; metadata alone is not
enough because a PR can claim an ID only through files or registry content.

If any branch, worktree, proposal file, registry entry, or open PR already uses
the candidate ID, do not reuse it. Synchronize with `main`, coordinate with the
active PR owner if needed, and allocate the next deterministic ID.

## Runtime Evidence

Runtime evidence lives in generated registries, viewer-facing JSON, and local
run artifacts. Evidence should support claims about realized behavior without
turning local runtime artifacts into canonical documentation by accident.

## Validation Gate

Use the proposal tracking gate when proposal documentation changes:

```bash
make proposal-tracking-gate
```

## RFC 0221 subject-address preparation

The historical RFC 0221 subject-address preparation was review-only. Its read
model design builds on existing candidate Requirement and criterion IDs
and `acceptance_criteria_refs`. It proposes immutable workspace scope,
identified criterion records, separate identity/revision/containment,
`lookup_exact` and `lookup_current`, and explicit unresolved outcomes.

Reads must not allocate IDs or silently match legacy strings to identities.
Candidate-local references require reviewed workspace binding before becoming
durable subject references. Migration, runtime implementation and Hypercode
integration remain separate stages. The preparation and supervisor evidence
are documented in `docs/reviews/0221_subject_address_read_model.md` and the
RFC 0221 canonical adoption review packet. A successful draft refinement does
not adopt the proposal or change frozen SG-SPEC-0019.

## Readiness policy refactors

Trace current producer guarantees before extracting a fallback into a
specification. The repaired handoff no-op fallback was redundant because the
repair-loop producer already handled clean no-op readiness. Artificial input
tests alone did not establish reachability through that production chain.

Candidate repair readiness now consumes source facts and returns a typed
outcome from one boolean specification. `no_op_repair_loop` remains independent
of `ready`: findings can block a ready pre-SIB graph with no actions while the
no-op observation stays true. Preserve those projections and test optional
decision traces. Evaluate confirmed redundant decisions and restored policy
boundaries alongside complexity measurements.

## Executor transcript diagnostics

Nested executor stderr can include operator notes, specification text, and
diffs alongside runtime logs. Migration vocabulary alone is not evidence of a
runtime failure. Require explicit state failure diagnostics such as
`failed to open state db`, `failed to initialize state runtime`, or
`state db discrepancy`; keep ordinary migration plans and successful migration
logs out of environment findings. Test both the classifier and the supervisor
run artifact so narrative text cannot contaminate the executor-environment gate.
Historical run artifacts and pending human review remain historical evidence;
a classifier fix does not approve a previously retained candidate.

### Curated contract completeness

When curating a supervisor candidate from an RFC, compare every transition and
lookup result with the source contract: preserve revision advancement, separate
lineage from disposition, identify every relation endpoint, and define failure
outcomes for ambiguous identity scopes. Update the curated artifact digest and
record corrections as curation, not as evidence verified by the original run.

## RFC 0221 canonical contract review

SG-SPEC-0068 was pending human approval; the human approved its bounded semantic
contract on 2026-10-02. It is now specified and human_approved; PR #747 merged
the semantic contract as `ed8a00c7d34ab5df5f3c8c29460a8d9231a10311`.
The approval packet is `docs/reviews/0221_canonical_contract_approval.md`.
It proposes workspace-scoped subject identity, revisions, transitions and exact
lookup while preserving frozen SG-SPEC-0019 and its one-to-one canonical
supersession contract. Preparation and passed checks alone are not adoption; the actual human approval
source and reviewed commit are recorded in the packet and node.

Human approval and merge are recorded separately.
Storage, allocator, physical history and source migration remain deferred.
The first separately authorized implementation provides partial read-model
evidence; full runtime conformance is not established.

## Subject read model implementation

`tools/subject_read_model_io.py` accepts an explicit `subject_read_snapshot`
(schema version 1, YAML or JSON) and returns a JSON `subject_lookup_result`.
Select exactly one of `--revision N` or `--current`, together with `--snapshot`,
`--workspace-identity`, `--subject-class` and `--subject-id`. Exit codes are
0 for resolved with complete supplied-scope relations, 1 for unresolved lookup
or incomplete relations, and 2 for invalid input/arguments.

Identity combines workspace and local subject ID; class validates the record.
`dataset_identity` declares replicas, without establishing trust. Independent
sources or conflicting replicas sharing a workspace fail closed before lookup.
Exact lookup never falls back to current or reconstructs missing history.
Results expose `current_subject_disposition` with provenance separately from
exact content, and `retained_containment_history` without invented revisions.
Authored relations preserve full endpoints and roles in both query directions.
Every returned relation retains `source.workspace_identity` and
`source.dataset_identity`; the stable relation key combines source workspace and
local relation ID. `relation_resolution` exposes `complete`/`incomplete` and the
conflicting sources within `supplied_snapshots`. Resolved subject content does
not establish complete lineage. Unrelated source conflicts do not taint a query.
One dataset declaring multiple workspaces makes every affected scope ambiguous.
Unordered reference/endpoint collections are normalized for replica comparison.
`retained_disposition_transitions` preserves supplied activation/withdrawal
events and provenance. Duplicate event references and a retained basis event
contradicting the current projection are rejected. Presentation order never
selects the current state or asserts event chronology/as-of history.

Each Requirement revision preserves its own `acceptance_criteria_refs` collection
with exact criterion pins. Link membership or pin changes require a new governed
Requirement revision. Exact lookup never substitutes current links; a criterion
move does not rewrite ownership automatically. Historical collections remain
readable after the affected Requirements acquire new revision-specific links.

`subject_legacy_reads.parse_compatibility_document` inventories candidate-local
records and unassigned legacy acceptance strings. It preserves source scopes,
IDs, text and occurrence locators; diagnostics expose missing/duplicate IDs.
It never promotes those records to workspace-bound canonical subjects.

The snapshot is an experimental exchange/fixture format. Construction and lookup
perform no writes or allocation; existing writers are unchanged. Dependency
evaluation, disposition/replacement writers, source migration, historical as-of
queries and Hypercode remain separate work. See `docs/subject_read_model.md`
and the fixture at `tests/fixtures/subject_read_model/snapshot.json`.

### Subject refactoring binding pilot

`tools/subject_refactoring_pilot.py` exercises RFC 0221 against SpecGraph PRs
743 and 744. The explicit plan maps four existing proposal statements to exact
pilot criterion references, pinned implementation symbols and test executions.
`--execute --output-dir <new-directory>` runs four selected tests at each of
three historical checkpoints in disposable archives, then collects a direct
policy trace for `candidate_repair.preview_ready`. Missing old code anchors and
unavailable criterion revisions remain unresolved.

The pilot declaration is separate from canonical workspace identity. Criterion
revision 1 was authored for the experiment, not reconstructed from Git history.
`canonical_requirement` remains unassigned and `canonical_readiness` is
`not_evaluated`; passing tests do not adopt the mapping. Source-only runs remain
incomplete, and existing output directories are rejected to prevent reuse of
stale test evidence. See `docs/reviews/0221_refactoring_binding_pilot.md` and its
curated JSON report. The result is experimental evidence for this bounded family.

### Repaired-candidate Requirement mapping review

`docs/reviews/0221_requirement_mapping_review.md` and its JSON packet prepare
two standalone Requirement candidates: review readiness owns three exact pilot
criteria, while separate Platform promotion approval owns one. This 3 + 1
partition keeps readiness and authorization distinct. The packet is
`review_pending`, with `canonical_readiness: not_evaluated`; merging preparation
does not adopt the mapping or authorize materialization.

The proposed namespace mapping retains the original pilot references. A different
workspace creates a distinct identity, even when the local ID and statement are
preserved. Destination revision 1 starts at actual adoption, with no same-identity
predecessor. Historical test executions and policy events retain their source
references; destination evidence applicability requires an explicit authored link.

At that packet's preparation, physical workspace declaration, standalone
Requirement and criterion storage, and a validating canonical-source
writer/adapter were deferred decisions under SG-SPEC-0068. Proposed canonical
files remain absent. The attempted Sol 6.1 Medium supervisor
run failed because the local CLI rejected the model and the initial input lacked
aligned acceptance evidence. The corrected agent-authored packet passed separate
structural checks; this is not successful supervisor refinement or canonical
runtime readiness. See `0221_requirement_mapping_evidence.json` for those distinct
statuses.

### Standalone subject storage preparation

SG-SPEC-0069 is a pending child of SG-SPEC-0068 proposing the physical YAML
format: `specs/workspace_identity.yaml`, one Requirement node per file in
`specs/requirements/`, and separate criterion records in `specs/criteria/`.
Append-only `revisions` retain statement, containment, node metadata, authored
`revision_scope` and exact acceptance references. Requirement `provenance` uses
the SG-SPEC-0024 node envelope in each revision's `node_fields.provenance` and
the validated current projection. That envelope is separate from the governed
decision reference in `revision.provenance`. Disposition events remain independent
and use `activation`/`withdrawal`. No new criterion seed node kind is added.

Exact case-sensitive IDs remain distinct. Portable allocation and whole-tree
validation reject workspace-wide ASCII case collisions such as `REQ.A`/`req.a`,
across subject classes, grouping directories and retired records. Lowercase ASCII
grouping components do not create additional identity scopes.

Seven `subject_storage_candidate` envelopes in `docs/reviews/0221_subject_storage/`
prepare the workspace declaration, two Requirements and four criteria with the
same 3 + 1 partition. `gate_state: review_pending`,
`canonical_readiness: not_evaluated` and `ready_for_materialization: false` keep
preparation distinct from canonical adoption. Origin decision provenance and
disposition are deliberately null. Requirement node actor, timestamp and inferred
confidence are also null in current and retained envelopes, with explicit pending
field paths. Authored scopes describe proposed origins rather than past adoption.
The workspace UUID is still an unreserved review token.

The canonical-source adapter and validating writer are `not_implemented`.
Schema approval, reviewed namespace mapping and SG-SPEC-0051 materialization
decisions precede publication. Historical pilot references and evidence remain
unchanged; candidate validation does not transfer them or prove runtime
conformance. See `docs/reviews/0221_subject_storage_preparation.md` and the
candidate manifest for the concrete review choices and remaining decisions.
`docs/reviews/0221_subject_storage_review_resolution.md` records the PR #751
contract corrections and fixture-level prevention checks; writer enforcement
remains deferred.

### Physical schema and mapping approval packet

`docs/reviews/0221_subject_storage_approval.md` and its YAML packet select the
SG-SPEC-0069 version-1 physical schema merged in PR #751. `reviewed_commit` and
ten reviewed-file digests bind the unchanged contract, preparation manifest,
original mapping and seven candidates. `approval_scope_sha256` binds the complete
review scope; it is a content digest, not a signature or proof of authorization.

The packet names three decisions: physical schema, future workspace/ID plan and
exact 3 + 1 Requirement membership with four cross-workspace mappings. It also
requests bounded implementation authorization for the source adapter and writer.
Decision templates remain null. `gate_state: review_pending`,
`canonical_adoption: false` and `ready_for_materialization: false` retain the
human decision boundary. Approval must cite the delivered scope, actual reviewer,
authority, timestamp, outcome, rationale, provenance and source quote; changed
reviewed content needs another explicit decision.

Implementation permission does not authorize canonical subject publication.
SG-SPEC-0051 materialization after a verified writer, source migration and evidence
applicability retain separate authorization. Historical pilot identities and
executions are unchanged. Record a genuine decision separately after human
approval, preserving the prepared packet and original mapping as historical
preparation. Only then resolve the appropriate review gate.

`docs/reviews/0221_subject_storage_approval_evidence.json` records read-only native
checks and the operational gate. Its diagnostic `done` does not establish approval,
adoption, readiness or writer conformance. The first implementation slice after
approval is the read-only canonical-source adapter.

### Canonical approval gates and lookup projections

A canonical contract awaiting human approval must use `gate_state: review_pending`
so operational queues cannot classify it as ready. Resolve that state only with
recorded human decision provenance, and keep promotion/runtime scope descriptions
aligned with the approved slice. An exact content revision does not select an
as-of disposition when activation/withdrawal are independent events: label the
current disposition explicitly and keep historical as-of claims separate.

When defining a closed physical schema, inventory the inherited governance
fields, including node provenance and bounded revision scope. Preserve them in
historical records and current projections, check filename portability separately
from logical identity, and test against the governing contracts rather than only
the new draft's own field list.

### Read-model construction invariants

Validate reference resolvability at the shared typed-index boundary so Python
callers cannot bypass CLI checks. Frozen dataclasses need immutable nested
collections as well. Test cross-workspace incoming relations, declared replica
coalescing and retained history explicitly; a successful selected lookup alone
does not prove those projections are complete.

When querying across namespaces, carry the source binding of relationship
records as well as endpoint identities. Distinguish incomplete enumeration from
an empty complete result. Define which references belong to a content revision
before describing lookup as historical; test changing those links independently
of the statement. These are contract invariants, not presentation details.

## Recorded RFC 0221 physical-schema approval

The actual human reply “Одобряю пакет PR #752” approves the delivered physical
schema and mapping packet. `docs/reviews/0221_subject_storage_decision.json`
records the quote, reviewer authority, delivered head, `approval_scope_sha256`
and a review for each of the four exact mappings. The prior packet's
`review_pending` state remains a historical preparation snapshot.

SG-SPEC-0069 is now `human_approved` and `status: specified`; its native review
gate is resolved after attribution is recorded. The workspace/ID plan remains
unallocated. Bounded adapter/writer implementation is authorized, while
`ready_for_materialization: false` and canonical subject adoption remain false.
Runtime conformance is still `not_implemented` in this decision slice.
SG-SPEC-0051 canonical transitions, source migration, destination evidence
applicability and trusted runtime remain separate boundaries.

See `docs/reviews/0221_subject_storage_decision.md`. Byte-exact reviewed snapshots
keep prior schema/test hashes verifiable without rewriting prepared candidates,
pending decision templates or the original pilot evidence.

## Read-only RFC 0221 canonical-source adapter

`tools/subject_canonical_source.py` implements `read_canonical_source` against
the approved SG-SPEC-0069 physical schema. Its explicit source root and selected
topology/evidence binding produce an immutable index and source digest audit.
Strict checks cover the complete revision chain, node provenance, authored
`revision_scope`, exact criterion pins, current projections, portable collisions
and containment paths. Reads allocate nothing and never publish source files.

Snapshot exchange v1 optionally retains `node_fields`/`revision_scope` and
`retained_disposition_order`. Exact lookup preserves historical metadata, while
disposition is current and its authored event order remains available. Optional
provenance and nested trace values survive export/reparse; legacy output remains
unchanged. Canonical presence comes from the selected topology independently of
file presence or disposition. `caller_selected_not_attested` labels its evidence
boundary; external subject relations remain outside this supplied storage slice.

See `docs/subject_canonical_source.md`. This is
`partial_canonical_source_adapter` evidence, with
`canonical_readiness: not_evaluated`, `ready_for_materialization: false` and
`canonical_mutations_allowed: false`. Prior digest conflict enforcement, origin
allocation and atomic publication belong to the bounded writer slice below. Canonical
materialization, migration and destination evidence applicability remain separate.

## Bounded RFC 0221 subject-source Git writer

SG-SPEC-0069 now has a validating origin/content-revision writer in
`tools/subject_source_write.py`, with Git I/O in `tools/subject_source_git.py`.
The `git_commit_compare_and_swap_v1` backend selects an existing direct ref under
`refs/specgraph/subject-storage/`. The request binds an expected commit and the
complete prior source SHA256 map. New origins require an unused identity;
revisions retain all prior content and disposition history unchanged.

All changed records are prepared together outside the canonical source and
validated through the strict reader. A private Git index produces one commit;
the actual parent, changed paths and committed source bytes are checked before
publication. An expected-old-value ref update publishes the entire source tree
atomically and rejects concurrent winners. The operator checkout, index and
ordinary branches are untouched. This is Git-ref atomicity, not an atomic
multi-file filesystem checkout.

Publication requires an explicit authorization bound to `request_sha256` and
the exact transition decision references. `operator_supplied_not_attested`
labels that evidence; schema approval does not supply materialization authority.
Preview reports `source_ref_updated: false`; successful publication reports true.
Both retain `canonical_readiness: not_evaluated`, `ready_for_materialization: false`
and `trusted_runtime_receipt: false`.

See `docs/subject_source_write.md` and `tests/test_subject_source_write.py`.
Temporary fixture origins prove bounded writer behavior, including late CAS
conflicts and failure before publication. Production workspace/subject origins
remain unallocated. Containment moves, disposition changes, relations, topology,
migration and destination evidence applicability are separate slices.

Writer diagnostics distinguish malformed expected commit IDs (`invalid_input`,
exit 2) from deleted selected refs (`source_conflict`, exit 3), including deletion
at the CAS boundary. PR #758 regression fixtures prevent both classification gaps;
see the review prevention section in `docs/subject_source_write.md`.

## Intent graph source extension

Proposal 0221 adds optional `specs/intent_graph.yaml` with
`artifact_kind: subject_intent_graph`: immutable revision-1 Intent origins and
explicit `derived_from` edges pinned to exact Requirement revisions in the same
workspace. `CanonicalSourceRead.intent_graph` exposes the graph separately from
the unchanged Requirement/criterion snapshot. Its digest inventory and immutable
Git export include the optional file; criterion membership supplies no path.

`subject_source_write_request` version 2 requires a complete `intent_graph`
mapping. Version 1 rejects that field and retains its legacy digest. The existing
`git_commit_compare_and_swap_v1` backend can publish graph and subject records
together. `subject_intent_graph.append_preserves_origins` forbids changing or
deleting prior records; `subject_intent_graph.exact_requirement_to_intent`
checks prepared endpoint facts. Parsing and Git effects remain adapters.

The same governed publication gate compares the complete reviewed graph and
requires original human source inputs plus scoped `intent_graph_origin` effects
for every new node and edge. Final permission binds the extended request and
all effects. Preview and semantic agreement confer no publication authority.
No production workspace is allocated; active reachability, criterion closure,
Intent content revisions and evidence admission remain outside this slice.
The complete contract is `docs/subject_intent_graph.md`.
The original digest-bound proposal and source stay unchanged; the bounded
follow-up lives separately. Check packet input inventories before amending a
proposal, and preserve historical digests rather than refreshing them for new work.

## RFC 0221 canonical materialization review packet

`docs/reviews/0221_canonical_materialization_packet.json` is a digest-bound,
review-only `rfc0221_canonical_materialization_packet` with
`gate_state: review_pending`. It maps two Requirement
and four criterion SpecDraft candidates to six proposed canonical origins and
lists the twelve required `proposal -> spec_draft` and
`spec_draft -> canonical_artifact` review transitions under SG-SPEC-0051.
Every decision field remains pending; the packet is not a writer request or
publication authorization. `canonical_mutations_allowed: false` and
`ready_for_materialization: false` remain in force. The workspace declaration,
source-ref initialization, identity allocation and destination evidence links
also need their own genuine provenance. See
`docs/reviews/0221_canonical_materialization_packet.md` for the decision sequence.

Its exact `approval_scope_sha256` is
`29bb79bae19e096671aab6ababe34ff32c37002b9e3255b283d2001398c97fa6`.
After approval keep the packet immutable and store actual decisions in a
separate artifact binding packet path, raw-file digest, scope digest and reviewed
head; a changed scope requires a new packet version and new approval.
Intent lineage remains unresolved for all six ingresses and explicitly blocks
SG-SPEC-0051 advancement. Dataset/topology selection and origin, activation and
declaration provenance also need actual decisions covering those effects.

`make materialization-packet-check` checks all seven candidate inputs, proposal
and prior-decision bytes, pinned historical contract bytes, exact revision-1
targets, the 3 + 1 membership and twelve pending transition templates. CI runs
it with mutation regressions. Success proves a consistent pending snapshot only.
At this packet's preparation time the writer reported `operator_supplied_not_attested`
and its decision-to-request gate was absent. Those historical blockers are
retained in the immutable packet. The gate implementation below does not
approve its missing Intent lineage or pending decisions. Merge, digest
consistency and valid storage do not supply permission to publish.

## Governed subject publication

`tools/subject_publication.py` supplies a mandatory decision gate before writer
candidate creation and ref publication. `subject_publication_evidence` selects
an explicit repository, immutable evidence commit and decision artifact. The
gate resolves packet bytes at their reviewed head and scope-bound recorded
human decisions. `subject_publication_decisions` must cover paired ingress and
canonical transitions, reviewed Intent lineage, exact subject revisions,
workspace allocation, activation, topology and the exact writer request.

Publication requires `--governance`; missing or inconsistent evidence produces
`governance_blocked` with exit code 4 and no ref update. Preview remains
preparation. The result is
`scope_bound_recorded_decisions_verified_not_attested` with
`reviewer_identity_attested: false`: recorded attribution is verified against
selected sources, while identity/signature attestation is outside version 1.
Schema approval cannot authorize origins. Tests use synthetic decisions in
temporary repositories. The old materialization packet still lacks Intent
lineage and approval; see `docs/subject_publication.md` for the artifact
contract, trust boundary and compatibility change.


The gate binds the complete reviewed subject record and workspace declaration.
Version 1 permits no post-review substitutions, including status, authority,
provenance or containment changes. New candidates require a new reviewed packet.
Malformed or unreadable governance selections also yield `governance_blocked`/4;
malformed request input remains `invalid_input`/2.

Three policies have separate modules and immutable typed contexts:
`subject_publication.complete_reviewed_record` (reused for declarations),
`subject_publication.human_approval` and `subject_publication.reviewed_transition`.
Policy tests verify their stable trace names. Parsing, Git I/O and publication
remain outside specifications. New decision-heavy tooling requires this
SpecificationCore policy review beyond refactoring pilots; deliberate
non-extraction belongs in the PR rationale.

The workspace allocation policy is also a separate specification:
`subject_publication.workspace_allocation`. It compares the reviewed effect with
the request's workspace identity, source ref, expected commit, both literal-true
permission flags and exact declaration digest. The writer keeps its conditional
bootstrap dispatch and governance failure message. Its dedicated context is
immutable and its predicate test covers each mismatch.


## Publication policy diagnostics

The proposed `publication_policy_classification` v1 manifest binds 75 guard and
dispatch sites in the publication gate to categories, stable IDs, AST predicate
hashes and architectural locations. The initial PR #762 snapshot reported 49
inline policies. The workspace-allocation extraction moves stable site
`publication.site.069` to its named specification. The complete current
classification should report 48 inline policies, no duplicate definitions and
no selected boundary violations. Four specifications now implement five sites
through reuse. These are proposed classifications, not human approval or
whole-project semantic discovery.

Initial scoped diagnostics counted **Inline policies (49)**, **Duplicate policy
definitions (0)** and **Policy boundary violations (0)**. The measured
post-extraction classification reports **Inline policies (48)**, **Duplicate
policy definitions (0)** and **Policy boundary violations (0)**. Its stable-ID
diff removes `inline:publication.site.069` with no added violation.

The diagnostic labels are Inline policies, Duplicate policy definitions and
Policy boundary violations; their complete-scope counts remain 48, 0 and 0.

Run `make publication-policy-diagnostics`. Changed, missing or unclassified
sites produce `counts: null`; an absent historical classification makes the
diff unavailable. Diffs enumerate new/removed violation IDs, so a net zero cannot
hide a new violation. The versioned classification and source hashes identify
the interpretation used by each snapshot. Classification changes require review.

Python CI uploads the run-local `publication-policy-diagnostics` JSON artifact.
The diagnostic has `merge_gate_enabled: false`; it does not block merge.
See `docs/publication_policy_diagnostics.md` for scope and interpretation.


Collector tests use an independent syntax corpus, avoiding a blocking threshold
on live project totals or classification completeness for this informational report.


## Registered Specification rule reuse

The separate Python CI `registered-rule-reuse` job invokes `check-rule-reuse`
with `tools/rule_reuse_catalog.toml` for the reviewed workspace allocation and complete reviewed-record rules.
It uses the PR base catalog and a pinned SpecificationMetrics commit. First-time
activation is explicitly **bootstrap** and report-only; after the catalog lands
in the base, mode **enforcing** blocks `new_reimplementations > 0`, incomplete
parsing and stale canonical digests. Report readiness and exact base/head revisions
are checked even in bootstrap. Deleting the head catalog fails. Catalog
migrations need explicit review. Existing publication diagnostics retain
`merge_gate_enabled: false`; their informational classification is unchanged.

Only changed scoped Python predicates in if/elif/while/assert/require and lambda
bodies are covered; this is not project-wide semantic equivalence. Near matches
remain review-only. Static Specification call recognition is not runtime proof.
The real workspace allocation pilot reports procedural copies **1 → 0**, one
static spec use and four changed scoped files.

Run-local evidence contains JSON, catalogs, mode and `history.sqlite`, whose
`rule_reuse_snapshots` table stays separate from primary S/U history. Actions
retention bounds its availability; this is not a permanent cross-run database.
Jev semantic review is opt-in, makes no CI calls and never authorizes a blocking
match. Branch-protection requirements are separate GitHub settings. See
`docs/registered_rule_reuse.md` for authority, coverage and rollout details.


The reuse job analyzes the GitHub **merge result**, not the raw PR head, after
`tools/check_rule_reuse_merge.sh` verifies its parents against the event base
and PR head, accepting only the checked virtual-base shape described above.
Freshness is also checked against live PR identities. `comparison.json` retains
all three identities; the report head is
the merge revision. Independently validating the future head catalog with a
head-to-head comparison prevents malformed catalogs from poisoning subsequent
PRs. This validation retains `head-catalog-validation.json` and does not weaken
the authoritative base-catalog comparison. If the post-analysis freshness check
fails, earlier artifacts may still be uploaded; their presence is not successful
evidence for the current comparison. See `docs/registered_rule_reuse.md`.


The pinned analyzer also runs `tools/rule_reuse_ci_smoke.py` with seven isolated
**enforcing** cases: clean passes, exact_copy has one new registered copy and is
rejected, changed_authority has one review-only near match and passes. Complete
reports and correct fixture revisions are required; arbitrary parser failures do
not prove enforcement. The separate `registered-rule-reuse-smoke` artifact has
`production_metrics: false` and never contributes to production counts. Only an
all-passed smoke summary becomes complete. The original production PR artifact
remains separate. See `docs/registered_rule_reuse.md` for invocation and evidence.

The second catalog rule binds `REVIEWED_RECORD_SPEC` and its full-record
`scope_digest` adapter-equivalent template. This is not a historical procedural
extraction: the original partial-field checks were strengthened in `06efdb7e`.
Only record binders may be renamed; ordinary hash equality is a negative control.
Additional enforcing cases accept aliased Specification reuse, reject a full
record procedural copy, and identify the historical partial-field check through an explicit
`review_templates` entry. It produces a non-blocking near match with
`match_basis: review_template` and the pattern ID, not an equivalent-copy finding.
The short digest policy still lacks the three shared features required by the
generic overlap heuristic. Only this registered structural partial pattern is
covered; `coverage_limits` in the separate smoke summary records that restriction.
Success and warnings do not approve partial checks. Exact copies take precedence
and cannot be downgraded by a review template.
All fixture bytes are loaded from the recorded Git revision, including in dirty
checkouts. Stronger policies must not register weaker historical checks as exact
blocking equivalents; distinguish missing detection from negative controls.

Known non-equivalent partial predicates belong in reviewed `review_templates`
with source evidence; preserve exact-copy precedence, non-blocking warning
semantics and explicit match basis rather than globally lowering similarity
thresholds.
