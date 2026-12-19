---
name: specgraph-supervisor
description: Operate the SpecGraph supervisor for bounded refinement, explicit targeted runs, loop mode, gate resolution, split proposal flows, child materialization, and supervisor runtime diagnosis. Use when working in the SpecGraph repository and you need to choose the correct supervisor command, run it safely, interpret outcome or gate state, or continue a spec branch without losing supervisor context.
---

# SpecGraph Supervisor

Read these files before the first supervisor action in the repo:

- `/Users/egor/Development/GitHub/0AL/SpecGraph/docs/supervisor_manual.md`
- `/Users/egor/Development/GitHub/0AL/SpecGraph/CONSTITUTION.md`
- `/Users/egor/Development/GitHub/0AL/SpecGraph/AGENTS.md`

Assume repository root:

```bash
/Users/egor/Development/GitHub/0AL/SpecGraph
```

## Core Rules

- Prefer `--target-spec` over broad loop mode unless the user explicitly wants a batch run.
- Work on one spec node at a time unless the supervisor itself materializes one bounded child.
- Treat clean `split_required` as a structural signal, not as a runtime failure.
- Treat invalid worktree YAML, transport issues, and timeout residue as runtime problems first.
- Read `runs/latest-summary.md` and the specific `runs/<RUN_ID>.json` after every meaningful run.

For questions about existing evidence for a product acceptance criterion, use
the [criterion evidence skill](../specgraph-criterion-evidence/SKILL.md). The
native lookup reads retained verification runs for one exact declaration.

## Default Commands

Dry-run selection:

```bash
python3 tools/supervisor.py --dry-run
```

For selection alone use `python3 tools/supervisor.py --dry-run --selection-preview`.
This returns JSON and defaults to Python. Reuse `state_sha256` with
`--preview-state` when comparing the same inputs across calls. For an
explicit Swift comparison, add `--preview-engine swift --preview-binary
"$SPECGRAPH_KIT_PREFLIGHT" --preview-sha256 "$pin"` only with a trusted
absolute executable and its independently supplied digest. See the
[preview guide](../../../tools/swift/SpecGraphKit/README.md#switch-the-preview-engine-in-one-invocation).
Exit 0 may give a null candidate. Exit 1 reports a cycle. On exit 2
discard the response and inspect the error. For `stale_preview`, review
the inputs again. A preview never grants execution permission.

For the full untargeted prompt on that same state use
`--dry-run --selection-engine swift` with the trusted binary and pin above
and `--preview-state "$state"`. Omit both JSON-mode flags. The Supervisor
rechecks inputs after rendering. On failure discard the result and inspect
the diagnostic. Return explicitly with `--dry-run --selection-engine python`
and the same state guard. Plain `--dry-run` keeps the original Python path.

For a read-only subtree report, use `--observe-graph-health --target-spec ID`.
Only for a requested [Swift comparison](../../../tools/swift/SpecGraphKit/README.md#compare-a-target-through-supervisor),
add `--compare-swift --preview-binary "$SPECGRAPH_KIT_GRAPH_HEALTH" --preview-sha256 "$pin"`.
Use a trusted absolute path to `s4-graph-health` and its independently supplied digest.
Check the missing dependency IDs even on exit 0. A match covers topology and
missing targets only. Exit 2 yields no observation. Investigate the error
before retrying. This operation creates no run or execution authority.

One targeted refinement:

```bash
python3 tools/supervisor.py --target-spec SG-SPEC-0003 --execution-profile standard
```

Explicit child materialization:

```bash
python3 tools/supervisor.py \
  --target-spec SG-SPEC-0027 \
  --operator-note "Materialize one new child spec for the remaining bounded concern." \
  --run-authority materialize_one_child \
  --execution-profile materialize
```

Split proposal emission:

```bash
python3 tools/supervisor.py --target-spec SG-SPEC-0003 --split-proposal
```

Apply approved split proposal:

```bash
python3 tools/supervisor.py --target-spec SG-SPEC-0003 --apply-split-proposal
```

Resolve a review gate:

```bash
python3 tools/supervisor.py --resolve-gate SG-SPEC-0003 --decision approve
```

Verbose runtime debugging:

```bash
python3 tools/supervisor.py --target-spec SG-SPEC-0003 --verbose
```

## Interpretation Rules

Use this interpretation order:

1. Read `completion_status`.
2. Read `outcome`.
3. Read `gate_state`.
4. Read `validation_errors`.
5. Read `required_human_action`.

Apply these defaults:

- `completion_status: progressed` means the run moved the graph forward, even if `outcome: split_required`.
- `gate_state: split_required` with clean validation means the next move is structural decomposition, not cosmetic tightening.
- `gate_state: blocked` with executor-environment issues means repair runtime first.
- Repeated small policy-text diffs with repeated clean `split_required` usually mean the node reached plateau and needs child materialization or split proposal flow.

## Minimal Post-Run Checks

For one or two changed spec files:

```bash
python3 tools/spec_yaml_format.py specs/nodes/SG-SPEC-0003.yaml
python3 tools/spec_yaml_lint.py specs/nodes/SG-SPEC-0003.yaml
```

When changing supervisor runtime code:

```bash
pytest -q tests/test_supervisor.py
ruff check tools/supervisor.py tests/test_supervisor.py
python3 -m compileall tools/supervisor.py
```

## Decision Heuristic

- Continue ordinary targeted refinement when the node still yields bounded, non-repetitive semantic tightening.
- Switch to explicit child materialization when clean `split_required` repeats and the remaining concern is nameable.
- Switch to split proposal mode when the restructuring exceeds one direct bounded child step.
- Stop and report a blocker when the next correct move would change ontology, policy, or supervisor authority.
