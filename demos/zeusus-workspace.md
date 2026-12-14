# Zeusus specification workspace

This fixed read-only snapshot comes from the Zeusus source revision recorded in
`runs/candidate_spec_graph.json`. It includes the 49 committed specification
YAML files at that revision, including authored rules and scenarios. The
candidate-graph transport is a view of those specs and preserves their authored
status. The source repository remains the authority, and this snapshot makes no
implementation or approval claim. The graph omits the unresolved link from
`ZEU-SPEC-0052` to `ZEU-SPEC-0051`, whose source was uncommitted at export.
The original YAML retains the reference.

The publication uses a Platform binding produced by an isolated workspace
initialization. The public copy redacts local paths. The bundle is generated
by the SpecGraph static artifact builder in workspace mode. It carries no
game binaries, assets, raw runner logs, or mutable workflow state.
