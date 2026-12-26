# Runtime evidence for a criterion

RFC: SG-RFC-0245

Status: Draft

[Source](../archive/proposal_sources/0245_runtime_criterion_lens.md) ·
[Intent atoms](0245_runtime_criterion_lens.intent.yaml) ·
[Registration](../reviews/0245_runtime_criterion_lens/graph-links.json) ·
[Product Graph Lenses](0244_product_graph_lenses.md)

## Two questions about one operation

The first open road was the coast. The application returned the coast.
A separate observation says the response builder received the valley.
The Runtime lens can show a recorded operation. The Conformance lens must
point to the consumer input discrepancy even if a trace ends normally.

This is a proposed read-only profile of the
[EvidenceProvider boundary](0226_traceability_evidence_providers_and_svc.md)
under [SG-SPEC-0017](../../specs/nodes/SG-SPEC-0017.yaml). It reuses
[criterion lookup](0240_criterion_evidence_lookup.md) and the
[retention workflow](0234_verification_workflow.md). Today's C2c reader
understands retained Cucumber observations. It cannot interpret SpecLink
route journals or arbitrary OpenTelemetry exports as Cucumber results.

## Start from an exact declaration

Use the [route fixture](https://github.com/0al-spec/SpecLink/tree/7cb23c31ad0f95db86bb60ac704383939e743712/Examples/Route)
and its Observed passport and plan. Pin these inputs in a synthetic review
fixture.

| Field | Fixture |
| --- | --- |
| Workspace, node, scenario | `route-demo`, `DEMO-SPEC-0001`, `DEMO-ROUTE-001` |
| Upstream SpecLink commit | `7cb23c31ad0f95db86bb60ac704383939e743712` |
| Node file SHA-256 | `3ac2eca00e1f6aa0b36124ae80c7ff3e61d6096c3dbb83c425efc1a68bff83cf` |
| Proposed criterion address | `/acceptance/0` on those bytes only |
| Passport and binding | `fp.demo.route@0.4.0`, `deterministic-selection`, `selection-binding` |
| Profile and required scope | `first_available_v1`, `observed_use` |

RFC 0240 requires a Git repository root. To prepare the declaration for lookup,
export `Examples/Route/Workspace/` from the upstream commit into a separate,
empty Git repository. Commit its contents with `specgraph.project.yaml` and
`specs/` at the root. Check the SHA-256 of the committed
`specs/nodes/DEMO-SPEC-0001.yaml` blob against the table. Retain that commit
and record its full ID as the declaration revision alongside the upstream
commit, source path and digest. Use the separate repository as `--workspace`
and its pinned declaration revision as `--revision`. Recreating a commit from
identical files can yield a different revision.

The passport's contract locator names a scenario and node digest. Its
criterion also mentions unchanged input, addressed separately in the YAML
at `/acceptance/1`. **The fixture has no reviewed pointer binding.**
Require a versioned, retained mapping before reporting a criterion result.
It must name the declaration, exact passport and plan digests, criterion,
binding, required scope and the limited claim “first passable open route
or no route”. Without it report `missing_binding`. Refuse ambiguous mappings
and stale pointers. Require its own evidence for the unchanged-input
criterion. A title, matching scenario ID or span attribute is insufficient.

## Proposed adapter

1. Resolve the exact declaration inside the selected workspace. Read
   matching retained run records via 0240. Preserve its `found`,
   `not_found`, `incomplete` and per-run findings. Keep attempts distinct.
   A missing registry entry differs from a missing registered file.
2. Extend retention with an explicit, versioned SpecLink provider reference
   alongside the existing providers. A terminal record would reference a
   run-local manifest by path and digest. That manifest binds the mapping,
   plan, passport, execution revision, build digest, environment, run ID,
   operation ID, profile, scope, observation bytes and verifier result.
   Reject escaping paths, digest conflicts and mismatched producer versions.
   Never scan unrelated directories or choose a run by timestamp or success.
3. Read the explicitly selected operation. Use the provider's typed result
   and check the bound inputs. A retained historical report remains labelled
   with its basis when current rechecking is unavailable. The current
   [SpecLink controls](https://github.com/0al-spec/SpecLink/blob/7cb23c31ad0f95db86bb60ac704383939e743712/Tools/check-use.sh)
   check negative cases via exit codes and stderr. A machine-readable finding
   with a reason and failing boundary is a **future prerequisite** for those
   rows. Do not parse stderr or infer a mismatch from exit code alone.
4. Correlate optional diagnostics by an explicit operation-to-trace reference
   from that run and build. A trace can contain multiple operations. Check
   the recorded span association. Suppress unverified links and report the
   gap separately. Keep raw trace payloads and journal contents out of graph
   YAML and public bundles.
5. Return the same RFC 0244 rows to Supervisor and SpecSpace. Keep identity,
   provenance and available drill-down references. Preserve historical and
   current status separately. Keep the existing
   [admission decision](0225_tests_verified_evidence_admission_plan.md)
   independent. Reading a lens never runs a test, calls an agent, issues a
   receipt or changes `tests_verified`.

## Review fixture

Proposed fragment for one bound synthetic operation. The caller also
receives the pinned basis, subject and source references specified above.
This is an expected result, not a captured execution.

```json
{
  "lens": {"id": "conformance", "version": 1},
  "state": "available",
  "operation_id": "route-A",
  "scope": "observed_use",
  "outcome": "mismatch",
  "finding": {"boundary": "consumer_input", "expected": "coast", "observed": "valley"},
  "trace": {"state": "unavailable", "reason": "not_sampled"},
  "trust": "provider_reported",
  "admission": "not_evaluated",
  "canonical_mutations_allowed": false
}
```

Only report `not_sampled` with an explicit sampler decision. Otherwise
the reason is unknown. These fixture values are allowed for synthetic
roads only. Use the passport and presentation allowlists in other domains.

## Acceptance matrix for the proposed profile

| Independent control | Expected interpretation |
| --- | --- |
| Original route without pointer mapping | Show scenario context and `missing_binding`. Neither acceptance row inherits a verdict. |
| Reviewed mapping, coast → coast → coast, no trace | Consistent observed use for the mapped claim. Show missing diagnostics. |
| Coast → valley → coast | Available finding at consumer input. Preserve the returned coast. |
| Trace present, consumer event missing | Missing evidence. No fallback to `output_agreement`. |
| Journal removed after report generation | Historical result visible, recheck unavailable with the missing locator. |
| Different build, mixed event references or digest conflict | Reject the join as invalid. Keep each operation separate. |
| Same pointer on edited declaration | Historical row remains tied to the old revision. Current row is stale until rebound. |
| All roads closed with explicit no-route return | Valid no-route case. A missing terminal event stays a gap. |
| Supervisor stale preview, zero released bytes | Expected refusal under the Supervisor profile. A leaked byte contradicts it. No execution claim. |

Count unique operations in a declared window and delivery scope. Show
coverage and the measured denominator. A genuine zero needs a complete
population for that window. Sampling, unavailable collection, duplicate
events, missing runs or partial retention cannot establish zero use.
Show observed counts as lower bounds only when deduplication is sound.
No SIB score follows from a runtime count.

The first implementation should replay the route locally with a reviewed
mapping and a missing-journal control. Compare agent and inspector answers
before repeating with the isolated Supervisor. Keep transport optional
through SpecLink's proposed adapter. No runtime has changed in this RFC.
