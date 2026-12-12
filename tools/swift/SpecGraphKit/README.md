# SpecGraphKit · read one spec

This optional Swift package inspects a local YAML file. It reads the same
[seed specification](../../../specs/nodes/SG-SPEC-0001.yaml) that defines its
lifecycle vocabulary. The root Swift package still builds documentation.
Python retains all Supervisor, lint, workspace and publication decisions.

## Try the reader

Run from the repository root with SwiftPM. Dependency resolution may need
network access on the first build. The tests use local files.

```sh
package=tools/swift/SpecGraphKit
swift build --package-path "$package" --force-resolved-versions --product s1-reader
bin="$(swift build --package-path "$package" --show-bin-path)"
export SPECGRAPH_KIT_READER="$bin/s1-reader"
"$SPECGRAPH_KIT_READER" canonical "$PWD/specs/nodes/SG-SPEC-0001.yaml"
```

The CLI takes an explicit mode and an absolute path ending in `.yaml`.
Supply a trusted local path. The caller selects the mode and authorizes
access. The CLI does not enforce workspace containment. Library callers can
pass bytes directly to `SpecNodeReader.inspect(_:filenameStem:mode:)`.

| Question | Where to look |
| --- | --- |
| What did the author write? | `fields` projects id, title, kind and status. Drafts also expose draft_status. Extra keys are ignored. |
| Is the value a known lifecycle status? | In `canonical`, compare `raw_canonical_status` with `canonical_status`. Inspect `effective_status` and its source. |
| Which required keys are absent? | `missing_required_fields` checks key presence under [0050](../../swift_typed_tooling_policy.json). Explicit null is present. |
| Does the draft have a matching identity? | In `draft`, `draft_identity` checks the filename stem, kind and string types of supplied statuses. Lifecycle stays `not_requested`. |

For example, omit `status` in a canonical document. The required-key check
lists `status`, the raw verdict is `unknown`, and Python's fallback yields
`stub` with source `default_missing`. An explicit null has no fallback.
A draft can use the string `draft` even though the canonical vocabulary
does not contain that status.

Exit 0 means the reader produced a projection. A draft identity failure
or an unknown status is a result in that projection. Exit 2 indicates an
invocation, input or parse error. Both decisions then stay `not_requested`.
The reader rejects duplicate keys, YAML merge keys and multiple documents.
An alias value's location can refer to its anchor. A known status says
nothing about timestamps, formatting, lifecycle transitions or approval.

## Compare with Python

Use the project's development Python environment and the executable above.

```sh
swift test --package-path "$package" --force-resolved-versions
python -m pytest -q -s tests/specgraphkit_parity.py
```

The [comparison](../../../tests/specgraphkit_parity.py) runs explicitly.
It checks [RFC 0242](../../../docs/proposals/0242_staged_swift_migration.md)
examples against expected results and separate Python lint and next-move
observations. It also compares four fields on temporary copies of the
checkout's spec nodes. The log identifies each example by digest and
reports the graph manifest digest. Controls exercise missing and changed
inputs and a simulated write. A before/after comparison detects persistent
file content changes in the test workspace. It cannot detect transient
writes or changes outside that directory.

Set `SPECGRAPH_BOOTSTRAP_LAUNCHER` to an absolute path to a restored
`specgraph-runtime` to use that engine for the two Python CLI calls.
The graph field comparison still uses the checkout's Python YAML loader.
Record both revisions when they differ. The [CI job](../../../.github/workflows/specgraphkit.yml)
uses the checked-out Python tools. The normal Python test suite can run
without Swift.
