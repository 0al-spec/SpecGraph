# A staged migration of SpecGraph to Swift

RFC: SG-RFC-0242

## Status

Draft

[SpecDraft source](../archive/proposal_sources/0242_staged_swift_migration.md) ·
[Draft obligations](0242_staged_swift_migration.intent.yaml) ·
[Registration](../reviews/0242_staged_swift_migration/graph-links.json)

## Decision requested

Evaluate Swift as the target language for a modular SpecGraph runtime.
Start with a read-only comparison on one specification file. The operator
wants to inspect the implementation personally, distribute a usable tool
without exposing a developer checkout, and decide which legacy behavior
deserves to survive. A faster implementation is incidental to these goals.

[RFC 0050](0050_swift_typed_tooling_lane.md) proposed a typed artifact
client. Its [policy](../../tools/swift_typed_tooling_policy.json) permits
optional inspection and typed validation. Python retains Supervisor authority.
The existing [Swift package](../../Package.swift) serves DocC. This draft
extends the architectural direction while leaving that policy, the package,
the launcher and the [constitution](../../CONSTITUTION.md) unchanged.
It does not authorize a rewrite or any writer cutover.

## Build from behavior

For each operation, inventory the user task, governing spec or open gap,
current public command, inputs, outputs, side effects, actual consumers
and tests. Record a source revision and a minimal fixture. A human reviewer
assigns each behavior a disposition before migration.

| Disposition | Evidence needed |
|---|---|
| Preserve | Agreed contract and characterization test, including failure paths |
| Change | Reviewed decision, test for the new behavior and consumer migration plan |
| Retire | Consumer inventory, explicit retirement decision and recovery plan |
| Unresolved | Visible gap or suspected defect with an owner. Keep the existing route |

A legacy observation establishes what happened. It cannot by itself settle
what should happen. Lack of observed use alone cannot retire an operation.
Use the [refactoring roadmap](../supervisor_refactor_roadmap.md) to identify
seams. Measure whether each extraction removes a responsibility and duplicate
rules. A large file or a clean style gate on an empty package cannot decide
the migration.

Follow the graph-first principle in [0236](0236_graph_before_implementation.md).
Resolve any upstream decision that would change a leaf before building it.
[SG-SPEC-0003](../../specs/nodes/SG-SPEC-0003.yaml) governs execution and
approval boundaries. [SG-SPEC-0020](../../specs/nodes/SG-SPEC-0020.yaml)
anchors traceability from criteria to implementation, tests and release
artifacts. Neither spec mandates Swift.

## Proposed architecture

| Component | Responsibility |
|---|---|
| SpecGraphKit | Typed identities, declarations, graph edges and immutable snapshots. Preserve distinctions between drafts and canonical nodes |
| Policy modules | Named SpecificationCore rules over typed facts. Explain eligibility, transitions and gate decisions with stable rule IDs |
| Evidence and workflow modules | Bind criteria to FeaturePassport, execution inputs, observations and separate admission decisions |
| Supervisor | Sequence selection, execution, validation, review and authorized effects. Supply explicit policies, workspace, clocks and executors |
| CLI and adapters | Preserve the public launcher, paths, exit codes, diagnostics and versioned wire formats. Isolate YAML, Git, filesystem and subprocess access |

Keep the core usable without launching an agent. Read configuration at the
boundary and inject it. Avoid reproducing the flags of the entire Supervisor
in one constructor. Integrate Ontology, Hypercode, HyperPrompt and
FeaturePassport through their versioned contracts. Direct Swift dependencies
are optional decisions per adapter, subject to dependency resolution,
compatibility and distribution checks. SpecPM and SpecSpace remain consumers
with independent release cycles.

## Bootstrap the next generation

Use one graph and one mainline. Each implementation-ready leaf gets a
short-lived branch and a reviewed PR into `main`. Ship the existing Python
route by default until a specific replacement passes its handover checks.
Keep the two implementations alongside each other during comparison.
Existing consumer installations keep their own pins.

The [project configuration](../../specgraph.project.yaml) already selects
`self_hosted_bootstrap`, `repository_main` and proposal-first changes by PR.
Those settings describe governance. Reproducing an earlier engine against a
later workspace also requires an explicit engine identity.

### Freeze the engine and keep the graph moving

1. Select a reviewed Python revision after its regression checks pass.
   Retain a tagged, immutable baseline (P0) with the full source commit,
   distribution digest, interpreter, resolved dependencies and their hashes,
   policies, skills and regression fixtures. Restore it in a clean environment
   and reproduce the checks before calling it a baseline.
2. Install P0 outside the candidate checkout. For each run, bind the engine
   manifest, command, workspace commit, graph and other input digests, any
   local changes and actual policy origins to the results. Start with fresh
   outputs. Record which files the command may write.
3. Let a successor change its own checks. Keep the original rules with P0
   for replay. To review a change, hold the graph and engine fixed where
   possible and run both rule sets. Identify the source and digest of each
   effective rule, including rules read from the workspace. Show which
   decisions changed and why. If the new rule needs a different engine,
   record both versions and disclose that the effects are coupled.
4. Limit Python maintenance to critical fixes, migration blockers and reviewed
   compatibility needs. Record a new baseline (P1 and onward), the reason
   and the repeated checks. Keep the predecessor available for replay.

In the [bootstrap experiment](../reviews/0242_staged_swift_migration/bootstrap-pilot.md),
the same Python Supervisor evaluated the same 241 proposals under two
policies. The original rule blocked none. The experimental rule blocked
all 241. Restoring the original reproduced the first result. This is the
capability we want to preserve. The experimental rule is a test input.

A difference is a reviewable outcome. For example, a stricter rule may
correctly reject something its predecessor accepted. Explain that change
against the intended behavior and retain both results. If the effective
rule is unknown, mark the comparison incomplete. Under the
[constitution](../../CONSTITUTION.md), a person decides whether to adopt
the policy. After adoption, use the new rule for subsequent checks and keep
the old one available to reproduce earlier decisions.

### Who verifies the next change?

Apply the [reflective loop](0023_reflective_proposal_runtime_coevolution.md)
to the migration itself. The previously accepted toolchain coordinates the
next change and supplies a reference result. The candidate evaluates its own
proposed rules. Review the intended difference through the existing approval
process. The candidate cannot grant itself new authority.

| Stage | Work done on SpecGraph itself | Independent check before advancing |
|---|---|---|
| S0 | Python selects a ready leaf and records its expected behavior | Restore P0 and reproduce both verdicts for a deliberate rule change on fixed inputs |
| S1 | The optional Swift reader reads the spec defining that reader | Compare against reviewed examples and P0 on the same bytes |
| S2 | Swift evaluates named rules on the next proposed spec change | Compare decisions and diagnostics, including a known rejection |
| S3 | Swift computes graph queries and proposes the next eligible node | Check the selection, missing inputs and outstanding review gates |
| S4 | A Swift Supervisor coordinates one approved operation | Rehearse the handover and recovery below. Python can compare without writing |
| S5 | The accepted Swift Supervisor runs the next change to itself | Replay the whole change from a clean checkout without a Python Supervisor |

These are milestones. S1 stays within 0050. Later stages require separate
review wherever they extend that policy. Apply the per-operation handover
rules below before transferring any authority.

For S5, follow one real Supervisor change from captured intent through a
proposal, refinement, agent work, validation, FeaturePassport-linked evidence
and human acceptance. Retain the predecessor's decision and the candidate's
results separately. Require a negative control in which a missing approval
stops publication. This demonstrates self-hosting for that lifecycle. List
remaining Python dependencies and unsupported operations separately.

## First comparison

A product author asks whether a YAML file is ready for refinement.
[RFC 0237](0237_native_spec_yaml_lint.md) checks formatting and selected
structure. [RFC 0235](0235_product_draft_candidate_check.md) checks draft
identity. The canonical lifecycle has additional rules. Keep each result
visible to the author.

Give both readers identical immutable input bytes, the same logical location
and a pinned contract version. Record both implementation revisions and the
input digest. Compare only the declared scope. The read-only Swift probe
cannot invoke Supervisor, write project files, approve a gate, format in place
or initiate a run. A separate harness provides frozen Python observations.

| ID | Input | Expected observation |
|---|---|---|
| SW-1 | Well-formed canonical node with `status: idea` | Lint passes and lifecycle recognizes the status. No readiness or approval inferred |
| SW-2 | Same bytes except `status: draft` | Existing lint passes. Canonical status check rejects the value and locates the field |
| SW-3 | Draft with matching filename, ID, kind and string status | Identity can pass. Canonical status check remains unrequested |
| SW-4 | Duplicate key, malformed mapping or invalid timestamp | Report the affected check. A parse failure prevents downstream claims |
| SW-5 | Noncanonical spacing, valid values | Report the formatting issue and the [0239 correction route](0239_native_yaml_format.md) without writing |
| SW-6 | Unknown extension, YAML scalar ambiguity or reordered keys | Preserve unknown content on input. Record any interpretation mismatch for review |
| SW-7 | Missing fixture, different input digest, failed comparison or a write attempt | Mark comparison incomplete or invalid and keep Python in service |

Include the supported status vocabulary, missing and null values, timestamp
types, aliases, and accented text in the characterization set. Do not make
a single closed enum reject every draft or extension on decode. Preserve
raw values until the document context selects a validation rule.

Check byte equality where the contract promises exact bytes or hashes.
Otherwise compare stable parsed values, ordered findings, exit classes and
observable effects. Document any ignored volatile fields in advance. Show
unexpected differences with both results and the smallest reproducing input.
The reviewer decides whether a difference is a defect, a contract gap or
an intentional change. Agreement alone cannot validate a shared mistake.

## Replacement sequence and stop conditions

1. Inventory the supported surfaces and map critical scenarios to criteria.
   Review the YAML matrix, then implement only the read-only reader under
   0050 if the leaf is ready. Confirm input and workspace integrity.
2. Compare individual pure decisions and graph queries using the same
   fixtures and public contracts. Unexplained differences block promotion
   of that operation. Keep the Python regression suite as an independent
   reference. Add explicit Swift source recognition to the
   [intent review checks](../intent_decision_review.md) before claiming
   Swift policy coverage that their current Python adapter cannot verify.
3. Exercise macOS arm64 and Linux x86_64 release archives in clean consumer
   environments. Record checksums, system dependencies and exact invocation.
   Test the migrated operation without a development checkout, Python
   environment or installed Swift toolchain. Report remaining Python
   dependencies for the rest of [0231](0231_native_specgraph_runtime.md).
4. Before a Swift operation becomes authoritative, review a separate proposal
   specifying the operation, allowed paths, state version, permissions,
   rollback procedure and owner. Exercise it in a disposable workspace.
   The inactive implementation may only compare results. Never dual-write.
5. Switch only the approved operation. For a failed write, stop and reconcile
   actual effects before any retry. Restore the previous route only after
   verifying that it can read the retained state or that a tested restoration
   succeeded. Rehearse a rollback with an interrupted write. Retire Python
   per operation only after consumer and recovery checks pass.

Run the [Black Box scenarios](0241_agent_friction_black_box.md) on the same
consumer tasks. Hold the interface and source access constant when comparing
languages. Evaluate a changed skill or diagnostic separately. Track first
attempts, final artifact correctness, internal access and missing observations.
Installing a binary leaves neighboring checkouts potentially visible.

A release candidate needs a reviewed disposition for every in-scope mismatch,
independent acceptance checks, preserved authority and demonstrated recovery.
Use the [verification workflow](0234_verification_workflow.md) and existing
[admission boundary](0225_tests_verified_evidence_admission_plan.md) where
applicable. Local parity and successful packaging confer no trusted receipt.

**Review decision.** Review the bootstrap plan, the first operation, the
behavior table and the limits of optional Swift validation. Keep the choice
of YAML implementation, the future writer and the retirement schedule open.
