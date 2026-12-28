# SpecGraph

**SpecGraph makes product intent executable. It gives people and AI agents a shared model of the product they’re building.**

**Setting up an existing product?** Start with [specgraph-adopt](.codex/skills/specgraph-adopt/SKILL.md).
Use [native bootstrap](#native-specgraph-runtime) to initialize the knowledge workspace
and install project skills. For existing graphs [sync skills](#sync-project-skills).

Start with a simple idea, in your own words. What should change for the people
who use your product? Why does it matter?

SpecGraph turns those goals into a graph of specifications. You can read it,
question it and refine it. An AI agent can follow the same graph to generate
code, run tests and bring the results back to you.

[![SpecSpace showing three related SpecGraph specifications and the acceptance criteria for SG-SPEC-0023](docs/images/specspace-specgraph.png)](docs/images/specspace-specgraph.png)

*SpecGraph uses its own graph to track development. In [SpecSpace](https://github.com/0al-spec/SpecSpace),
the selected [edge validation specification](specs/nodes/SG-SPEC-0023.yaml)
has passed review. Its four acceptance criteria are visible alongside one
remaining execution gap.*

The graph keeps four things connected throughout the life of the product.

- **Intent.** Preserve the original words and the reasons behind each decision.
- **Requirements.** See how one decision affects others and what still needs an answer.
- **Implementation.** Trace a requirement to the code and tests that implement it.
- **Outcome.** Compare what you asked for with what the software actually did.

The goal is to keep that connection live from development through production.
With runtime instrumentation, teams can observe behavior as it happens and
trace recorded results back to the decision that shaped them.

```mermaid
flowchart LR
    I["Intent<br/>Original words"] --> S["Specification<br/>Expected behavior"]
    S --> C["Code & tests<br/>Generated or written"]
    C --> O["Outcome<br/>Observed behavior"]
    S --> V{"Does it match?"}
    O --> V
    V --> R["Review<br/>Evidence and gaps"]
    R -. "Revise or accept" .-> S
```

## What a green test can miss

An AI agent can generate code and a passing test from the same mistaken
assumption. Here’s how the original wording helps you catch it.

> “When I revoke access, the next request must be denied.”

The implementation removes a permission. Its test checks that the permission
disappeared. Both succeed. **Can the person still use an open session?**

| What the team can inspect | What it tells you |
| --- | --- |
| Original request | The promise concerns the next request. |
| Proposed criterion | Reuse a session opened before revocation. Expect the next request to be denied. |
| Existing test | The permission was removed. The session was never used. |
| Evidence gap | The team still needs to observe the response to that request. |

This is an illustrative review. The open-session interpretation is a question
for the product owner. Once agreed, it becomes a criterion the agent can implement
and the team can check independently.

## How intent travels through the system

1. **Capture the conversation.** [SpecDraft](#try-specdraft) preserves quotations,
   authors and revisions. An agent can propose an interpretation while the
   original wording stays available.
2. **Agree on observable behavior.** Give each specification an identity and
   acceptance criteria. Link dependencies. An optional [ontology check](docs/project_ontology_context.md)
   flags unknown terms for review. You can work with an incomplete graph.
3. **Give an agent a bounded task.** [Supervisor](docs/supervisor_manual.md)
   selects a specification and prepares the context for implementation and test
   generation. The coding agent writes the code. Your test runner executes it.
4. **Connect the result to the promise.** A FeaturePassport links the feature
   to its implementation and tests. With configured bindings, an
   [EvidenceProvider](docs/evidence_provider.md) compares expected and observed
   behavior for a specific criterion.
5. **Review the outcome.** [Look up retained evidence](.codex/skills/specgraph-criterion-evidence/SKILL.md)
   by specification, revision and criterion. Check what ran, which observations
   remain verifiable and whether the [admission policy](docs/evidence_claim_admission.md)
   accepted the evidence. A missing journal stays visible even if a past report survived.

Each step has its own scope. A passing observation supports the criterion and
revision it covers. The product owner still decides whether that criterion
captures the original intent.

## Try SpecDraft

With the [portable CLI installed](#installed-specdraft), capture the example in
a fresh local sketch. No API key or model is needed for this step.

```sh
sketch="$(mktemp -d)/decision"
specgraph notes read_notes --workspace "$sketch"
specgraph notes update_notes --workspace "$sketch" <<'JSON'
{
  "expected_revision": null,
  "source": {
    "ref": "demo:decision-1",
    "speaker": "human",
    "quote": "When I revoke access, the next request must be denied."
  },
  "changes": [
    {"op": "add", "id": "goal", "label": "Deny the next request", "parent_id": null}
  ]
}
JSON
specgraph notes read_notes --workspace "$sketch" --history-limit 1
```

The last command returns the saved revision. You now have a draft with a source
quotation. To explore it visually, run
`specgraph preview --workspace "$sketch" --port 0` and open the printed local URL.

## Choose your setup

| I want to… | Start here |
| --- | --- |
| Capture decisions and preview a draft | [Portable SpecDraft](#installed-specdraft) |
| Run Supervisor against a product workspace | [Native SpecGraph runtime](#native-specgraph-runtime) |
| Check which agent skills need updating | [Sync project skills](#sync-project-skills) |
| Work on SpecGraph itself | [Development environment](#python-environment) · [Contributor skills](.codex/skills/README.md) |

## Sync project skills

With a CLI revision that includes `skill sync`, run this in the product project.

```sh
specgraph skill sync --project .
# Review the JSON plan before writing.
specgraph skill sync --project . --apply
specgraph skill sync --project .
```

The preview compares adoption, notes, project ontology and criterion evidence skills with
the installed runtime. Exit 1 reports drift or a conflict. Missing skills and
recognized older versions can be updated. A modified skill blocks the selection.
Use `--name specgraph-project-ontology` to check just one. See the
[sync guide](Sources/SpecGraph/Documentation.docc/SpecDraftDistribution.md#synchronize-project-skills)
for conflict handling and exit codes.

## Native SpecGraph runtime

Choose this for the full workflow. The installer creates a separate snapshot
of the tracked SpecGraph source and a Python environment. It uses a full Git SHA and a new destination:

```sh
# Select a trusted full commit SHA that includes tools/native_runtime.py.
REVISION="REPLACE_WITH_A_REVIEWED_FULL_COMMIT_SHA"
RUNTIME="$HOME/specgraph-runtime-$REVISION"
PRODUCT="$PWD"
WORKSPACE="$PRODUCT/knowledge"
installer="$(mktemp)"
curl -fsSL "https://raw.githubusercontent.com/0al-spec/SpecGraph/$REVISION/tools/native_runtime.py" \
  -o "$installer" &&
python3 "$installer" install \
  --source https://github.com/0al-spec/SpecGraph.git \
  --revision "$REVISION" --destination "$RUNTIME"
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" \
  bootstrap -- --project "$PRODUCT" --project-id PRODUCT_ID
# Once the workspace contains this spec, preview its task.
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" \
  supervisor -- --target-spec PRODUCT-SPEC-0001 --dry-run
```

The selected revision must include the installer. Python 3.10+, Git and network
access for Python dependencies are required. The installer reports its Python
executable and version and rejects older interpreters before creating the
destination. Existing project history, agent
executor setup and workspace initialization are separate from installation.
See [proposal 0231](docs/proposals/0231_native_specgraph_runtime.md) for
supported operations and limitations.

Bootstrap initializes the workspace and installs four project skills, preserving
local edits. Exit 0 confirms both steps. Exit 1 indicates a conflict, and
a permission error returns 2. If skill installation fails after initialization,
use the reported `retry_skills` arguments in a terminal allowed to write to
the original product. Keep the product path unchanged. Start a fresh agent session
from that root to check discovery. The receipt leaves `agent_discovery` at
`not_checked` since installed files alone cannot establish use.

For existing graphs, run each command separately. Review drift before applying.

```sh
PRODUCT="$PWD"
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" draft -- skill sync --project "$PRODUCT"
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" draft -- skill sync --project "$PRODUCT" --apply
"$RUNTIME/specgraph-runtime" --workspace "$WORKSPACE" draft -- doctor --project "$PRODUCT" --workspace "$WORKSPACE"
```

Doctor reads project skills, configuration and node YAML without writing. Exit 0 means
these checks passed, 1 reports setup gaps (including an empty graph), 2 reports
invalid arguments or a blocked path. Run Supervisor separately for graph health
and check the rendered Scope in SpecSpace. For ordinary specs use lists of strings
at `specification.scope.in` and `specification.scope.out`. Misplaced `out_of_scope`
is a lint error.

For ontology alone, install the ontology skill into the project where the agent works. The product
project and its SpecGraph knowledge workspace may be different directories:

```sh
"$RUNTIME/specgraph-runtime" --workspace /absolute/knowledge/workspace \
  draft -- skill install --name specgraph-project-ontology \
  --project /absolute/product/project
```

This installs `.codex/skills/specgraph-project-ontology` in the selected product
project. The skill guides terminology discovery even when the workspace has no
ontology package or `ontologyc`; it does not accept terms or publish changes.
The standalone `init` operation leaves skills and agent settings untouched.

For an explicitly authored ontology composition, the native runtime can produce
a readable HC/HCS review pair in the selected project:

```sh
"$RUNTIME/specgraph-runtime" --workspace /absolute/product/project \
  ontology-overview -- --hc ontology/views/selection.hc --hcs ontology/views/selection.hcs \
  --hypercode /absolute/path/to/hypercode --ontologyc /absolute/path/to/ontologyc \
  --output-dir docs/reviews/ontology-new
```

The project ontology skill explains when this overview is useful. See the
[export contract](docs/ontology_overview_export.md) for input preparation, path
semantics and structural verification limits. Compiler executables are supplied
explicitly; ordinary SpecDraft capture remains independent.

## Installed SpecDraft

Choose this for notes, local preview and bundled project skills (proposal 0230).
Install a reviewed wheel with pipx. To build one from a trusted checkout
with Python 3.10+ and uv, run `uv build --wheel` and use the file in `dist/`.
This candidate is not published on a package index.

```sh
pipx install /path/to/specgraph-0.2.0-py3-none-any.whl
specgraph --version
specgraph skill install --destination .codex/skills/specgraph-conversation-notes
specgraph skill install --name specgraph-project-ontology --project /absolute/product/project
specgraph notes read_notes --workspace conversation_memory/sketches/session
specgraph preview --workspace conversation_memory/sketches/session --port 0
```

The preview requires a workspace already created by `update_notes`. Runtime,
bundled resources and skill are versioned together; project notes remain in
the explicitly selected consumer workspace. Add private sketches to the consumer's
`.gitignore` when appropriate. The installed runtime does not depend on a developer
checkout and can remain fixed while SpecGraph is developed separately.

This slice supports macOS/Linux with Python >=3.10; it does not package the full
supervisor or provide native Windows support. See the
[distribution contract](docs/proposals/0230_portable_specdraft_runtime.md) and
[installed CLI/skill guide](src/specgraph/resources/skills/specgraph-conversation-notes/references/usage.md).

## Python Environment

SpecGraph tooling requires Python 3.10 or newer. CI currently runs Python 3.10,
and `pyproject.toml` declares `requires-python = ">=3.10"`.

On macOS, `python3` may still point to the Xcode/system Python 3.9 runtime. The
Makefile automatically prefers `.venv/bin/python` when that local virtual
environment exists, so the usual setup is:

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'

make test
make test-supervisor
```

For non-standard interpreter locations, pass `PYTHON=/path/to/python3.10` (or
newer) explicitly.

The Makefile runs `make check-python` before Python-backed targets and fails
fast with a clear message when the selected interpreter is too old.
