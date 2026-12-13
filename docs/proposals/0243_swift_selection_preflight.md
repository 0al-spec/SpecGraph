# Check the graph before previewing a selection in Swift

RFC: SG-RFC-0243

Status: Draft

[Source and reproduction](../archive/proposal_sources/0243_swift_selection_preflight.md) ·
[Draft obligations](0243_swift_selection_preflight.intent.yaml) ·
[Graph registration](../reviews/0243_swift_selection_preflight/graph-links.json)

## Decision requested

Should Swift eventually supply the **selection preview** for a single
untargeted Supervisor `--dry-run`? Evaluate only the step from validated
graph and queue inputs to a proposed node or a reason to stop. The
[Supervisor skill](../../.codex/skills/specgraph-supervisor/SKILL.md) and
operators using this command still need the Python execution profile,
prompt and diagnostics. Leave those responsibilities in Python.

The first implementation is an optional, read-only comparison under
[0050](0050_swift_typed_tooling_lane.md). Python remains the sole operating
route. Merging this draft or obtaining matching results does not switch the
route. The SpecGraph owner decides on handover after independent review
under [0242](0242_staged_swift_migration.md) and
[SG-SPEC-0003](../../specs/nodes/SG-SPEC-0003.yaml).

## Why a separate check?

A cyclic graph can still be useful to inspect. The S3 query tolerates
cycles during traversal. The Python Supervisor checks the entire graph
before choosing work. In a local trial, adding a self-dependency to
`SG-SPEC-0068` made the query recommend that node for reconciliation while
the Supervisor stopped. The rules are explicit in
[INV-003](../../specs/nodes/SG-SPEC-0001.yaml) and
[EDG-002](../../specs/nodes/SG-SPEC-0023.yaml). Preserve both the raw
inspection query and the refusal to preview a selection on a cycle.

## One operation for comparison

1. Use a stable trusted workspace. The [snapshot exporter](../../tools/specgraphkit_snapshot.py)
   may read `specs/nodes/*.yaml`, the two local queue files under `runs/`
   and the exporting engine's pinned Supervisor policy. It checks file
   availability for declared inputs inside the workspace. A malformed queue
   stops export. An absent queue is empty. Record the exporter, comparator,
   engine and policy revisions and the snapshot SHA-256 outside the graph.
2. Feed that single immutable snapshot to a separate `s4-preflight` command
   on stdin. Use the existing v1 and v2 contracts. The command reads no
   workspace paths. Check **all** declared `depends_on` edges between known
   nodes before applying any queue priority. Preserve node and dependency
   order for diagnostics. Missing references stay visible as missing
   dependencies. A shared descendant in a DAG is valid.
3. If the graph passes, use the existing S3 query once. Compare the selected
   ID, mode, optional work-item ID, pending gates and missing dependencies
   and inputs with the independent Python observations. An empty selection
   is a valid result. A proposed node conveys no execution permission.

| Input | Required outcome on stdout | Exit |
|---|---|---|
| Healthy graph with or without queues | Existing S3 observation, including any blocked gates | 0 |
| Self-edge, multi-node cycle, or a cycle outside the preferred branch | `{"error":"dependency_cycle","cycles":[["A","B","A"]]}` with the actual closed paths in Python traversal order and no candidate | 1 |
| Unreadable or unsupported snapshot | Explicit input error without a candidate | 2 |

The JSON diagnostic is specific to the comparison tool. Preserve the
existing Python CLI's human-readable diagnostics and exits. For the cycle
case compare paths and refusal, including when a direct refactor would
otherwise win. Exercise a disconnected cycle, an inactive queue entry,
a blocked target, a missing dependency and a shared dependency. Run a
truncated-input control. A failed exporter, interrupted pipe or incomplete
output invalidates the comparison.

## Permissions and recovery

- Allow only local inspection output. No executor, explicit target, loop,
  authorization, approval, canonical mutation, queue write, retained
  run record, admission or publication is in scope. Keep the raw
  `s3-next` interface and all installed routes unchanged.
- Repeat the comparison on a disposable copy. Confirm the original graph
  and queue digests after interruption. Discard partial output. If any
  input or policy changed, take a fresh snapshot. If effects are uncertain,
  stop and reconcile before retrying. Reproduce the previous decision
  with the pinned Python implementation on the same state.
- Keep the operation unresolved on any unexplained mismatch. Before a route
  change require explicit owner approval, consumer checks on clean macOS
  and Linux installations, and a tested return to the pinned Python route.
  An operation with persistent effects needs its own state contract, sole
  writer and interrupted-write recovery trial. This comparison cannot
  establish those guarantees.
