# SpecGraphKit · inspect a specification or suggest the next node

This optional Swift package inspects a local YAML file. It reads the same
[seed specification](../../../specs/nodes/SG-SPEC-0001.yaml) that defines its
lifecycle vocabulary. The root Swift package still builds documentation.
Python retains all Supervisor, lint, workspace and publication decisions.

## Try the reader

Run from the repository root with Swift 6.1 or later. The package targets
macOS 10.15.4 or later for the throwing `FileHandle` APIs in the query CLI.
The consumer trial covers macOS 15 and Ubuntu 24.04. This package uses
SpecificationCore 2.1.0 with tracing disabled. The initial SwiftPM build
may fetch dependencies and compile SwiftSyntax for its macros. The tests
use local files.

```sh
package=tools/swift/SpecGraphKit
swift build --package-path "$package" --force-resolved-versions --product s1-reader
bin="$(swift build --package-path "$package" --show-bin-path)"
export SPECGRAPH_KIT_READER="$bin/s1-reader"
"$SPECGRAPH_KIT_READER" canonical "$PWD/specs/nodes/SG-SPEC-0001.yaml"
```

The CLI takes an explicit mode and an absolute path ending in `.yaml`.
Supply a trusted local path. The caller selects the mode and authorizes
access. The CLI does not enforce workspace containment. Library callers can
pass bytes directly to `SpecNodeReader.inspect(_:filenameStem:mode:)`.

| Question | Where to look |
| --- | --- |
| What did the author write? | `fields` projects id, title, kind and status. Drafts also expose draft_status. Extra keys are ignored. |
| Is the value a known lifecycle status? | In `canonical`, compare `raw_canonical_status` with `canonical_status`. Inspect `effective_status` and its source. |
| Which required keys are absent? | `missing_required_fields` checks key presence under [0050](../../swift_typed_tooling_policy.json). Explicit null is present. |
| Does the draft have a matching identity? | In `draft`, `draft_identity` checks the filename stem, kind and string types of supplied statuses. Lifecycle stays `not_requested`. |

For example, omit `status` in a canonical document. The required-key check
lists `status`, the raw verdict is `unknown`, and Python's fallback yields
`stub` with source `default_missing`. An explicit null has no fallback.
A draft can use the string `draft` even though the canonical vocabulary
does not contain that status.

## S2 · Check a canonical status

[CanonicalStatusVocabularySpecification](Sources/SpecGraphKit/CanonicalStatusVocabularySpecification.swift)
answers one question. Does the supplied string exactly match one of the seven
names in `SG-SPEC-0001`? The reader applies the same rule to the authored and
effective strings. Trimming and the missing-key fallback belong to the reader.

| Authored YAML | Effective value | Raw verdict | Canonical verdict |
| --- | --- | --- | --- |
| `status: reviewed` | `reviewed` | known | known |
| `status: ' linked '` | `linked` | unknown | known |
| Key omitted | `stub` | unknown | known |
| `status: draft` | `draft` | unknown | unknown |
| `status: null` | no string | unknown | unknown |

Only an unknown effective canonical status adds this field to the JSON report.

```json
{"status_diagnostic": {"code": "unsupported_canonical_status", "field": "status"}}
```

Use `fields.id`, `fields.status` and `status_location` to locate the input.
Draft mode and parse failures leave the canonical check unrequested. The check
does not decide whether a transition to a known status is allowed.

Exit 0 means the reader produced a projection. A draft identity failure
or an unknown status is a result in that projection. Exit 2 indicates an
invocation, input or parse error. Both decisions then stay `not_requested`.
The reader rejects duplicate keys, YAML merge keys and multiple documents.
An alias value's location can refer to its anchor. A known status says
nothing about timestamps, formatting, lifecycle transitions or approval.

## S3 · Suggest the next node

Run from a stable SpecGraph checkout with the development Python environment
and Swift 6.1 or later. This pilot covers untargeted selection, including
queued work. It never starts an executor.

```sh
package=tools/swift/SpecGraphKit
swift build --package-path "$package" --force-resolved-versions --product s3-next
bin="$(swift build --package-path "$package" --show-bin-path)"
export SPECGRAPH_KIT_NEXT="$bin/s3-next"
python tools/specgraphkit_snapshot.py | "$SPECGRAPH_KIT_NEXT"
```

The [exporter](../../specgraphkit_snapshot.py) reads the workspace's
`specs/nodes/*.yaml` and checks declared input paths. Pass `--workspace DIR`
to inspect another trusted checkout. Keep the graph and both queue files
stable during export. The tool reads several files without locking them.
Supply the generated JSON with unique keys to Swift on stdin. The query
never follows input paths.

The exporter keeps the version 1 format when both queues are absent or
empty. A populated queue selects version 2. Both versions carry node facts,
UTC timestamps in microseconds, available input paths and two arrays.
Version 2 adds `queue_policy` with signal priorities and signal sets from
the exporting engine's Supervisor policy. Only selection fields from
`runs/refactor_queue.json` and `runs/proposal_queue.json` cross the boundary.
Each row needs a nonblank `spec_id` and `signal`. An omitted `status` defaults
to `proposed`. Refactor rows also need a unique nonblank `id` and
`work_item_type`. The optional `refactor_kind` defaults to an empty string.
The exporter omits cached `execution_policy`, free text and payloads.

The [query](Sources/SpecGraphKit/GraphNextQuery.swift) first considers
`graph_refactor` items in `proposed` or `retry_pending` state with a known,
ungated target. Retrospective and subtree shape signals take the proposal
route. An active proposal (`proposed`, `review_pending` or `pending_review`)
defers a direct update only for the same node and signal. Proposals never
run automatically. Eligible items sort by signal priority (default 9),
transitive dependency count, maturity, node ID and finally work-item ID.
As in Python, matching trims surrounding whitespace from the signal,
while the priority lookup uses the exact spelling from the queue.

When no direct item qualifies, Swift tries ancestor reconciliation,
ordinary refinement, then linked continuation. An active subtree shape or
lower boundary handoff signal in either queue suppresses linked continuation
for that node. Other nodes remain eligible. Swift ranks
ancestors and continuations by transitive dependency count and ordinary
candidates by incoming dependency count. Lower maturity and then ID break
ties. A blocking gate excludes its own node and remains in `pending_gates`.

| Observation | How to read it |
| --- | --- |
| `selected_id`, `selection_mode` | Both are null when no candidate qualifies. A suggestion grants no execution or write authority. |
| `selected_work_item_id` | Present only when a refactor wins. Its mode is `graph_refactor` or `split_refactor_proposal`. |
| `missing_dependencies` | Absent `depends_on` targets. A specified ancestor needs all direct targets present. Ordinary refinement requires ready dependencies. Weak linkage can prompt continuation. |
| `missing_inputs` | Declared files absent from the inventory. This warning alone does not veto the Python selector's choice. Check the inputs before acting. |

The query exits 0 for a report, including a null selection. It exits 2 with
a JSON error for an invalid snapshot, including populated version 1 queues.
The exporter exits 2 on malformed queues and unsupported inputs, reports
details on stderr and emits no snapshot. Use the Python Supervisor for
explicit targets, gate decisions and actual execution.

## S4 · Preview selection only after checking dependencies

Use `s4-preflight` to ask whether the Supervisor can reach the selection
step on this snapshot. Keep using `s3-next` to inspect even a cyclic graph.
Both commands read the same JSON from stdin. The optional preview leaves
the installed Python Supervisor in control of `--dry-run`, prompt creation,
execution and approvals.

```sh
package=tools/swift/SpecGraphKit
swift build --package-path "$package" --force-resolved-versions --product s4-preflight
bin="$(swift build --package-path "$package" --show-bin-path)"
export SPECGRAPH_KIT_PREFLIGHT="$bin/s4-preflight"
python tools/specgraphkit_snapshot.py | "$SPECGRAPH_KIT_PREFLIGHT"
```

The [preflight](Sources/SpecGraphKit/GraphSelectionPreflight.swift) checks
every component for `depends_on` cycles before looking at queue priorities.
It follows the snapshot's node and dependency order. A queue entry for an
unrelated node cannot override a cycle. Shared dependencies are valid.
Unresolved dependencies still appear under `missing_dependencies`.

| Exit | Meaning |
| --- | --- |
| 0 | Same observation as S3. A null selection means no eligible work. |
| 1 | `{"error":"dependency_cycle","cycles":[["A","B","A"]]}` lists the actual closed paths. No selection is attempted. |
| 2 | Invocation or input failed. Discard the result. |

Check the exporter exit as well. Discard interrupted or incomplete output
and verify the graph, queues and exporting policy before retrying. The
comparison assumes a stable trusted workspace. Dependency, work-item target
and input lookups use exact UTF-8 spelling, matching Python. The decoder
rejects two declared node IDs that compare equal as Swift strings because
the public diagnostics use string keys.
It covers the selection step in [RFC 0243](../../../docs/proposals/0243_swift_selection_preflight.md).
It cannot determine whether an executor may run.

### Switch the preview engine in one invocation

Use a trusted, stable workspace. Run the following from its root with
`supervisor` set to the absolute path of the engine's `tools/supervisor.py`.
For the second command use an operator-approved absolute binary path and
the **executable** SHA-256 from a trusted build record. A digest from an
untrusted workspace cannot establish which program is safe to run.

```bash
supervisor="$PWD/tools/supervisor.py"
python3 "$supervisor" --dry-run --selection-preview
# Set state to the state_sha256 returned above.
python3 "$supervisor" --dry-run --selection-preview --preview-engine swift \
  --preview-binary "$SPECGRAPH_KIT_PREFLIGHT" --preview-sha256 "$pin" \
  --preview-state "$state"
python3 "$supervisor" --dry-run --selection-preview --preview-state "$state"
```

Each command prints one JSON object. The first and last use Python. The
middle invocation runs a private temporary copy of the verified bytes
with just the snapshot on stdin and a 30-second timeout. The directory
and minimal environment provide isolation from accidental dependencies.
The executable still runs with your permissions. Use a trusted binary.
Python independently checks the exit and entire observation, including
queue work, gates, missing references and cycle paths. A disagreement
returns `preview_mismatch` with no candidate. There is no automatic retry.

Read `observation` on exit 0 (including a valid null selection) or exit 1
(cycle refusal). The envelope identifies the engine and SHA-256 values
for the snapshot, state, policy and optional binary. Exit 2 means discard
the result. Correct bad options or inputs before starting again.

Both engines recheck raw node YAML, both queue files including absence,
the exporting policy and the snapshot including declared input availability
before returning a result. A change invalidates the preview. Across calls,
pass `--preview-state` to require the same state. A stale result
(`stale_preview`) requires fresh inspection. A policy change also requires
a fresh process. These are point-in-time comparisons. Changes undone between
reads can escape detection. File contents of declared inputs do not affect
selection, only their availability does.

This inspection route accepts no execution, target, loop or approval flags.
Ordinary `--dry-run` still uses the original Python route and prints the
prompt. There is no persistent preference or permission to run a candidate.

### Preview the full Supervisor prompt

For an untargeted prompt on the same state, keep the variables from the
JSON example above. Choose one engine for this invocation only.

```bash
python3 "$supervisor" --dry-run --selection-engine swift \
  --preview-binary "$SPECGRAPH_KIT_PREFLIGHT" --preview-sha256 "$pin" \
  --preview-state "$state"
python3 "$supervisor" --dry-run --selection-engine python --preview-state "$state"
```

The selected engine supplies the verified node and optional work-item IDs.
The Supervisor binds them to its own node and eligible queue entry, then
computes the profile, context and prompt in Python without ranking the
whole graph again. The same cycle and no-work diagnostics apply. Output
is buffered until the graph, queues, selection policy and exported facts
are checked again after rendering. The state token covers selection inputs
only. It does not certify prompt templates or freeze the filesystem.

Use `--selection-engine` only with an untargeted `--dry-run`. Keep
`--selection-preview` and `--preview-engine` for JSON. A comparison failure
exits 2 with a diagnostic on stderr and no prompt. Inspect changed inputs
before retrying. Switch back explicitly to Python. Plain `--dry-run` retains
its existing Python behavior without the extra checks. Neither route starts
an executor or authorizes a write.

### Try the archive on a fresh runner

Run [specgraphkit-consumer.yml](../../../.github/workflows/specgraphkit-consumer.yml)
on demand or change the package sources, manifest, lockfile or consumer
workflow in a pull request. Each platform builds the pinned release product
at the tested Git revision. A second job with no checkout takes only the
producer's artifact ID, checks the revision and both SHA-256 digests, then
installs the sole member. The archive expires after one day. The digests
detect a transfer error within the run. They provide no publisher identity.

The consumer invokes `./s4-preflight < snapshot.json` with an empty
environment except for an unusable PATH. See the
[platform workflow](../../../.github/workflows/specgraphkit-consumer-platform.yml)
for the isolation commands, inputs and expected output. Read both consumer
logs for library dependencies, checksums, JSON and exits. Require a v1
selection, a v2 priority override, refusal of a disconnected cycle, refusal
of truncated input and a clean replay. An uploaded archive alone proves none
of these outcomes.

| Consumer | Dependency boundary |
| --- | --- |
| macOS 15 arm64 | Uses system Foundation and Swift libraries. The hosted image includes developer tools. A sandbox denies other executables and developer directories. A Mac without installed tools remains a separate check. |
| Ubuntu 24.04 x86_64 | Links the Swift standard library statically. Runs in a fresh offline container with OS libraries including libxml2, libcurl, libatomic and libstdc++. No Python or Swift commands are installed in that image. |

### Rehearse the proposed handover

1. Record the engine, policy, exporter and binary revisions, platform and
   hashes. Save the v1 or v2 snapshot digest and the pinned Python result
   on a disposable copy. Compare the proposed node, mode and work item,
   or the closed cycle paths. Treat a null selection and a cycle as valid
   decisions. Neither justifies trying another engine to find work.
2. Keep Python in charge until the owner reviews the evidence and approves
   a specific build, platform and operation under RFC 0243. The proposed
   change covers only selection in one untargeted `--dry-run`. Python
   still exports the graph and supplies the prompt, diagnostics, execution
   profile and all writes. Only one engine may supply the preview.
3. On a mismatch, interruption or invalid input, discard the preview and
   stop. Confirm the graph, both queues and policy are unchanged. Resolve
   any uncertain effects first. Restore the pinned Python route on the
   same state and reproduce the recorded decision. For changed inputs,
   export a fresh snapshot and start a new comparison. A future writer
   requires its own interrupted-write test.

## Compare with Python

Use the project's development Python environment and the executable above.

```sh
swift test --package-path "$package" --force-resolved-versions
python -m pytest -q -s tests/specgraphkit_parity.py tests/specgraphkit_selection.py tests/specgraphkit_preflight.py
```

Set all three executable variables as shown above. The [S4 comparison](../../../tests/specgraphkit_preflight.py)
checks the refusal paths against Python Supervisor dry-runs and compares
the two Swift commands on the same exported bytes. The [S3 comparison](../../../tests/specgraphkit_selection.py)
checks the current checkout and small graphs against Python's `pick_next_work_item`
and `pending_gate_actions`. It checks missing files directly against the
workspace and compares both queues before and after the query. Synthetic
cases exercise priority and deferral independently of local queue contents.
See the S3 milestone in
[RFC 0242](../../../docs/proposals/0242_staged_swift_migration.md).

The [comparison](../../../tests/specgraphkit_parity.py) runs explicitly.
It checks [RFC 0242](../../../docs/proposals/0242_staged_swift_migration.md)
examples against expected results and separate Python lint and next-move
observations. The S2 cases change only the top-level status on copies of
the seed. They check the selected ID on success and the Python rejection
message, Swift diagnostic, value source and location on failure. Python
renders null as `None` and true as `True` in its message. Swift preserves
the distinction between null and other non-string inputs.
The suite also compares four fields on temporary copies of the
checkout's spec nodes. The log identifies each example by digest and
reports the graph manifest digest. Controls exercise missing and changed
inputs and a simulated write. A before/after comparison detects persistent
file content changes in the test workspace. It cannot detect transient
writes or changes outside that directory.

Set `SPECGRAPH_BOOTSTRAP_LAUNCHER` to an absolute path to a restored
`specgraph-runtime` to use that engine for the two Python CLI calls.
The graph field comparison still uses the checkout's Python YAML loader.
Record both revisions when they differ. The [CI job](../../../.github/workflows/specgraphkit.yml)
uses the checked-out Python tools. The normal Python test suite can run
without Swift.

## Inspect graph health with Swift

From the checkout root, build the read-only pilot and generate input
from the canonical graph. Choose a target specification ID.

```sh
swift build --package-path "$package" --force-resolved-versions --product s4-graph-health
bin="$(swift build --package-path "$package" --force-resolved-versions --show-bin-path)"
snapshot="$(mktemp)"
PYTHONPATH=tools python tests/specgraphkit_graph_health_snapshot.py > "$snapshot"
jq --arg target SG-SPEC-0003 '{target: $target, nodes}' "$snapshot" | "$bin/s4-graph-health"
rm "$snapshot"
```

The executable reads a JSON request from stdin and returns the five topology
fields and the ordered missing dependency IDs on stdout. Invalid input exits
with code 2 and a JSON `error` field. The command works in an empty directory
after receiving the graph facts. The Supervisor continues to use Python for
its graph-health reports and all write decisions.

### Compare a target through Supervisor

Use a trusted absolute path to `s4-graph-health` and the SHA-256 recorded
for that build. The executable runs with your permissions in a temporary
directory. A matching digest identifies its bytes and does not sandbox it.

```sh
python tools/supervisor.py --target-spec SG-SPEC-0003 --observe-graph-health \
  --compare-swift --preview-binary "$SPECGRAPH_KIT_GRAPH_HEALTH" \
  --preview-sha256 "$pin"
```

Exit 0 returns a single JSON object with `comparison` set to `matched`.
Read `observation.topology` for the target ID, title, diagnostic outcome,
active subtree and excluded historical descendants. The ordered
`observation.missing_dependency_target_ids` list preserves repeated IDs.
A match can include missing dependencies. Python still computes the other
health signals and recommendations.

The response identifies the binary, policy and JSON snapshot by SHA-256.
Pass its `state_sha256` as `--preview-state` to repeat the comparison for
the same target, raw YAML files and policy. The Supervisor checks the
integrity of both work queues as in an ordinary observation. Valid queue
contents do not affect this token. The Supervisor rechecks graph inputs
and queue integrity before and after running Swift. Use a stable workspace
because changes reverted between reads can escape detection.

Exit 2 supplies no observation. Check the command syntax on stderr or
read the JSON error. For `stale_preview`, inspect the changed inputs and
start a fresh comparison. For `graph_health_mismatch`, read
`fields` to locate the disagreement. Compare the plain Python report
and the Swift query above on the same graph. No automatic
fallback occurs. Omit the comparison and preview flags to inspect the
ordinary Python report.
