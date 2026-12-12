# Contributing to SpecGraph

SpecGraph is grown through small, reviewable graph changes. The project has accumulated a working style that matters as much as the code: observe the graph, make one bounded improvement, verify the derived surfaces, open a PR, then repeat from updated `main`.

Use [AGENTS.md](AGENTS.md) for executable agent rules. Use this file for the human-readable process, conventions, lessons learned, and durable project experience.

## Distribution verification

Proposal 0231 installs a full pinned source snapshot alongside a separate Python
environment. Exercise the installed launcher against distinct external workspace
roots; source-only tests cannot prove policy resources or tool paths are usable.
Record the selected commit and distinguish deterministic probes from real
executor runs and canonical approval.
Resolve user-supplied local Git sources against the caller's directory before
changing the Git subprocess directory. Exercise a relative source in the actual
installation smoke, and preserve Git URL and SSH remote syntax.

Distribution changes must exercise the built artifact, not just imports from
the source checkout. For portable SpecDraft (proposal 0230), build a wheel through
its source distribution, install it into a separate pipx environment, then run
`tests/specdraft_distribution_smoke.py` from an external consumer workspace.
Check module origins, packaged HTTP assets and the skill's local references.
Source tests alone do not prove a wheel is complete. Keep consumer notebooks out
of package data and preserve `read_notes` / `update_notes` source CLI façades
during package extraction.

Rehearse historical review packets from their pinned Git snapshot, not today's
working-tree copies of review-bound runtime/build inputs. CN-CAPTURE binds its
original `pyproject.toml`; that historical evidence must remain intact while
packaging evolves. Keep rejection tests for changes inside the selected review
snapshot. Do not rewrite old approval hashes merely to make current-source tests
pass. The source-checkout skill remains separate from installed instructions.

Validate new workflow expression contexts before relying on hosted checks.
`runner.temp` is available in step `env`, not job `env`; an invalid job-level
reference can prevent every job from being created. Use actionlint for static
workflow validation and verify that the expected jobs actually started.

## Core Loop

1. Start from updated `main`.
2. Ask the graph for the next action with `make next-move` and inspect backlog pressure with `make backlog`.
3. Change one bounded thing: one spec, one proposal runtime realization, one evidence mapping class, or one viewer/data contract.
4. Rebuild the affected surfaces with Makefile shortcuts.
5. Run focused tests first, then broader checks when shared tooling or contracts changed.
6. Open a PR for every feature or graph mutation.
7. Merge only through GitHub PRs, then update local `main` before the next change.

Do not treat this as a batch-edit repository. The graph is the coordination system, so the graph should remain explainable after every PR.

For SpecificationCore refactoring pilots, place each newly introduced
SpecificationCore specification in its own new source module. Keep typed
decision context in a separate context module when it is shared or substantial.
This makes the policy boundary and its imports visible during review, and keeps
new specifications from accumulating inside the business-logic module or a
catch-all policy file.

For new decision-heavy tooling, perform a SpecificationCore policy review,
including work outside refactoring pilots. Name decisions about approval,
authority, readiness and lifecycle, prepare immutable typed facts, and place
stable policies in individual specification modules. Keep parsing, I/O and
exception mechanics in adapters. Explain a deliberate non-extraction in the PR;
raw S/U counts neither require converting every branch nor replace this review.

## Intent-to-decision review

Changed Intent Atoms require [source-bound decision coverage](docs/intent_decision_review.md)
through `make intent-decision-review`, contract `specgraph.intent-decision-review/v1`.
This is structural coverage, not semantic approval. The existing blocking `python-quality`
PR job enforces records for added, removed and modified atoms, including net-zero
count changes. Add `Intent-Decision-Review:` to the PR description, linking the
tracked record under `tools/intent_decision_reviews/`. Bind the exact base, intent
delta, source snapshot and PR description; re-review when those change.

Review of the decision gate exposed three reusable adapter lessons: compare the
entire parsed obligation rather than reusing a text-only metric delta; bound all
reference lists before expensive work and cache repeated reads; detect executable
scripts on both sides of a diff, including deletion. Regression tests in
`tests/test_intent_decision_review.py` prevent recurrence; the historical metrics
retain their own published semantics.

PR773 showed why independent informational counters are insufficient: three new
SG-SPEC-0071 acceptance atoms accompanied procedural evidence decisions outside
the publication classifier's bounded inventory. The prevention joins each atom
to implementation/Specification references or an explicit mechanics rationale;
unresolved rows stay `needs_review`. Missing tracked specification roots remain
invalid, not zero. This does not impose a numeric S/U threshold or attest the
truth of author-provided rationales. New code-only policies still need review.

## Code Methodology and Style

SpecGraph tooling should evolve by preserving observable contracts while moving
implementation details behind clearer boundaries. Treat command behavior,
artifact shapes, documented viewer surfaces, and Makefile targets as the public
contract unless a proposal explicitly changes them.

Practical method:

1. Identify the contract first: CLI flags, exit codes, JSON/YAML fields, file paths, and affected specs/proposals.
2. Add or name the characterization check that proves current behavior before changing shared tooling.
3. Extract one seam at a time behind the existing façade, usually leaving `tools/supervisor.py` compatible until the package code is proven.
4. Move I/O, subprocess execution, policy loading, and artifact writing to visible boundary objects or functions.
5. Move domain decisions into typed values and objects with explicit serialization at the edge.
6. Run focused tests first, then the broader gate matching the blast radius.

For multiple report paths, characterize the same positive and negative explicit
reference across the default and specialized contexts. A shared vocabulary is
insufficient if one consumer still takes a legacy bypass. When correcting that
bypass, retain capture evidence and version the analysis profile so incomplete
historical reports do not remain fresh.

For refactoring experiments, report the edit surface and behavioral impact scope
separately: a shared criterion can need one edit while changing every consumer.
Keep criterion-only exercises distinct from end-to-end taxonomy or schema changes.

Style rules for new supervisor package code:

- Use domain names such as `Policy`, `SpecNode`, `RefinementPass`, and `GateDecision`.
- Avoid procedural class suffixes such as `Manager`, `Helper`, `Processor`, `Service`, `Controller`, `Validator`, `Calculator`, and `Utils`.
- Keep constructors and imports inert; no filesystem reads, YAML/JSON parsing, subprocess calls, or artifact writes at import time.
- Keep untyped `dict[str, Any]` payloads at CLI/I/O boundaries. Prefer typed domain objects, `Mapping[str, object]`, `Protocol`, and explicit `to_payload()` methods inside package code.
- Avoid setter-style mutation. Prefer immutable transitions that return a changed value/object.
- Prefer protocols or polymorphic objects over repeated type branching when the branch represents a domain variant.
- The architecture gate detects direct and compound `dict[str, Any]` annotations,
  including optional/union and string annotations, but it does not resolve type
  aliases such as `JsonPayload = dict[str, Any]`; avoid those aliases in package
  signatures.

The legacy supervisor monolith is exempt while it is being strangled behind the
stable CLI façade. New code under `src/specgraph/supervisor/` is checked by:

```bash
make architecture-style
make architecture-metrics
python tools/validate_architecture_style.py
python tools/architecture_metrics.py
```

`make architecture-metrics` is report-only. It emits JSON with the current
architecture gate finding count plus code-shape metrics such as line count,
top-level function count, class count, function length, parameter count,
`dict[str, Any]` signatures, `isinstance` calls, setters, static methods, and
procedural class suffixes. Use it for trend tracking; do not fail legacy work
only because the historical baseline is large.

For the long-running supervisor refactor plan, see
[docs/supervisor_refactor_roadmap.md](docs/supervisor_refactor_roadmap.md).
The roadmap is engineering governance, not a SpecGraph semantic specification.

## Digest-bound review artifacts

Keep an approved review packet immutable. Store actual decisions separately,
binding the packet path, raw-file hash, approval scope hash and reviewed head;
scope changes require a new packet version and new approval. Validate every
input, including bootstrap declarations and secondary sources, not just subject
files. Before amending a proposal, inspect existing packet input inventories.
If its current bytes are bound by a historical packet, keep that proposal and
source intact and place the bounded follow-up in separate documents; do not
recompute the historical packet's digests to accommodate unrelated development.
Pending decision fields, absent Intent lineage and missing topology
decisions must remain explicit blockers. A consistency validator proves that a
review snapshot agrees with its inputs; it does not authenticate approval or
authorize a writer. The RFC 0221 prevention check is
`make materialization-packet-check`. Publication additionally requires the
mandatory [recorded-decision gate](docs/subject_publication.md) and an immutable
evidence selection; preview does not grant permission. Record actual human
decisions and their original sources, never synthetic fixture approvals in a
production workspace. Successful scope verification does not attest identity.

### Recovery artifact identifiers

For optional runtime artifact IDs, distinguish an absent input before applying
a sanitizer that supplies its own fallback slug. Allocate default IDs against
the actual normalized artifact paths, including partially saved artifacts;
keep explicit-ID duplicate protection. The stalled-run salvage regressions in
`tests/test_supervisor.py` exercise independent calls in the same clock tick,
occupied log/JSON/patch names and bounded allocation failure.

## Local Python Environment

SpecGraph tooling requires Python 3.10 or newer. GitHub Actions installs Python
3.10, while the local Makefile uses `PYTHON ?= python3` unless overridden.

If `python3` resolves to the macOS/Xcode Python 3.9 runtime, use a Python 3.10+
virtual environment or pass `PYTHON` explicitly:

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'

make test PYTHON="$PWD/.venv/bin/python"
make proposal-tracking-gate PYTHON="$PWD/.venv/bin/python"
```

Use `make check-python PYTHON=/path/to/python` to verify the interpreter before
running a broader validation command.

## Branches and PRs

- Feature work must go through a dedicated branch and PR.
- `main` is merged only through GitHub Pull Requests.
- Keep PRs small enough that the changed graph intent can be explained in the title and summary.
- For stacked PRs, merge from the oldest PR to the newest PR.
- After each merge, update local `main`, then rebase or retarget the next PR onto `main`.
- If GitHub branch rules reject force-push for a stacked branch, do not fight the rule. Retarget the PR to `main`, verify it is clean and checks are green, then merge.
- PR descriptions should include motivation, goal, scope, validation commands, and risks.

`Spec-ID:` and `Proposal-ID:` are machine-readable fields containing IDs only;
explanatory prose belongs in a separate paragraph. To reproduce the hosted
spec-evidence check locally, include the prepared PR body as well as commit
trailers:

```bash
.venv/bin/python tools/spec_evidence_gate.py --base-ref origin/main --head-ref HEAD \
  --pr-body-file /path/to/prepared-pr-body.md
```

For Swift packages under `tools/swift/<package>/`, the evidence gate covers
`Sources/**/*.swift`, `Plugins/**/*.swift`, package manifests (including
Swift-version-specific variants) and `Package.resolved`. Moving a source to
`Tests/` still removes production code. Changes confined to Swift tests or
DocC examples do not trigger this check. A citation identifies the governing
spec or proposal. It does not establish that a Swift rule implements an intent.

A trailers-only local run does not validate the PR description. Editing the
description creates a fresh PR CI event; rerunning an older event retains its
original body.

After retargeting a stacked PR, verify the actual `refs/pull/<PR>/merge` snapshot:
the merge must have exactly two parents and `merge^2` must equal the current
PR-head SHA. A direct `merge^1` must equal the current base SHA. A virtual first
parent is accepted only if it has exactly two parents, its second parent is the
base SHA, its tree equals the base tree, and the base is an ancestor of the PR
head. The job also compares the live GitHub base, head and merge identities with
the event before and after analysis; unavailable or mismatched identities fail.
A base-edit event can retain a stale merge snapshot from the previous base;
rerunning that historical workflow does not replace its pinned event inputs.
Refresh the task branch from current `origin/main` (a normal merge preserves
history), push the new head, and verify the fresh snapshot and checks. Preserve
the exact-parent guard in `tools/check_rule_reuse_merge.sh`; do not weaken it or
report the retargeted PR as ready using checks from the old comparison.

Native GitHub stacks can give an upper PR a virtual lower-PR merge snapshot as
its first merge parent. The gate accepts the verified base-equivalent shape
above, not arbitrary virtual merges. Rerunning an event pinned to a rejected
snapshot cannot refresh its identities. After merging a lower layer, synchronize
the remaining stack and refresh any source-bound decision-review record for its
new base; verify fresh snapshots and CI before continuing.

Useful skills and commands:

- `$gh-create-pr` for creating or updating PRs.
- `$gh-review-thread-fixer` for actionable review comments.
- `$gh-merge-pr-stack` for stacked PR merge flow.

## Supervisor Runs

Before creating a worktree and when closing its task, use the
[worktree-lifecycle skill](.codex/skills/worktree-lifecycle/SKILL.md).
Reuse suitable task environments, keep persistent notebooks outside temporary
worktrees, and account for staged, unstaged, untracked and ignored data before
retirement. A merged PR does not account for later local changes; a dirty tree
needs a disposition rather than indefinite retention. Preserve unaccepted
supervisor candidates through the existing salvage/review path. Archive closure
does not approve canonical changes. See [the recovery walkthrough](docs/worktree_lifecycle.md).

Prefer the repository Makefile targets over direct verbose supervisor commands:

```bash
make next-move
make backlog
make viewer-surfaces
make dashboard
make test
make test-supervisor
```

Use direct `python3 tools/supervisor.py ... --output-mode full` only when you need complete artifact stdout for diagnosis.

When running supervisor marathons:

- Keep each supervisor result in its own PR.
- Stop and investigate if a run fails validation.
- A failed first run followed by a narrower valid run is useful autonomy evidence, but repeated failure should become a tooling or policy fix.
- Rebuild and inspect derived surfaces after each meaningful graph change.
- Prefer improving the graph by following explicit backlog gaps over inventing work from conversation history.

## Graph Semantics

For an installed product workspace, use native `lint` to identify YAML issues
and its `format_command` to correct canonical formatting through the same
launcher. Review the resulting file diff and run lint again.

Topology belongs in edges and registries, not in prose. Spec text should describe owned semantics; it should not narrate graph wiring such as "this node reaches that node through this path" unless the spec is explicitly about that protocol.

Rules of thumb:

- Stable spec IDs are part of the public contract.
- A `depends_on` edge means a required dependency, not automatically a scary blocker.
- Red edge coloring should be reserved for broken references or active blockers; satisfied requirements should not alarm the viewer.
- Historical lineage is still useful evidence, but it should be visually quieter than active work.
- Large fan-out is structural pressure. Prefer semantic clusters or bounded split proposals over prose cleanup.
- When a node has reached a refinement plateau, do not keep rewriting it. Emit a split proposal or move to evidence/runtime realization.

When reporting an ontology check after a draft-to-node handoff, bind the result
to the successor's bytes. Use
[`ontology-ref-diff`](docs/project_ontology_context.md#compare-declarations-between-two-files)
to review dropped declarations against the selected predecessor and record any
intentional removals.

## Proposals and Runtime Realization

Proposals are not a parking lot. If a proposal introduces a new surface or process, close the loop:

```text
observe -> propose -> improve tools -> observe again
```

Use proposals under `docs/proposals/` for new semantics, governance rules,
viewer contracts, or runtime processes. Use runtime realization PRs when the
proposal already exists and the task is to register or implement its derived
surface or runtime evidence.

Before assigning a proposal ID, verify that the candidate is not already claimed
outside the current checkout. The minimum collision check is:

```bash
CANDIDATE_ID=0107

git fetch origin --prune
# If starting new proposal work, update main before allocation.
git switch main
git pull --ff-only
# If already on a task branch, rebase or merge origin/main before allocation.

make proposal-id
git branch -a --list "*${CANDIDATE_ID}*"
git worktree list | rg "${CANDIDATE_ID}" || true
rg "${CANDIDATE_ID}" docs/proposals docs/archive/proposal_sources tools/proposal_*_registry.json

# Check open PR metadata and changed proposal/source paths.
gh pr list --repo 0al-spec/SpecGraph --state open \
  --json number,title,headRefName,body,files \
  --jq '.[] | select(
    ((.title + " " + .headRefName + " " + (.body // "")) | test(env.CANDIDATE_ID))
    or any(.files[]?; (.path // "") | test("^docs/(proposals|archive/proposal_sources)/" + env.CANDIDATE_ID + "_"))
  )'

# If an open PR touches proposal registries, inspect its diff for the candidate ID.
for pr in $(gh pr list --repo 0al-spec/SpecGraph --state open \
  --json number,files \
  --jq '.[] | select(any(.files[]?; (.path // "") | test("^tools/proposal_.*_registry\\.json$"))) | .number'); do
  gh pr diff "$pr" --repo 0al-spec/SpecGraph | rg "${CANDIDATE_ID}" || true
done
```

This is an additional guard on top of `make proposal-id`: local files can be
clean while another worktree, remote branch, or open PR already carries the same
candidate ID. `git fetch` alone is not enough because it does not update the
checkout scanned by `make proposal-id`. If a collision exists, do not reuse the
ID and do not reserve an ID from chat history. Update from `main`, coordinate
with the active PR owner if needed, then allocate the next deterministic ID.

Useful patterns:

- Proposal first for new capabilities such as branch rewrite, conversation memory, metric packs, or standalone deployment.
- Runtime registry update when a proposal already has implementation artifacts.
- Evidence or trace contract update when a spec is implemented but not yet explainable to the graph.
- Proposal tracking is now a gate, not just an advisory report. A proposal PR must
  add the proposal markdown, source draft, and either runtime/promotion tracking
  entries or an explicit no-runtime classification. Run
  `make proposal-tracking-gate` before opening or merging proposal PRs.

## Evidence and Backlog

For consumer SpecDraft notebooks, use the bundled skill's Git storage contract:
preserve `CURRENT` and every published ancestor snapshot as a unit when tracking
the sketch. Draft status alone is not a reason to ignore it. Inspect historical
quotations and the intended destination before sharing; respect existing local
storage choices. Locks, incomplete writes and orphan revisions are not part of
the published chain. The SpecGraph checkout's own existing local sketch remains
ignored unless deliberately curated.

When investigating an external Product Workspace, distinguish the engine root
from its data root. `ROOT = Path.cwd()` selects existing `specs/nodes`, runs and
state; `TOOLS_DIR` selects installed core policies. Keep the standard layout
before proposing new path settings. Probe both first initialization and an
initializer rerun after execution: the initializer accepts an existing ordinary
`.worktrees/` directory, preserving its contents, but rejects a file or symlink
at that path (proposal `0227`). A successful trace/evidence command can
still report `unclaimed`/`untracked`; it does not establish an outer-code binding.
Keep deterministic-executor plumbing evidence separate from real agent behavior.

Current backlog classes have specific meanings:

- `add_verification_anchors`: the spec needs explicit tests, validators, or checks connected to its trace.
- `map_acceptance_evidence`: the behavior appears accepted, but the acceptance evidence is not mapped to the spec.
- `attach_trace_contract`: a spec needs baseline trace-plane representation.
- `attach_evidence_contract`: a spec needs evidence-plane representation.
- `attach_promotion_trace`: a proposal needs promotion trace linkage.
- `runtime_realization`: a proposal or spec has semantics that need a concrete derived artifact or registry entry.

Treat these as graph health signals, not generic todo items. If a backlog row is stale, suppress or reclassify it through policy and tests instead of ignoring it manually.

## Review Feedback Loop

Code review comments are process evidence. For each actionable review thread:

- Identify the root cause: brittle marker, missing validation, stale artifact, unclear contract, unsafe assumption, or missing test.
- Fix the immediate issue.
- Add a prevention action when reasonable: regression test, validator, policy rule, documentation rule, or agent instruction.
- Reply in the thread with what changed and how it was verified.
- Close the thread through GraphQL.

Use [tools/review_feedback_policy.json](tools/review_feedback_policy.json) as the vocabulary source.

When joining delivery evidence, keep each stage's observer execution environment
separate from its target environment and URI. A CI check of production HTTP
bytes does not establish production execution of the checking code. Preserve
native observer identity when projecting retained reports elsewhere.

For a delivery adapter, map each stable evidence/acceptance policy to an
identified intent atom, its production Specification and behavioral test.
Keep broad acceptance summaries as context. A successful test suite and a
well-formed report do not replace that mapping or establish independent
confirmation at every displayed pipeline stage.

When a tool gains an import dependency, check bootstrap in every CI job that
invokes it; installations in a preceding job are not shared. For jobs skipped
on PRs, verify the import path in a clean runtime-only environment as well as
checking the workflow's setup/install order. Unknown revision identity leaves
an evidence link unconfirmed, including local observations.

After extracting a tool dependency, exercise both direct CLI and file-based
imports in an isolated process and run the exact bounded producer target.
Combined pytest collection can hide missing import paths through another test's
global `sys.path` changes; it does not establish independent entry-point readiness.

For diagnostic metric comments, retain the underlying collection snapshots,
comparison, counting contract and run provenance. Aggregate deltas alone cannot
explain uncertain liveness or incomplete collection. Preserve available evidence
on collection failure and distinguish an uploaded artifact from a complete
measurement; see [Intent Atom metrics](docs/intent_atoms.md).

### Responding to SpecificationMetrics

Each SpecificationMetrics PR report needs a substantive author response in the
PR conversation, linked to that report. It informs design review even though
the numbers do not decide merge readiness.

1. Identify the reported base/head, collection status and counting contract.
   Explain missing or provisional evidence before interpreting deltas. Retain
   the linked reports when needed; never treat absent data as zero complexity.
2. Connect material changes in S/U, complexity and duplication to the actual
   functions and policies. Separate parsing/I/O mechanics from domain decisions,
   and consider the whole changed decision family, including extracted modules.
   Use the U location section and the full diff artifact to inspect changed sites.
   When repeated conditions form an ambiguous group, cite its net change and
   inspect both revisions before attributing it to a particular occurrence.
3. Make and explain a decision: defend the design with code evidence and explicit
   trade-offs, or identify a real defect, repair it and cite the commit and
   behavioral verification. If evidence is insufficient, say what is unknown
   and name the next check. A bare acknowledgement or "informational only"
   does not answer the report.
4. After a changed-head report arrives, update the response or post a linked
   follow-up for those revisions. A fix may precede its new measurement; label
   the old numbers as historical and do not claim an unmeasured improvement.

This is a review practice, not an automatic numerical merge gate. Do not create
Specifications to increase S, move code outside measurement scope, or split
files solely to lower a local number. A justified increase is acceptable; a
misplaced policy deserves correction even if extraction does not lower CC/U.

### Review Heuristics for Artifacts and Gates

Apply these checks systematically when reviewing supervisor, proposal,
evidence, viewer-surface, CLI, and quality-gate changes:

- **Presence is not readiness.** A file that exists, a non-empty field, or a
  generated JSON payload is not automatically usable. If a producer emits
  lifecycle states such as `ready`, `review_required`, `blocked`, `missing`,
  `verified`, or `in_progress`, verify that every consumer handles each state
  intentionally.
- **Prefer authoritative artifacts.** When a workflow can repair, retry,
  regenerate, promote, or finalize an artifact, confirm that consumers select
  the repaired, latest, promoted, or otherwise authoritative version instead of
  the first matching file.
- **Keep run state scoped.** Intermediate paths must be visibly run-local,
  task-local, or intentionally shared. Treat shared `runs/`, `.worktrees/`, and
  temporary artifact paths as review risks when parallel or later runs could
  overwrite or reuse them.
- **Model operator misuse.** Review likely human mistakes, not only malformed
  input data: wrong root, wrong run directory, wrong Make target, wrong flag, or
  confusion between shared and scoped artifact locations.
- **Enumerate gate failure modes.** Before calling a quality gate complete,
  list the ways the checked artifact can fail: missing, empty, malformed JSON,
  wrong shape, stale, non-authoritative, or explicitly not ready. Each case
  should map to an intentional code path or structured finding.
- **Trace producer semantics.** For files such as `producer_output.json` or
  generated viewer surfaces, inspect the producer code and tests for actual
  emitted values instead of validating only key names or schema shape.
- **Separate crashes from silent skips.** A crash is visible, while a silent skip
  can mask graph or evidence drift. Smoke/reporting tools should prefer
  structured findings and continued execution; label that work as robustness
  unless it fixes a masking bug.

## Capturing Lessons

Treat important project experience as a first-class contribution. When a PR, supervisor run, review thread, deploy incident, viewer integration, or graph diagnosis teaches a reusable lesson, record it in this file before the knowledge stays only in chat history.

Record lessons here when they are:

- repeated enough to become a rule of thumb;
- surprising enough that another contributor would likely repeat the mistake;
- important for PR stack handling, supervisor behavior, evidence mapping, viewer contracts, deploy, metrics, or graph semantics;
- a stable human-facing process convention rather than an agent-only instruction.

If the lesson changes how agents must behave, update [AGENTS.md](AGENTS.md) as well. If the lesson changes a machine contract, add or update the relevant policy, validator, test, or viewer contract instead of documenting it only in prose.

## Generated Artifacts

Generated runtime artifacts are local by default:

- `.worktrees/`
- `runs/*`
- temporary supervisor output

Do not commit generated files just because they exist locally. Promote an artifact only when it is intentionally curated as documentation, a fixture, or a published public bundle.

Important distinction:

- Local `runs/` is useful for SpecSpace/ContextBuilder and local diagnosis.
- Published artifact bundles are generated from the current repository state and deployed separately.
- If a viewer depends on a JSON surface, document its contract under `docs/*_viewer_contract.md` or a similarly explicit file.

## Viewer and External Consumers

SpecSpace/ContextBuilder should consume documented artifacts, not infer private implementation details.

When SpecGraph adds or changes a viewer-facing surface:

- Document the JSON contract.
- Include stable field names for the viewer.
- Keep unknown future statuses pass-through friendly.
- Prefer read-only overlays first; mutation flows need a separate proposal.
- Tell the viewer developer which artifact, endpoint, and UI behavior changed.

When evaluating the ontology Viewer skill, preserve the first rendered graph
before retries. Grade its package sources, foundation bindings and expected
definitions against the fixture. Keep input, SHA-256 and renderer diagnostics
distinct in the execution record.

Common viewer-facing surfaces include:

- `runs/graph_dashboard.json`
- `runs/graph_backlog_projection.json`
- `runs/implementation_work_index.json`
- `runs/metric_pack_*.json`
- `runs/spec_activity_feed.json`
- `runs/conversation_memory_*.json`

## DocC Documentation Sync

DocC is the hosted technical documentation surface, but repository Markdown
remains the canonical working documentation for contributors and operators.
When changing ordinary docs in a way that affects public technical guidance,
update the matching DocC mirror in `Sources/SpecGraph/Documentation.docc/`.

The synchronization contract lives in
`tools/docc_sync_contract.json`. It names documentation groups, the ordinary
source files, the DocC mirror pages, and required anchors that must appear in
all grouped files. Use this when adding a new documentation surface or changing
the terms that prove the surfaces still describe the same operational contract.

Run the gate before opening or merging documentation PRs that touch synchronized
surfaces:

```bash
make docc-sync
```

This gate is intentionally anchor-based rather than byte-for-byte comparison:
DocC pages can have different navigation and formatting, but they must preserve
the same operational facts, paths, commands, and boundary terms.

The hosted macOS DocC build and Pages publication run on stable GitHub releases
(`release: released`), not PRs or ordinary pushes. PR Python CI retains
`make docc-sync`. A release build checks out the event's exact SHA and publishes
`release-source.txt` identifying the tag and revision. Use Actions **Re-run jobs**
on the release run for retries; do not publish an unreleased branch manually.
Release publications share `github-pages` concurrency. Its environment must
permit the selected release tag; ordinary version tags match the tag policy `*`.
See [publishing instructions](docs/static_artifact_publish.md) before the first
release. This scheduling change does not turn a
skipped/cancelled historical DocC job into successful build evidence.

## SpecGraph product releases

SpecGraph uses [Semantic Versioning](https://semver.org/). The product version
lives in `src/specgraph/__init__.py`. The wheel and `specgraph --version` read
that value; the full native distribution comes from the same release commit.
Compatibility covers documented consumer commands, flags, exit codes and
published artifact contracts. Individual schema versions, ontology package
versions and dependency pins keep their own lifecycles.

During 0.x, use a patch for compatible fixes and a minor for new features or
incompatible changes; describe incompatible changes and migration in the release
notes. From 1.0, incompatible changes require a major bump.

1. Review the product version in a PR. The first tag can adopt the existing
   package version (`0.2.0`). Later stable releases must advance the version.
2. At the reviewed, tested commit, run `python3 tools/check_release_tag.py vX.Y.Z`
   with the intended tag. Create that tag on the **same full SHA**, push it and
   publish a stable GitHub Release from the existing tag. Never move a released tag.
3. Verify the release and DocC's `release-source.txt`. Native installations
   still use the tag's full **commit** SHA as `--revision`; a version alone does
   not identify an untagged development build.

## Metrics

Metrics should be treated as diagnostic plugins or metric packs, not as hard-coded truth. SpecGraph should preserve the distinction between:

- metric source: where the method came from;
- metric pack contract: machine-readable method definition;
- metric run artifact: one computed observation at one point in time;
- proposal pressure: human-reviewable follow-up, not automatic policy.

Draft metric sources can inform the graph without becoming operational scoring models. Use authority states such as `draft_reference`, `validated_reference`, `operational`, and `deprecated` when modeling maturity.

## Deployment

Static deploy is for public read-only artifacts, not for mutating the graph.

The intended shape is:

```text
SpecGraph CI
  -> build static artifact bundle
  -> upload to hosting
  -> SpecSpace reads via HTTP-backed provider
```

The FTP/FTPS hosting root for `specgraph.tech` is not the hosting account root. Use the configured website path, and avoid deleting the landing page while deploying artifact subdirectories.

Public artifact builds must preserve environment parity for external
observation sources. If local viewer surfaces depend on a sibling checkout such
as `Metrics`, the CI publish workflow must either check out the same sibling
source or explicitly classify the resulting gaps as deployment-environment
observation gaps rather than canonical product backlog. Do not let missing CI
siblings make the public `next_move` contradict the local graph state.

## Validation

Choose checks based on blast radius:

- JSON registry change: validate JSON and run focused supervisor tests.
- Policy or supervisor behavior: run focused tests plus `make test-supervisor`.
- New supervisor package code: run `make architecture-style` and focused tests.
- Viewer-facing artifact shape: rebuild surfaces and update or add contract tests.
- CI/deploy workflow: prefer a connection check or dry-run job before upload behavior changes.
- Broad graph marathon: run `make backlog` and `make next-move` after the stack lands.

Useful baseline:

```bash
make test
make test-supervisor
make architecture-style
make viewer-surfaces
make backlog
make next-move
```

## Practical Lessons

- Product workspace child IDs need an explicit namespace and structured migration
  history. Use `.specgraph/spec-id-policy.json` (for example, `prefix: ZEU-SPEC`);
  reserve alias keys and values as
  well as canonical, pending-review, and active IDs. A migration written only in
  Markdown cannot prevent the allocator from reusing a retired identifier.

- Brittle string markers are a common source of false evidence gaps. Prefer stable phrases, IDs, or structured anchors.
- Live trace tests that assert `implementation_state.status = verified` must control dirty-worktree inputs, usually by stubbing `git_status_changed_files`, because local edits to declared code or test surfaces legitimately produce `in_progress`.
- If generated artifacts show old data, rebuild the specific surface before assuming the viewer is wrong.
- If a review gate is approved after its candidate already landed through PR review, close the gate through a deterministic resolver path and clear scoped derived queue pressure before trusting `make next-move`.
- A `split_required` gate can come from a rejected candidate, not from already-oversized canonical content.
  In that case, preserve the atomicity-pressure evidence and route through split proposal mechanics instead
  of requiring the current canonical node to be oversized.
- When applying a split proposal to a cluster parent whose existing dependencies are legal only because
  they are declared cluster members, do not add the new refining child as another blocking dependency.
  The child `refines` edge is the structural lineage; adding it to `depends_on` can create a false
  atomicity violation.
- If `gh pr checks` reports no required checks after retargeting, verify PR state directly before merging.
- ContextBuilder often reads artifacts as raw passthrough; most data-shape bugs originate in SpecGraph, not the viewer.
- Do not let `tasks.md` become a parallel backlog. The graph should surface gaps itself.
- Conversation memory and raw exploration are inputs to graph work, but promotion into specs should remain review-first.
- Accepted risk is temporary. If review feedback is closed through `accepted_risk_recorded`,
  keep it as a watch item and revisit it when surrounding context changes, especially if
  the same root cause reappears or a viewer/CI surface starts consuming the affected contract.
- A PR that only changes docs can still be a feature PR if it changes the operational contract.

### Publisher-consumer path compatibility

A ready workspace binding can make the HTTP consumer require scoped run paths
while a standalone publisher test still accepts flattened files. Validate actual
publisher output through the pinned real HTTP consumer before publishing; do
not replace manifest/digest verification with a filesystem/HTTP-presence check.
Preserve bootstrap discovery and legacy aliases, test rejection with the legacy
alias still present, and distinguish a legacy-ready workspace from a valid
workspace binding. See `make workspace-bundle-consumer-smoke`.

### Readiness policy refactors

Before extracting a fallback into a specification, trace the current producer
and prove that its inputs can reach the fallback. The repaired handoff no-op
fallback became redundant once the repair-loop producer handled clean no-op
readiness itself; tests of artificial reports alone did not expose that overlap.
Keep readiness policy in the producer's specification and have downstream
handoffs consume the produced outcome.

Pass source facts into the policy and return a typed outcome. For candidate
repair readiness, `no_op_repair_loop` is an observation independent of `ready`:
findings can block a ready pre-SIB graph with no actions while its no-op flag
remains true. Preserve both projections. Use a boolean specification when all
successful alternatives have the same outcome, and test its optional trace.
Record confirmed redundant decisions and restored policy boundaries alongside
complexity measurements when evaluating refactoring pilots.

## Executor transcript diagnostics

Confirmed false warnings are defects. Register the source-bound observation
through the existing intent/proposal graph lanes with an affected contract,
reproduction, proposed fix and regression evidence. `.0al` remains a coordination
receipt; the graph record supplies the return path. Keep a prepared fix
review-pending until merged, and preserve the original run's meaning. The
[2026-10-29 diagnostic defect](docs/reviews/executor_diagnostic_defect_20261029/source.md)
is the first explicit application of this rule.

Historical human-readable executor stderr can include operator notes,
specification text and diffs alongside runtime logs. New Codex runs use JSONL
stdout events and an independent final-message file. Only native top-level
`error` and `turn.failed` messages are projected into diagnostics; the retained
stdout transcript is excluded from classification. Migration vocabulary alone is not evidence of a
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


## Informational policy measurements

Use the bounded [publication policy diagnostics](docs/publication_policy_diagnostics.md)
to distinguish proposed policy obligations from parsing and dispatch mechanics.
A complete AST inventory does not approve its semantic classification. Keep the
classification profile, source hashes and architectural locations in the report.
Report unclassified or changed sites as incomplete, with unavailable authoritative
counts; do not interpret missing evidence as zero.

Test collectors against an independent syntax corpus. Do not hard-code live
project totals or current classification completeness into blocking tests for an
informational report. CI artifacts belong to the current run's temporary directory.
Diff stable violation IDs as well as totals so removing an old violation cannot
hide a new one. Report classification-contract changes for review.


### Registered Specification reuse checks

Use [registered rule reuse](docs/registered_rule_reuse.md) to prevent a reviewed
Specification rule from reappearing as a registered procedural copy. Register
exact historical or explicitly labeled adapter-equivalent templates and production scopes explicitly; near matches and
LLM comparisons remain suggestions. Consume the catalog from the PR base and
verify report readiness and exact base/head revisions. Label first activation
bootstrap rather than claiming enforcement. Test the CLI adapter on the local
Bash as well as CI; empty arrays under `set -u` differ across supported versions.


Validate both the current base catalog and the proposed future catalog. A head
file's presence does not prove it is safe to become the next base. Compare the
base with the verified merge result, preserving raw PR-head provenance
separately: an older branch can lack a newly added base catalog without deleting
it from what would actually land. Regression tests must cover both distinctions.


Exercise blocking gates with an explicit known violation as well as a clean
change. Verify ready evidence, finding identity and intended rejection reason,
not only a nonzero process exit. Isolate synthetic fixture artifacts from
production measurements; label their summaries `production_metrics: false`.

When a stronger Specification replaces a partial check, do not register the old
partial check as an equivalent blocking template. Separate measured detection
gaps from negative controls; a passing smoke does not approve undetected code.

Register known non-equivalent partial predicates under `review_templates` when
there is reviewed source evidence. Preserve exact-copy precedence, keep these
warnings non-blocking, and expose their template ID and match basis. This does
not justify lowering the general similarity threshold for every rule.
