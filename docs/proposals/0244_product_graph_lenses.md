# Product Graph Lenses

RFC: SG-RFC-0244

Status: Draft

[Source](../archive/proposal_sources/0244_product_graph_lenses.md) ·
[Intent atoms](0244_product_graph_lenses.intent.yaml) ·
[Graph registration](../reviews/0244_product_graph_lenses/graph-links.json)

## Start with the question

A developer selects “Choose the first open road”. A test passed yesterday.
Does that tell us what today's application returned? How much of the
implementation has a specification? Can we explain why the rule ran?

Keep the same product, revision and selected criterion. A **lens** is a
named, versioned question over that graph with an explicit source, scope
and interpretation. A person in SpecSpace and an agent in Supervisor
should be able to inspect the same answer, including a reason when the
source cannot answer. Layout arranges the graph. A filter restricts the
visible set. Neither changes the measured population.

| Lens | Question | Minimum source | Honest gap |
| --- | --- | --- | --- |
| SIB | Where does the specification–implementation balance need review? | A scoped metric-pack snapshot | Only a workspace score exists |
| Runtime | Which executions were observed in this window? | Bound observations with declared coverage | Collector absent or coverage unknown |
| Conformance | Did the observed decision, input and result agree for this criterion? | A retained operation and its verifier report | Missing input event |
| Economics | What was spent on verification? | Usage, price basis and scope | Only an effort proxy exists |

These are example questions. A project may add a lens without adding a new
node kind or a new field to every specification. Multiple lenses may use one
source. One lens may need several sources.

## Proposed read contract

A versioned descriptor names the question, supported subjects, allowed
source kinds and versions, required inputs, units, interpretation and
drill-down capabilities. Select registered readers by ID. A descriptor
cannot supply executable code, arbitrary paths, network endpoints or style
expressions. The host chooses allowed readers and presentation.

A request pins workspace, full graph revision, lens ID and version,
subject and source selection. A subject can be a workspace, node, edge
or criterion. Preserve the graph's own identity for each. A positional
criterion pointer needs its exact node, revision and declaration digest
([0240](0240_criterion_evidence_lookup.md)). Runtime queries additionally
bind environment, build and time window. Keep implementation revision
separate from graph revision. Resolve a moving source once per read.
Return its immutable reference or observed bytes digest and scope.

For the same pinned inputs the inspector and Supervisor read the same
ordered rows. Key caches by the entire request and resolved source identities.
A different window, revision or source invalidates that answer. Rendering
a cached historical snapshot must display its original basis. Late
responses cannot replace a newer selection.

Example of a proposed **projected** response fragment with synthetic aliases.
The aliases stand for pinned inputs in a fixture. The existing pack files
keep their own schema.

```json
{
  "lens": {"id": "balance", "version": 1},
  "basis": {"workspace": "demo", "graph_revision": "G1", "snapshot": "M1"},
  "subject": {"kind": "workspace", "id": "demo"},
  "state": "available",
  "source": {"kind": "metric_pack_runs", "metric_pack_id": "sib", "run_status": "computed"},
  "values": [{"metric_id": "sib", "score": 0.82, "unit": "score"}],
  "gaps": [],
  "canonical_mutations_allowed": false
}
```

The same request for a single node without a node binding returns
`unavailable` with reason `scope_mismatch` and no node value. The inspector
may show the workspace score separately. Copying it onto every node would
invent evidence.

| Proposed row state | Interpretation |
| --- | --- |
| `available` | Pinned required inputs resolve. An observed zero or violation can both be available. |
| `partial` | A bounded subset is usable. Identify excluded inputs and suppress unsupported totals. |
| `unavailable` | A required source, supported reader or matching scope is absent. Name it. |
| `stale` | The known basis has changed. Show historical provenance separately. |
| `invalid` | Conflicting identities, malformed inputs or an integrity failure prevent interpretation. |

For each row preserve producer status, authority, limitations, source
locator, observation time when supplied, and missing inputs. Unsupported
versions cannot produce a positive answer. Preserve unknown source statuses
for inspection. Resolve integrity before freshness, then scope and required
inputs. Keep runtime outcome, review state and evidence admission independent
of row availability. An absent request creates no measurement.

## SIB as the first compatibility case

Use the [metric-pack registry](../../tools/metric_pack_registry.json) and
[viewer contract](../metric_pack_viewer_contract.md). Join the pack index,
adapter index and run snapshot only on a compatible source basis. Check
`metric_pack_id` and the run's input snapshot. A `::latest` label alone is
insufficient to identify a historical run. Preserve gaps, drift, authority
and the producer's threshold provenance. A registry listing alone provides
no computed values.

| Registered pack | Existing hint | What stays visible |
| --- | --- | --- |
| `sib` | `compact_balance` | `sib` score and status at their reported scope, subject to the existing policy |
| `sib_full` | `extended_diagnostic` | `sib_eff_star` before implementation and `defect_balance_at_root` after a defect, with their different inputs |
| `sib_economic_observability` | `economic_observability` | `node_inference_cost` and `verification_cost`, with units, usage and pricing provenance or an explicit proxy label |

A hint suggests presentation. Draft packs retain
`not_threshold_authority`. An uncomputable value stays a gap, even when a
neighbouring metric is healthy. Never infer a specification defect, adjust
policy or invent a cost from a signal. Supervisor may identify a question
for review with the same source references. The lens does not enqueue work,
publish a node or mark tests verified.

This extends the [derived metric boundary](../../specs/nodes/SG-SPEC-0021.yaml),
[metric-pack architecture](0043_metric_pack_plugin_architecture.md) and
[telemetry overlay](0018_telemetry_evidence_plane.md). Keep the canonical
graph independent of collector availability and store raw events outside it.

## Four proposals, one product walkthrough

1. This contract defines the question and the shared answer.
2. SpecLink's *SpecLinkOpenTelemetry* proposal covers opt-in diagnostics
   for a route operation and the separate evidence journal.
3. SpecGraph's *Runtime evidence for a criterion* proposal binds retained
   observations and reports to the exact declaration.
4. SpecSpace's *Product lenses and runtime inspector* proposal switches
   questions in place and opens a selected run.

A reviewer can start with recorded pack snapshots offline. Runtime is the
first end-to-end integration candidate. A live backend is optional.

## Acceptance for a future pilot

- Inspect the same graph at G1 with a workspace SIB value, an uncomputable
  full pack and an economic proxy. Compare the UI and agent answers, scopes,
  units and missing inputs. Neither consumer recomputes the formulas.
- Bind a route to a criterion. Switch SIB → Runtime → Conformance → SIB
  without changing the selection, viewport or graph bytes. Withhold the
  node score and keep the workspace value labelled. Repeat with an edge
  lacking attribution. Do not infer traffic from its endpoints.
- Supply a fourth, project-defined descriptor using an existing reader.
  Reject an unknown reader safely. No change to canonical graph schema.
- Replace M1, change the graph revision, omit a source and corrupt a
  digest in separate controls. Distinguish historical, unavailable and
  invalid inputs. An earlier async result cannot repaint G2.
- Compare a fresh observation, no covered window, a genuine zero and a
  gap. None grants admission. Review whether a common set of row states
  is sufficient before committing any wire format.

This draft registers review work only. It ships no reader, executable
descriptor, dashboard, gate or automatic mutation.
