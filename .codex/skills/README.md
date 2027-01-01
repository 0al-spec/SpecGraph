# SpecGraph contributor skills

Use the skills from the SpecGraph revision you are working on. Run Supervisor
commands from that checkout or worktree. Use `specgraph-bootstrap` only for
[SpecGraph’s own Swift migration](../../docs/proposals/0242_staged_swift_migration.md).

## Refresh personal copies

From a trusted checkout, use its own CLI to compare the eight Supervisor skills,
bootstrap and criterion evidence with your personal copies. The source must
match the catalog shipped with this CLI. A project sync uses a separate catalog.

```sh
dest="${CODEX_HOME:-$HOME/.codex}/skills"
PYTHONPATH=src .venv/bin/python -m specgraph skill sync --contributors-from . --skills-dir "$dest"
# After reviewing the plan, repeat with --apply.
```

Exit 1 means drift or a conflict. If any managed files are modified, inspect
the listed paths and save your edits before moving that directory out of the
skills root. Run the comparison again before applying. Additional files are
left alone. The command never runs Git or fetches a release.

When updating managed content, prepend the new file-set fingerprint to
`src/specgraph/skill_versions.py` and keep old entries for upgrades. Review the
source change before recording the digest. Compute it from the managed files
in the checkout, using `src/specgraph/resources/skills` and `SKILL_FILES` for
bundled skills. For contributor skills use the following from the repository root.

```sh
PYTHONPATH=src .venv/bin/python - <<'PYTHON'
from pathlib import Path
from specgraph.skill_sync import CONTRIBUTORS, fingerprint

for skill, names in CONTRIBUTORS.items():
    root = Path(".codex/skills") / skill
    print(skill, fingerprint({name: (root / name).read_bytes() for name in names}))
PYTHON
```

If the managed path set changes, plan a migration separately. An incomplete
set is treated as a local change. Verify both catalogs with
`tests/test_skill_sync.py`.
