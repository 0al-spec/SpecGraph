# Can a fixed Python Supervisor check a changing SpecGraph checkout?

Local observation for [RFC 0242](../../proposals/0242_staged_swift_migration.md),
12 December 2026. **The installed Supervisor applied a new tracking rule
to the same proposals and reproduced its earlier verdict when the rule was
restored.** This demonstrates that a successor can change how it checks
itself. The trial did not exercise adoption of a new policy.

## Inputs

| Input | Value |
|---|---|
| Installed source and initial workspace | `3cd8afea4f207974b67b5f84d048a3c0751f62b1` |
| Second workspace | `0f7d6b4f0abf3b348ca49d93ea64a30987da40b6` (the earlier PR head including 0241 and 0242) |
| Git tree of `specs/nodes` in both commits | `ba90a085628322fa5a2dfacd590153986c4b4b1b` |
| Installed Supervisor SHA-256 | `28c4f9f86bb425a7fc8106f8717b638cc85fce9bf0c9677dc4ed23b22821ecd9` |
| Installed tracking policy SHA-256 | `4738ba28c170a35a574e455095310d8ede66b3d2be65ee2360b0e822de623110` |
| Environment | macOS, Python 3.12.11, PyYAML 6.0.3, specification-core commit `6113d773e78cb94c4eb0ce31e8439877fef45494` |

Use a disposable checkout with both revisions available locally. Keep the
engine outside it. The native installer resolves build dependencies. These
observations do not pin the entire build environment or certify a release.

## Replay

Set `REPO` to the absolute local repository path, `LAB` to a fresh empty
directory and `PYTHON` to the bootstrap interpreter. Run the installer
once. Use a clean workspace for each input, with no generated reports.

```sh
base=3cd8afea4f207974b67b5f84d048a3c0751f62b1
candidate=0f7d6b4f0abf3b348ca49d93ea64a30987da40b6
git -C "$REPO" show "$base":tools/native_runtime.py > "$LAB/installer.py"
"$PYTHON" "$LAB/installer.py" install --source "$REPO" \
  --revision "$base" --destination "$LAB/engine"
cat "$LAB/engine/runtime.json"

observe() {
  ws="$1"
  launcher="$LAB/engine/specgraph-runtime"
  "$launcher" --workspace "$ws" supervisor -- --build-project-environment
  "$launcher" --workspace "$ws" supervisor -- --build-proposal-lane-overlay
  "$launcher" --workspace "$ws" supervisor -- --target-spec SG-SPEC-0003 --dry-run
  "$launcher" --workspace "$ws" supervisor -- --check-proposal-tracking-gate
}

for rev in "$base" "$candidate"
do
  git init --quiet "$LAB/$rev"
  git -C "$LAB/$rev" fetch --quiet --no-tags --depth=1 "$REPO" "$rev"
  git -C "$LAB/$rev" checkout --quiet --detach FETCH_HEAD
  observe "$LAB/$rev"
  git -C "$LAB/$rev" status --short --ignored
done
```

The observed run reused one disposable checkout, moving generated reports
out before switching revisions. The recipe uses separate directories to keep
each set of reports. A fresh install and replay with separate directories
reproduced the table below. Inspect each workspace's `runs/`.
Compare tracked diffs before and after each operation.

| Observation | Initial | Candidate |
|---|---|---|
| Project profile | valid, self_hosted_bootstrap | valid, self_hosted_bootstrap |
| Proposal lane entries | 27 | 29 |
| Tracked proposal documents | 239 | 241 |
| Tracking gate | passed, 0 blocking | passed, 0 blocking |
| Targeted dry run | SG-SPEC-0003, linked | SG-SPEC-0003, linked |

The two additional lane handles were 0241 and 0242. The latter targeted
SG-SPEC-0003 and remained `under_review`. The lane counts registered nodes.
The tracking gate counts proposal documents. Neither count measures canonical
spec growth.

## Controls on the disposable candidate

1. Replace the title of SG-SPEC-0003 with `SG0242 synthetic workspace title`.
   Replace the workspace copy of `tools/supervisor.py` with a single
   `raise SystemExit("unexpected execution of candidate supervisor")`.
   Set the workspace `version` in `tools/project_environment_policy.json`
   to `synthetic-0242` and in `tools/proposal_lane_policy.json` to `4242`.
   Repeat all four commands. All exited 0. The dry run printed the synthetic
   title and both reports retained the installed policy hashes and versions
   (`2026-05-21` and `1`). The tracking gate had zero blockers.
2. Keep those edits fixed. Append `tracked` to `gate_contract.blocking_statuses`
   in the workspace's `tools/proposal_tracking_policy.json` only. Repeat the
   tracking gate. It exited 1 with 241 blocking entries, all `tracked`.
3. Restore just that policy. The gate exited 0 with zero blockers. Restore
   the other synthetic edits. The disposable checkout had no tracked changes.
   The installed launcher, Supervisor and all three installed policy files
   retained their original SHA-256 values.

For the restored candidate, Python verbose import traces for the dry run
and tracking gate showed installed tool modules and no workspace paths.
This observation covers those two invocations only. Imports alone cannot
detect a policy loaded as data.

## What the experiment establishes

The [Supervisor](../../../tools/supervisor.py) resolves
`project_environment_policy_path` and `proposal_lane_policy_path` through
`TOOLS_DIR`. In contrast, `load_proposal_tracking_policy` reads from `ROOT`,
the workspace. The workspace also supplies proposal registrations, as needed
for the changing graph. The tracking verdict is sensitive to **both** data
and rules.

The operator identified the ability to evolve these checks as a goal of
the migration. Keep the observed behavior available. A reviewer should be
able to see which policy produced each verdict and what changed for the
affected proposals. This pilot recorded the rule change manually. It did
not test automatic attribution, human adoption, an agent executor, canonical
writes, a Swift implementation or a release.
