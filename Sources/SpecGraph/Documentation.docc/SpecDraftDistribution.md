# Installed SpecDraft runtime

Proposal 0230 packages the existing `read_notes`, `update_notes` and local
preview interfaces into an independently installed Python runtime. It is a
`synchronous_runtime_slice`, not canonical Requirement adoption. The source
proposal and draft criteria are in `docs/proposals/0230_portable_specdraft_runtime.md`
and `docs/reviews/0230_portable_specdraft/specdraft.md`.

## Consumer setup

On macOS/Linux with Python >=3.10, install the reviewed wheel into pipx:

```sh
pipx install /path/to/specgraph-0.2.0-py3-none-any.whl
specgraph --version
specgraph skill install --destination .codex/skills/specgraph-conversation-notes
specgraph skill install --name specgraph-project-ontology --project /absolute/product/project
specgraph notes read_notes --workspace conversation_memory/sketches/session
specgraph notes update_notes --workspace conversation_memory/sketches/session --input request.json
specgraph preview --workspace conversation_memory/sketches/session --port 0
```

`update_notes` creates the store before preview starts. Its request retains
the existing `expected_revision`, exact source quotation and changes array.
The bundled skill contains a self-contained `references/usage.md` with a
complete JSON example. Existing differing skill files are refused, matching
files are idempotent; agent settings are not edited automatically.

The optional ontology skill is installed into the specified product project's
`.codex/skills/` directory. Its project can differ from the SpecGraph knowledge
workspace. It guides terminology work even when no ontology package or
`ontologyc` is available; installation and validation do not accept terms or
publish ontology changes.

The same skill also documents the native `specgraph-runtime --workspace ...
draft -- ...` route, including version, notes, preview and skill installation.
The outer workspace selects the launcher working root; notes and preview receive
the sketch path separately. The installed launcher need not be on `PATH`.

The installed runtime, static resources and exported skill come from one version.
Consumer notebooks and their revision history live in the explicitly chosen
project workspace. The bundled skill describes which files preserve a sketch's
published history in Git and which files are local runtime state. A draft can be
tracked without becoming canonical. Respect existing privacy and storage choices
and inspect all historical source quotations before sharing a sketch. Ignored
data needs an independent backup. Consumer notebooks are not installed data and
do not follow the SpecGraph developer checkout.
Notes remain pre-canonical and the preview remains read-only on loopback.
`specgraph notes verify_history --workspace <sketch>` validates every snapshot
in the published parent chain through the root. The bounded `read_notes`
history display is limited to 100 and does not prove the complete chain. This
checks snapshot structure and integrity, not quotation authenticity or approval.

The 0.2.0 candidate is not published on PyPI. Installation resolves Python
dependencies and the pinned SpycificationCore Git commit; this is not a fully
offline bundle. Full supervisor packaging, Docker and native Windows support
remain separate follow-ups.

## Synchronize project skills

Use a runtime revision that includes `skill sync`. Preview the bundled adoption (`specgraph-adopt`), notes,
project ontology and criterion evidence skills in an existing project.

```sh
specgraph skill sync --project .
specgraph skill sync --project . --apply
specgraph skill sync --project .
```

The first command is read-only. Add `--name specgraph-project-ontology` to
limit the selection. The native launcher forwards the same arguments through
`draft -- skill sync --project /absolute/product/project`. No network is needed.

The JSON report lists the managed files that differ. Exit 0 means current or
successfully applied. Exit 1 means pending changes or a blocked selection.
Exit 2 reports invalid options, unsafe paths or an I/O failure.

Only missing directories and recognized older file sets are eligible for
installation or update. A modified or incomplete skill blocks the entire
selection before writes. Preserve local work separately before resolving it.
Extra files are ignored. Use a single writer. Replacement is atomic per updated
file, with no batch rollback on I/O failure. Rerun the preview after any failure.

Contributor skills have a separate explicit source and destination. See
`.codex/skills/README.md` in the matching checkout for personal installations.

## Distribution verification

Source tests characterize the preserved façades, but only an installed wheel
can demonstrate that the package contains its resources. Build through the source
distribution and run `tests/specdraft_distribution_smoke.py` in an external
consumer with isolated pipx. It checks installed module origins, separate-process
note recovery, stale-write rejection, HTTP asset bytes, live snapshot updates,
HTTP mutation refusal and local skill references. CI covers Python 3.10/3.14.
HTTP observation does not prove browser rendering, canonical acceptance or
trusted evidence admission.

Historical CN-CAPTURE review packets bind the original `pyproject.toml` and
runtime sources. Their test rehearsal reads a pinned Git snapshot rather than
today's build metadata, while changes within the selected review snapshot still
fail. Packaging does not rewrite prior reviews or their digests. The repository
skill remains a source-checkout guide; portable instructions ship separately.

Validate workflow contexts with actionlint: `runner.temp` belongs in step `env`,
not job `env`. Confirm that hosted jobs were actually created; a workflow file
present in the PR is not evidence of an executed installation check.

The five draft obligations are SD-DIST-CLI, SD-DIST-RESOURCES, SD-DIST-DATA,
SD-DIST-SKILL and SD-DIST-COMPAT. Source capture and supervisor intake preserve
their origin. No model refinement or canonical publication is claimed.

## Check project setup

For a new workspace, run the installed native launcher from the product root.
Set WORKSPACE to an empty knowledge directory and replace PRODUCT_ID with the project ID.

```sh
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" bootstrap -- --project "$PWD" --project-id PRODUCT_ID
```

Bootstrap initializes the workspace and installs four project skills, preserving
local edits. Exit 0 confirms both steps. Exit 1 indicates a conflict, and
a permission error returns 2. If skill installation fails after initialization,
use the reported `retry_skills` arguments in a terminal allowed to write to
the original product. Keep the product path unchanged. Start a fresh agent session
from that root to check discovery. The receipt leaves `agent_discovery` at
`not_checked` since installed files alone cannot establish use.

Run `specgraph doctor --project .` after transferring existing documents.
Add `--workspace /absolute/knowledge/workspace` for a separate knowledge root.
Doctor reads project skills, configuration and node YAML under `specs/nodes/`.
Exit 0 means these checks passed. Exit 1 identifies gaps including missing
skills or an empty graph. Exit 2 reports invocation or unsafe path errors.
For Scope use string lists at `specification.scope.in` and
`specification.scope.out`. Check graph health with Supervisor and inspect
the rendered scope in SpecSpace separately.
