# Compare a reported call with one scenario step

RFC: SG-RFC-0246

## Status

Draft

[Source and reproduction](../archive/proposal_sources/0246_scenario_observation.md) ·
[Intent atoms](0246_scenario_observation.intent.yaml) ·
[Defect observation](../reviews/0246_scenario_observation/defect.json)

## Question and scope

Did the report identify the consumer as the caller at the requested
site, with a separate witness for the effect in that same operation?
A count of writes alone cannot answer that question. Add an optional
observation under [SG-SPEC-0003](../../specs/nodes/SG-SPEC-0003.yaml).
The existing structural report and reconciliation keep their meaning.

## Inputs

Add `--scenario-obligation FILE` and optionally `--scenario-observation FILE`
to `--observe-graph-health --target-spec ID`. Use separate JSON objects
with integer `schema_version` 1 and exactly the fields below. Use nonempty, unpadded strings for identifiers and labels.

| Input | Other required fields |
| --- | --- |
| Obligation | `spec_id`, `node_sha256`, `scenario_id`, `step_index`, `actor`, `call_site`, `effect` |
| Observation | `obligation_sha256`, `operation_id`, `actor`, `call_site`, `effect`, `source`, `witness` |
| Nested witness | `operation_id`, `effect`, `source` only |

Use the exact bytes of the target YAML and obligation JSON for their
respective SHA-256 digests. Resolve a unique scenario by ID in
`specification.bdd_scenarios` and a zero-based index in its `steps`.
The operator supplies the interpretation of that step. For example,
`SPECLINK-MAP-0028-GLOBAL` step 1 requires the consumer to call the
function directly. The checker cannot infer this mapping from prose.

## Result and limits

For a valid graph-health request, reject an unreadable or malformed
obligation with exit 1. With a valid obligation, emit a sibling
`scenario_observation` with `state`, `findings`, `trust: provider_reported`
and `admission: not_evaluated`. Both advisory states exit 0.

- Return `review_gap` for a stale or unresolved binding, absent or invalid
  observation, or any mismatch below. Report the first reason in `findings`.
- Return `reported_match` only when the exact target, scenario, step and
  obligation bind, the actor, site and effect agree, and the witness
  reports the same operation and effect under a distinct source label.

An adapter callback that produces the expected write leaves a gap for
a direct consumer call. A report of a direct call with a passive adapter
and a separate matching witness can yield a reported match. Timing alone
cannot identify the caller. Different labels cannot establish source
independence. The checker neither instruments the application nor verifies
the provider's account. No result certifies runtime safety, covers another
step or hidden path, approves a criterion or changes canonical state.

The [regressions](../../tests/test_supervisor_scenario_observation.py)
exercise these controls. Without either option the original report stays
unchanged. Review the [implementation](../../tools/scenario_observation_spec.py)
against these cases before closing the defect.
