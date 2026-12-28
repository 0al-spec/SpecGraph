# Native SpecGraph runtime

Proposal 0231 describes a pinned source snapshot for an agent running SpecGraph
from independent product workspaces. The installer ships tracked tools and
policy resources without the engine Git history; it creates a separate Python
environment and a launcher. Python 3.10+, Git and access to dependencies are
prerequisites. The local source commit is recorded in `runtime.json`.

`tools/native_runtime.py install` takes an explicit Git source, full revision
and new destination. It never overwrites an existing destination. Failure leaves
an incomplete installation without the `runtime.json` ready marker.
Before creating the destination it checks the interpreter version and reports
the selected executable and version; Python older than 3.10 is rejected without
creating the installation directory.
To bootstrap without a developer checkout, download that script from the same
trusted full commit on `raw.githubusercontent.com` before invoking it; the
repository README gives the command. The chosen revision must contain the script.
Local Git source paths are resolved against the caller's directory before Git
enters its temporary repository; Git URL and SSH remote syntax stays unchanged.
The installed-runtime smoke uses a relative source to preserve this behavior.

The launcher accepts `--workspace` and `init`, `next-move`, `supervisor`,
`draft`, `ontology-context`, `ontology-doctor` or `ontology-overview`.
`init` runs the existing initializer from the installed source root;
other operations run in the selected product workspace. Project-owned Git,
notes, specs and runs are not installed data. Each workspace must be explicitly
selected, and an existing workspace or Git history is not overwritten by setup.

## Adopt an existing product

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

The standalone `init` leaves project skills uninstalled. Follow `specgraph-adopt` to
transfer existing documentation. Set PRODUCT to the product directory and
WORKSPACE to its knowledge workspace. Run each command separately, inspect
the preview and preserve local edits before applying changes.

```sh
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" draft -- skill sync --project "$PRODUCT"
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" draft -- skill sync --project "$PRODUCT" --apply
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" draft -- doctor --project "$PRODUCT" --workspace "$WORKSPACE"
```

Run doctor again after adding nodes. It reads project skills, config and YAML.
Exit 1 flags gaps including an empty graph. A passing report still needs
Supervisor graph checks and visual confirmation of Scope in SpecSpace.

For a single ontology skill, use the version-matched installer explicitly.

```sh
<new-runtime-directory>/specgraph-runtime --workspace /absolute/knowledge/workspace \
  draft -- skill install --name specgraph-project-ontology \
  --project /absolute/product/project
```

The outer workspace selects the knowledge workspace used by the launcher;
`--project` selects the product project where the skill is installed under
`.codex/skills/`. They may be different directories. The skill can guide
terminology work even when the workspace has no ontology package or `ontologyc`.
Installing it does not accept ontology terms, publish changes, or change agent
settings. Existing differing skill content is not overwritten. The original
conversation-notes installation with `--destination` remains available.

## Readable ontology overview

Use `ontology-overview` for a requested model overview or a useful review diff of
an authored ontology composition:

```sh
specgraph-runtime --workspace /absolute/product/project ontology-overview -- \
  --hc ontology/views/selection.hc --hcs ontology/views/selection.hcs \
  --hypercode /absolute/path/to/hypercode --ontologyc /absolute/path/to/ontologyc \
  --output-dir docs/reviews/ontology-new
```

The installed engine supplies the exporter and Python environment. Select the
project root containing the ontology sources and bound production files, even
if its knowledge workspace is separate. No initializer or project configuration
is required for this operation. Input and binding paths resolve inside that root;
a relative output uses the same root, and an explicit absolute output is kept.
The destination must be new. Forwarded workspace-root overrides are rejected;
argument abbreviation is disabled by the exporter. Hypercode and ontologyc are
explicit executable inputs and are not installed by the launcher.
Relative `--hypercode` and `--ontologyc` paths use the selected workspace,
regardless of the caller's current directory. Absolute compiler paths avoid
that ambiguity. The source CLI instead resolves relative compiler and output
paths against its caller's current directory.

Exit 0 / `exported` confirms the bounded structural export, 1 is `unavailable`,
and 2 is invalid/input error. Launcher validation failures, such as a nonexistent
workspace or an override, keep JSON `{"error": "..."}` without `status`.
Dispatched exporter failures carry `{"status": "invalid", "error": "..."}` or
`{"status": "unavailable", "error": "..."}`. Argument usage failures can be
ordinary argparse text. Consumers inspect the exit code first and tolerate
missing `status` or non-JSON usage diagnostics. Existing checks and output
formats are preserved. The project ontology skill explains input preparation,
showing the short HC first, keeping HCS for technical navigation, and reviewing
the result before updating a tracked pair. This does not turn SpecDraft notes
into an ontology or accept the proposed composition's meaning.

Installed-runtime smoke always checks help and unavailable-tool forwarding.
Optional `--hypercode` and `--ontologyc` smoke arguments enable real export in
two separate roots, requiring identical outputs and the updated packaged skill.
`reference_export: not_requested` records absent reference-tool execution.
The local observation at
`docs/reviews/0231_native_runtime/ontology-overview-verification.json` binds an
actual no-history installation of `126ee3cd` and successful reference exports
in two synthetic workspaces, with identical pair digests and matching installed
skill bytes. It also preserves successful checks of the previous native routes.
This does not upgrade an existing consumer or prove live-agent use.
Subsequent path/error wording is checked through source/package skill equality;
the retained observation still identifies its original installed skill revision.

Current supervisor refinement requires its configured Codex executor. ASP is
future work, and the invoking agent is not automatically the child executor.
The initializer does not create `specs/nodes`. After Supervisor execution it
accepts an existing `.worktrees` directory, preserving its contents, and rejects
a file or symlink at that path.
Unix platforms are the target; relocation, offline installation, Docker and a
full cross-repository evidence binding are not claimed by this slice.

Focused tests cover snapshot safety and installer refusal. An installed-runtime
probe exercises a real snapshot and separate project roots; no canonical
acceptance or live provider inference follows from that observation.
