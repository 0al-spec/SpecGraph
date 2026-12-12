# SpecGraph Intent Atoms v1

SpecGraph uses the SIB framework's freedom to choose an implementation-level
definition of an Intent Atom. The `specgraph-intent-atoms-v1` profile counts
only structured acceptance
criteria and explicitly declared `atoms.intents[]`. It is a local measurement
contract; it does not redefine SIB for other projects.

## Counting rules

- Each non-empty string in `acceptance[]` or `spec.acceptance[]` is one atom.
- Each mapping in `atoms.intents[]` or `spec.atoms.intents[]` is one atom when
  it has a non-empty `statement` string.
- If explicit intents are present, they are counted and acceptance items are
  retained as non-counted context. This prevents counting the same requirement
  twice when a spec carries both representations.
- Compound acceptance statements are not split. Repetitions are preserved;
  atoms in separate specs are not semantically deduplicated.
- Objective, scope, premises as standalone declarations, rationale, evidence,
  metadata, provenance, links, and other fields do not add atoms in v1.

The count is representation-sensitive. Splitting or merging YAML entries may
change the count without changing the underlying intent. The profile version
and digest therefore travel with every snapshot. An atom's presence says
nothing by itself about human authorship, review, approval, or verifiability.

## Snapshot CLI

Run the analyzer against an exact Git revision; it reads tracked YAML from Git
and does not check out or execute the historical revision:

```sh
python3 tools/intent_atoms.py snapshot --repo . --revision main
python3 tools/intent_atoms.py snapshot --repo . --revision HEAD \
  --output runs/intent_atoms_snapshot.json
python3 tools/intent_atoms.py snapshot --repo . --revision <commit> \
  --spec-root specs/nodes --output runs/intent_atoms_snapshot.json
```

The analyzer reads Git tree entries and blob contents directly. Archive
attributes such as `export-ignore` and `export-subst` therefore cannot omit or
rewrite evidence. A missing or non-directory `--spec-root` produces an
incomplete snapshot with a diagnostic; this is expected for historical commits
that predate the specification tree. The root is passed as a literal Git
pathspec, so option-like names cannot alter the Git command.

The `specgraph_intent_atoms_snapshot` artifact records the commit SHA, analyzer
and profile versions, profile digest, node kind, lifecycle status, provenance,
atom counts, source field and path for each atom, and diagnostics. The profile
digest is calculated from canonical JSON, so whitespace and key ordering do not
change it. Atom text normalizes CRLF and CR to LF and trims outer whitespace.
It reports `completeness: incomplete`
when malformed or ambiguous input prevents a trustworthy full count. A partial
subtotal must not be treated as the project's full `N_spec`.

The selected fields define v1 coverage. Specs with no supported declaration are
reported as zero-atom nodes with mode `absent`; this is a coverage fact, not a
claim that the node expresses no intent. Other semantic fields remain outside
the v1 count.

## Diff and history replay

Compare revisions using the same current analyzer and profile:

```sh
python3 tools/intent_atoms.py diff --repo . --base <base-commit> --head <head-commit>
python3 tools/intent_atoms.py replay --repo . --revision main --count 30 \
  --output-dir runs/intent_atoms_replay_example
```

Diffs match explicit atoms by node ID and atom ID. Acceptance entries and
explicit atoms without IDs match by node ID, origin, and normalized text;
changed acceptance text appears as a removal and an addition. Cross-node moves
and semantic rewrites are not inferred. A change between acceptance and
explicit-atom modes is called out in `diagnostics.mode_transitions` so source
representation changes are distinguishable from ordinary edits. Incomplete
input remains visible in the diff's completeness state and diagnostics.

Replay records the resolved tip SHA and the oldest-to-newest SHA list for up to
30 first-parent commits, including commits without spec changes. It writes one
snapshot per commit, one diff per adjacent pair, and a manifest into an empty
output directory. The manifest pins the exact history window, profile digest,
and analyzer source digest. To reproduce the window, use its recorded tip SHA
and commit count with the analyzer version recorded in the manifest. Its summary
includes accumulated additions, removals, modifications, and source-mode
transitions as well as the net atom-count change.

The metric-pack adapter advertises the versioned snapshot as an optional source.
A consumer may use it only when its completeness is `complete`, its `spec_root`
is `specs/nodes`, its analyzer and profile digests are present, and its commit
SHA matches the measured revision. The pre-existing `acceptance[]` binding
remains labeled as a `legacy proxy` for compatibility.

## Pull request report

GitHub Actions posts one informational Intent Atoms comment per pull request
after the existing `Python CI` workflow completes for a PR. Later CI runs update
that same comment. The report compares the PR's current base and head trees
using the analyzer from the trusted default branch. It resolves the PR from the
CI head SHA, fetches the target base and PR head as Git objects, and does not
consume CI artifacts or check out or execute PR-authored code while it has
permission to write comments. This also supports stacked PRs. An incomplete
comparison reports diagnostics and withholds atom counts. The comment is review
feedback, not a merge gate or the durable post-merge metric history.

## Declared proposal obligations

The same profile also counts a separate draft scope: tracked YAML declarations
under `docs/proposals`. A declaration lives beside its proposal as
`<proposal-name>.intent.yaml`, uses the proposal's stable ID, `kind: proposal`
and a descriptive lifecycle status, and lists explicit `atoms.intents[]` with
stable atom IDs and statements. For example:

```yaml
id: SG-RFC-0045
kind: proposal
status: draft
proposal_ref: docs/proposals/0045_conversation_memory_exploration_vault.md
atoms:
  intents:
  - id: CN-CAPTURE
    statement: The agent can save a short note during a conversation.
```

This is an author-maintained declaration of obligations in the proposal, not
an extraction from arbitrary Markdown. It does not classify the whole proposal
or establish approval, implementation or canonical acceptance. Its original
source material remains in the linked proposal/source archive. Proposal 0045
provides the first declaration with eight agent-authored draft obligations. Each
addition has an individual `contract_only` disposition in the documentation-only
declaration change; no new canonical Intent nodes or implementation claims are
introduced.

Use the existing analyzer with the separate Git root:

```sh
python3 tools/intent_atoms.py diff --repo . --spec-root docs/proposals \
  --base <base-commit> --head <head-commit>
```

The PR report shows **specification atoms** and **proposal obligations** in
separate sections; it never adds them together. Both use the same unchanged
v1 counting rules. Stable proposal/atom ID pairs allow text refinements to
appear as `modified`, even when the count stays the same. Proposals without
YAML declarations remain outside this coverage. A zero draft count therefore
means no countable declaration in this scope, not that the prose contains no
intent. `complete` describes processing of declared fields only.

This scope reads all tracked `.yaml`/`.yml` files under `docs/proposals` using
the same v1 rules, including its acceptance fallback. Sidecar naming,
`kind`, status and `proposal_ref` are authoring conventions rather than an
authenticated link or a new schema validator. Use explicit IDs for stable text
refinement; an omitted ID retains v1's text-based matching behavior.

The optional `--proposal-report` input to `intent_atoms_pr_comment.py` must
match the specification report's exact base/head revisions, profile digest,
analyzer version and digest, and use root `docs/proposals`. A mismatch withholds
that section's counts. An incomplete proposal snapshot likewise withholds
draft counts while leaving the specification result visible. The SIB adapter
continues to require `specs/nodes`; a proposal snapshot is not an accepted
canonical `N_spec` source.

The workflow uses trusted-default-branch tooling for both scopes. Before this
workflow update lands on the default branch, reports on its own PR still use
the earlier renderer. Verify the new hosted section on a later open PR after
the workflow lands; local rendering can already exercise the exact Git roots.

## Specification adoption and classic-code PR report

SpecificationMetrics provides a separate live source measure: **S** is the
count of distinct live or unknown Specification definitions and factory sites;
**U** is the count of current control-flow opportunities outside those
definitions. Report `S`, `U` and `S/U` together. A ratio is not a percentage or
a capped score. Confirmed dead specifications leave S; unresolved liveness
stays visible and makes the observation provisional. See the
[SpecificationMetrics counting contract](https://github.com/SoundBlaster/SpecificationMetrics/blob/main/docs/counting-contract.md).

SpecGraph records its source roles in `.specificationmetrics.toml` and
`scopes/specificationmetrics.toml`. Application is the default source role,
`tests/` and `tools/swift/SpecGraphKit/Tests/` have role `test`, and the
PR comment renderer has role `framework`. More-specific
roles override the root role. Unknown liveness remains counted because the
manifest uses `closed_world = false`.

After successful `Python CI`, the SpecificationMetrics PR workflow fetches the
PR's current base and head as Git objects, overlays the same trusted counting
contract onto both disposable source trees, and runs the CLI pinned to commit
`06307480e1ebe8a2ac1c855b77860c6a545c5676`. It does not run PR-authored code.
The comment updates one marker-owned PR comment with S, U, S/U, liveness counts,
and supplementary Python SLOC, CC, Cog, and cross-language clone deltas from
Radon 6.0.1, complexipy 8.0.1, and jscpd 5.0.11. The source cohort comes from
the versioned manifest, so tests and the report renderer do not affect these
measurements. Unknown liveness or failed supplements are labeled in the report;
the comment is informational and does not gate merge readiness.

The pinned CLI also renders a section for changes in U. Added locations link
to the PR head and removed locations to the base, with one-based line and UTF-8
byte column. A commit link requires matching Git blob bytes. Repeated identical
conditions with a change in multiplicity appear as an ambiguous group. The
comment shows up to 20 locations within a 12 KB row budget. The full
`opportunity_changes` object is in `diff.json`. The summary labels the ambiguous
groups' contribution separately and shows the total calculation, for example
`Total ΔU: 23 − 2 + (+0) = +21.`, using all locations before display truncation. Source
locations are collapsed under a spoiler while the totals remain visible.

A separate collapsed Python function table shows metric-changed and unmatched
functions, up to five CC and five Cog rows. Only the same path and unique
reported name provide structural correspondence. Unmatched values and deltas
remain unknown; possible moves and renames never receive a zero baseline.
Edits with unchanged scores are not detected. Full observations remain in
`diff.json` under `function_changes`; scores are not a combined quality rating.

After merging an upstream SpecificationMetrics change, prepare its SpecGraph
pin update as part of the same delivery follow-up. Update the full SHA in CLI
installation, provenance and these guides together. The consumer PR still
requires its own CI and review; verify hosted output on a subsequent open-PR
event after it reaches the default branch.

The comment links to the actual collection run and its `specificationmetrics-pr-*`
artifact, retained for 30 days. Download it from that run's **Artifacts** section
(GitHub access is required). The artifact contains `before.json`, `after.json`,
`diff.json`, `provenance.json`, `collection-config.toml`, and `scope-manifest.toml`.
The provenance binds the PR base/head, collection run and attempt, upstream
Python CI run, analyzer commit, and checked-out trusted tooling revision.
Source snapshots, installed tools, and environment dumps are not uploaded.

The complete collection JSON retains per-file/per-function complexity,
clone locations, Specification liveness entries, and parse/marker/scope
diagnostics. The comment reports diagnostic counts and review-required flags
without echoing source-derived messages. `S` includes live plus unknown
Specifications; unresolved liveness keeps the primary metric provisional.
Missing diagnostic fields are shown as unavailable rather than clean.

Evidence upload runs even after collection fails, preserving whichever named
files exist. Artifact presence does not imply completeness: inspect the files,
their collection and supplementary statuses, and diagnostic entries. A failed
collection does not publish a new success summary; an existing PR comment can
still describe an older revision, so compare its revision IDs. Raw reports from
older runs cannot be recovered retrospectively if they were not retained.

Counting rule v9 added transitive discovery of module-level Python Specification
subclasses and recognition of resolved class bases as runtime uses. This corrects the native BDD family omitted by v8. On unchanged
SpecGraph `b86895c9`, the correction changes S from 100 to 106, U from 10,093 to
10,073, and unknown liveness from 1 to 0. These are analyzer corrections, not
application refactoring gains. Preserve previous artifacts and start a new
contract baseline; normal collection comparison rejects different contracts.
See the [inheritance audit](https://github.com/SoundBlaster/SpecificationMetrics/blob/4650728d33d79e75e1eaa2470ec26ec9b0338e5a/docs/python-inheritance-counting-audit.md)
for the exact snapshot, supported ancestry subset and regression coverage.

Counting rule v10 adds resolved Python `PredicateSpec[T]` factories. On the
same SpecGraph revision `4add3afe`, this analyzer change raises S from 127 to
130 with U at 10,676 under both rules. Counting rule v11 updates the Swift
grammar. Preserve historical v10 results.

Counting rule v12 can identify the construction and direct evaluation of a
Swift Specification in a conventional SwiftPM target. The rule must have a synthesized zero-argument
initializer and no instance storage. The caller passes a plain value of
the same explicit type and uses the result in a Boolean context. Construction alone or passing a method
reference to `map` or `filter` leaves usage unknown. An imported overload
could ignore that method. A resolved call is source evidence. Execution
still needs a test or runtime observation.

In the [S2 report](https://github.com/0al-spec/SpecGraph/pull/943#issuecomment-7659640761)
for [RFC 0242](https://github.com/0al-spec/SpecGraph/blob/main/docs/proposals/0242_staged_swift_migration.md),
v11 had no Swift liveness resolver. On the same snapshot `bb7e2561`, v12
also leaves one unknown because the caller passes a method reference.
Both count S = 174 and U = 11,405. Applying the new test scope separately
removes five guards in `SpecNodeReaderTests.swift` from U, giving 11,400.
The S2 reader now applies `CanonicalStatusVocabularySpecification` directly
in `statusVerdict` for both raw and effective strings. Both the helper and the
evaluator use `Swift.String` so a file-local alias cannot change the meaning
of the input type. The evaluator returns `Swift.Bool`. This resolves the
unknown with S and U unchanged under the new scope. The parity suite
checks that missing, invalid and valid statuses keep their verdicts.
Recollect both sides under one pinned contract and keep historical results.

### Verify an analyzer rollout

The report workflow checks out the trusted default branch. A PR that changes
the analyzer pin can therefore still receive a report from the previous
analyzer before that PR merges. The first hosted verification must use a later
open PR after the new workflow has reached the default branch. Push-only CI and
reruns for merged PRs do not produce a new PR measurement.

For that verification, download the linked artifact and check all six named
files above. Bind `provenance.json` to the repository, PR base/head, upstream CI
run, collection run/attempt, trusted tooling revision and expected analyzer SHA.
Check counting rule v12 in both collection reports, matching collection contracts,
complete collection/supplementary statuses, and primary diagnostics. Verify that
the comment describes the same revisions and values as those JSON reports.

A documentation-only verification PR should leave application S, U and classic
metrics unchanged between its base and head. That proves collection consistency,
not business correctness. Compare counting-rule versions separately on the same snapshot and retain
the historical reports.
