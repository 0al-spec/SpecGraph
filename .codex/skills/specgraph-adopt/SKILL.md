---
name: specgraph-adopt
description: Set up SpecGraph in an existing product, install project skills, migrate existing documentation into a traceable specification graph, verify it with Supervisor and inspect Scope in SpecSpace.
---

# Adopt SpecGraph in an existing project

Keep original files intact. Respect the requested local or publication boundary.
Use the product root for skills. Use the directory containing
`specgraph.project.yaml` as the knowledge workspace. Check for an existing
installation before creating one.

## Install and verify

Follow **Native SpecGraph runtime** in the SpecGraph README at the selected
revision. Pin the full trusted commit and record it. Keep the runtime separate
from the knowledge files. For a new workspace initialize an empty directory
with `"$RUNTIME/specgraph-runtime" --workspace "$WS" init -- --project-id PRODUCT`.
Never clear an existing product directory to satisfy init.

Set PRODUCT to the absolute product directory and WS to the absolute workspace.
Run these commands individually. Preview exits 1 for drift. Inspect local edits
and stop before applying if blocked. Leave global skills unchanged.

```sh
sg() { "$RUNTIME/specgraph-runtime" --workspace "$WS" "$@"; }
sg draft -- skill sync --project "$PRODUCT"
sg draft -- skill sync --project "$PRODUCT" --apply
sg draft -- skill sync --project "$PRODUCT"
sg draft -- doctor --project "$PRODUCT" --workspace "$WS"
```

An empty workspace still needs nodes. Read the installed project ontology
skill for terminology. Report unavailable tools separately.

## Transfer intent

Inventory source paths and passages. Keep explicit requirements, exceptions,
deferred work, conflicts and unanswered questions distinct. Preserve conflicting
statements with both sources. Do not infer approval or invent evidence.

Write one root and focused children under `specs/nodes/PRODUCT-SPEC-NNNN.yaml`.
Use matching id, title, kind spec, status outlined, UTC created_at and updated_at,
prompt, source inputs, outputs, allowed_paths, actionable acceptance strings
and empty acceptance_evidence until verified. Use refines for parent IDs,
depends_on for prerequisites and relates_to for other links. Include source
references per node. Use the inspector's exact fields where applicable.

```yaml
specification:
  objective: "Source-backed objective"
  scope:
    in: ["Included behavior"]
    out: ["Explicit exclusion"]
```

## Confirm the result

From the workspace run `sg lint -- specs/nodes/*.yaml`. Review any format plan,
then re-run lint after corrections. Run `sg supervisor -- --build-graph-health-overlay`
and `sg supervisor -- --target-spec PRODUCT-SPEC-0001 --dry-run` with a real ID.
Repeat doctor. Report gaps separately from tooling failures.

When requested, start SpecSpace on loopback following its README. Point
viewer/server.py at `--spec-dir "$WS/specs/nodes" --specgraph-dir "$WS"` and
set graphspace's SPECSPACE_API_PORT to that server's port. Confirm product IDs,
edges and an actual exclusion in the inspector. Report the URL and distinguish
a responding API from a browser check. Summarize what was migrated and what
still needs human review.
