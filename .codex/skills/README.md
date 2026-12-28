# SpecGraph contributor skills

Use the skills from the SpecGraph revision you are working on. Run Supervisor
commands from that checkout or worktree. Use `specgraph-bootstrap` only for
[SpecGraph’s own Swift migration](../../docs/proposals/0242_staged_swift_migration.md).

## Refresh personal copies

Prefer the checkout's instructions when available. Personal copies are snapshots.
After updating the checkout, run this comparison from its root to identify
missing skills and local changes before replacing anything.

```sh
dest="${CODEX_HOME:-$HOME/.codex}/skills"
for src in .codex/skills/specgraph-bootstrap .codex/skills/specgraph-supervisor* .codex/skills/specgraph-criterion-evidence; do
  target="$dest/${src##*/}"
  if [ -d "$target" ]; then
    diff -qr "$src" "$target"
  else
    echo "Missing $target"
  fi
done
```

Review differences and move previous copies outside the skills directory for
backup. Copy the complete directories from the same trusted revision into
`$dest`, keeping `specgraph-criterion-evidence` beside `specgraph-supervisor`.
Repeat the comparison. A matching installation prints nothing.

Consumer projects get a separate set of skills through `specgraph skill install`.
Installing the Runtime does not update personal contributor skills.
