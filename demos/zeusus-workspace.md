# Zeusus specification workspace

This fixed read-only snapshot comes from the Zeusus source revisions recorded in
`runs/candidate_spec_graph.json`. It includes 50 committed specification YAML
files, including authored rules and scenarios. The City Council specification
`ZEU-SPEC-0051` comes from the nested product workspace's committed revision.
Its publication resolves the previously missing link from `ZEU-SPEC-0052`.
The candidate-graph transport preserves authored status. The source
repositories remain authoritative.

The publication uses a Platform binding produced by an isolated workspace
initialization. The public copy redacts local paths. The bundle is generated
by the SpecGraph static artifact builder in workspace mode. It carries no
game binaries, assets, raw runner logs, or mutable workflow state.
