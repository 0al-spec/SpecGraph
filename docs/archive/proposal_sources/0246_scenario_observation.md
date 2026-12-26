# Who called the global function?

Source draft, 26 December 2026. The SpecGraph inbox report at 13:38:18 UTC
identified a missing diagnostic in SpecLink's GLOBAL scenario. It requested
an opt-in check and these controls.

> If there is no actor/call-site evidence, surface a review gap. Negative control: callback-only write must not satisfy the direct-consumer obligation. Positive control: direct call with a passive adapter plus independent witness. Preserve hidden-adapter coverage and keep admission separate.

## Reproduce the observation

Use SpecGraph `13db85f5b6af7a7e9d4f07622473b97f4258a2c0` and SpecLink
`09b96096dfe092a7f19bb7c4c1efe3592f412850`. Export the latter's
`.specgraph-workspace` tree into an empty directory so that `specs/` is
at its root. Run these commands from that directory with the SpecGraph
environment active and `SG` set to the absolute SpecGraph checkout path.

```sh
python "$SG/tools/supervisor.py" --target-spec SPECLINK-SPEC-0028 --observe-graph-health
PYTHONPATH="$SG/tools:$SG/src" python - <<'PY'
from pathlib import Path
import supervisor

nodes = supervisor.load_specs()
node = next(item for item in nodes if item.id == "SPECLINK-SPEC-0028")
print(supervisor.reconcile_graph(
    source_node=node, worktree_path=Path.cwd(), source_specs=nodes,
    changed_files=["specs/nodes/SPECLINK-SPEC-0028.yaml"],
))
PY
```

The local replay returned `done` with no signals. Reconciliation found 43
nodes and no errors. Both results describe structure. Neither identifies
the caller in [the GLOBAL step](https://github.com/0al-spec/SpecLink/blob/09b96096dfe092a7f19bb7c4c1efe3592f412850/.specgraph-workspace/specs/nodes/SPECLINK-SPEC-0028.yaml#L85-L92).

In [Pilot.swift](https://github.com/0al-spec/SpecLink/blob/09b96096dfe092a7f19bb7c4c1efe3592f412850/Examples/RouteEffects/Pilot.swift#L30-L101),
the adapter calls `afterCapture()` at line 35. Lines 71–75 route the
closure from line 99 through that callback. The
[test](https://github.com/0al-spec/SpecLink/blob/09b96096dfe092a7f19bb7c4c1efe3592f412850/Tools/check-effects.py#L93-L114)
expects one global write for the operation. The same count can arise
from a direct call. The separate hidden-adapter case must remain distinct.

## Proposed interpretation

The local SpecDraft sketch `0246-scenario-observation` records the report
under `caller`. The agent proposed `route`, `witness` and `scope` in revision
`cc5a598e722d4375a7b81013c1072492`. Compare a supplied step obligation
with a reported call and effect witness. A match can still rest on a
mistaken mapping or two labels supplied by one provider. This proposal
grants no admission and leaves the historical result intact.
