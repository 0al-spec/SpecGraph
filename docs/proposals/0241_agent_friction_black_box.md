# Black Box for agent friction

RFC: SG-RFC-0241

## Status

Draft

[Draft obligations](0241_agent_friction_black_box.intent.yaml) ·
[Registration](../reviews/0241_agent_friction_black_box/graph-links.json)

## What the operator needs to see

A product agent is asked to correct the formatting of one YAML file. It
searches for the formatter, reads two Python modules in a sibling checkout
and invokes them directly. The final YAML passes. An operator who sees only
the exit code has missed the dependency on a development environment.

The [SpecDraft source](../archive/proposal_sources/0241_agent_friction_black_box.md)
motivates two questions. Can an agent complete the task through the supported
interface alone? Which missing command, example, diagnostic or rule should
we investigate when it cannot?

Use the Process Observability family in
[SG-SPEC-0021](../../specs/nodes/SG-SPEC-0021.yaml) for bounded Supervisor
cohorts. [SG-SPEC-0017](../../specs/nodes/SG-SPEC-0017.yaml) separates
observations from claims, and [SG-SPEC-0003](../../specs/nodes/SG-SPEC-0003.yaml)
owns the feedback path. The proposed measures below are experimental.
This draft grants no collection, mutation, publication or admission authority.

## Replay selected runs first

An operator selects a local inventory of retained Supervisor runs and a
versioned classifier. Each input has a workspace alias, run ID and local
content digest. Keep the inventory fixed, including unreadable entries.
Collapse exact duplicates. Conflicting bytes for the same identity require
review. Inspect both retained streams for structured executor events. Never
execute recorded commands or follow paths embedded in them.

The first deliverable is a local report. Each row gives the task, available
observer coverage, ordered observations, result reported by the tool,
independent result check if available, and a suggested owner for review.
Every finding points back to a selected run and event ordinal locally.
A replay retains its original run identity and cannot satisfy a fresh
[verification workflow](0234_verification_workflow.md).

| Observed event | Classification | What a reviewer can conclude |
|---|---|---|
| List filenames matching a Python module | Search | The agent looked for a path |
| Attempt to open a missing file | Failed access | The command gives no proof of reading the file |
| Inspect a known implementation path and receive matching source | Source read | Implementation was visible |
| Invoke an internal script directly | Internal invocation | A route outside the documented interface was used |
| Invoke the documented launcher that internally runs Python | Public invocation | The tool owns the implementation detail |
| No supported events, missing tail or uncertain shell interpretation | Explicit gap | Absence of a recorded workaround is inconclusive |

Correlate start and completion by event identity within each run. Preserve
distinct retries. Never count the same event twice across streams. Missing
identity, conflicting records or a compound command with unclear effects
limit the claim to what can be supported. For example, `rg --files` selects names even when its arguments mention
Python modules. Count a source read only when the observation proves that
source content reached the agent. Keep consumer, maintainer and unknown roles separate. Reading source
during maintenance is expected. Even a confirmed consumer read is a lead
for review, not proof the agent needed it.

### Synthetic acceptance cases

| ID | Fixture | Expected report |
|---|---|---|
| BB-1 | Failed lookup, confirmed read, direct execution, correct file | Both workarounds visible on a successful task |
| BB-2 | Filename search, help, public format and lint | No source read attributed to the agent |
| BB-3 | One event mirrored in two streams, followed by a retry | Two attempts with preserved order |
| BB-4 | Missing journal, truncated run or conflicting copies | Gaps shown in the inventory and excluded from unsupported rates |
| BB-5 | Lint passes on a canonical file with an unsupported lifecycle status | Lint result preserved. Independent readiness check fails |
| BB-6 | Raw command contains a private path, quotation and sentinel secret | None appears in the derived report, diagnostics or experiment tracking |

An archived run may have no retained output to grade. Show an unknown result
in that case. For BB-5, a syntax check alone never promises readiness.

## Evidence and privacy

Observe from outside the agent and the runtime. Supervisor events cover
its child executor only. Launcher events alone cannot reveal bypasses.
Keep parent and child observations separate and join only by explicit
task and run identities. A missing observer leaves a named gap. Do not
infer motives or collect private model reasoning.

Default to offline, opt-in replay of explicitly selected inputs. Read
raw data in place. Derive only allowlisted categories, counts, outcome
codes and opaque local references. Exclude prompts, raw arguments and
output, environment values, source text, absolute paths and credentials.
Reject unknown fields at export. Live recording, remote export and reading
unrelated sessions require separate decisions. A failure to record never
changes a product gate.

## Run controlled trials after replay

Reuse the [ontology skill experiment](../../tools/ontology_skill_eval/README.md)
for paired runs and independent grading. Consumer replay must never upload raw traces. Use local MLflow for
sanitized trial summaries only.

| Arm | Agent access | Question |
|---|---|---|
| A | Public tools and implementation sources | What workarounds appear with normal access? |
| B | Same public tools and skills, implementation inaccessible | Does the task depend on source access? |
| C | Same isolation as B with one declared interface improvement | Does this particular change help? |

Pin task, input bytes, model and effort, runtime and skill revisions,
checker and environment. Record the one intended difference per comparison.
Start with Luna 6 Medium, repeat paired trials in fresh workspaces and
rotate order. Keep skills discoverable as installed. Record separately
whether the agent consulted them. Run the tool outside the agent's file
access boundary. Probe both installed sources and adjacent checkouts for
denied reads, and verify that help and public execution still work. A failed
isolation control invalidates that trial. A binary on its own proves nothing
about source access.

Begin with a synthetically misformatted spec. The independent checker
compares the result with frozen expected bytes, verifies unchanged semantics
and inspects the permitted file set. Capture the first substantive attempt
before retries, then grade the final artifact separately. A second task
can check agreement between a shipped example and its validator.

For example, on three fully observed tasks with first-attempt results
`pass, fail, fail` and final results `pass, pass, fail`, report 1/3 and 2/3
respectively. If a fourth selected task has no usable record, coverage falls
to 3/4. The unknown task cannot increase either success numerator.

For each arm report counts with denominators, including incomplete trials.
Measure observer coverage over selected tasks. Report confirmed source reads
and internal invocations separately over tasks with adequate coverage for
each signal. Grade first attempts and final outputs over their respective
observable sets. Report retries, recovery after a failed attempt, and
independently failed outcomes among claimed task successes. Keep ungraded
tasks visible. Do not rank by wall time or infer a causal effect from one run.

## Return to the graph

Route a repeated signal with its task, owner, affected public contract and
a minimal synthetic reproduction through the existing feedback process.
A reviewer can classify it as expected behavior, a documentation gap,
a missing operation or a confirmed defect. Record the decision and
regression check, then repeat the same comparison after the fix.
Existing [Supervisor diagnosis](0055_supervisor_problem_diagnosis_and_recovery_planner.md)
and [performance reports](0007_supervisor_performance.md) keep their own
semantics. No new canonical node kind, trust level or CI gate follows.

SpecGraph owns the initial replay. Later adapters could examine a SpecPM
example, Hypercode resolution, HyperPrompt assembly or a missing field in
SpecSpace. Each product owns its result check. A future Swift implementation
can be evaluated against the same user tasks independently of language choice.

**Review decision.** Select the offline fixtures, observer coverage rules
and permitted summary fields before implementing replay. Keep live collection
and the experiment runner out of the first change.
