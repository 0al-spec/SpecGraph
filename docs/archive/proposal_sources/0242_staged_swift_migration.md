# Working draft for a Swift runtime

On 12 December 2026 the operator raised the cost of distributing a Python
environment alongside a source snapshot, the size of Supervisor and the
opportunity to reconsider legacy behavior. The operator then asked about
Swift because they can personally inspect Swift code and have limited
experience reviewing Rust. Performance was not the deciding factor.

The agent proposed evolving [0050](../../proposals/0050_swift_typed_tooling_lane.md)
through a typed core, comparisons with existing behavior and a single
authorized writer for each operation. The operator asked for two proposals
through SpecDraft. The proposed sequence, component boundaries and test
matrix are agent design choices. Their implementation remains undecided.

The operator then asked how to branch and freeze Python while developing
SpecGraph through bootstrapping. The agent proposed one mainline, a fixed
Python reference and successive generations checking the next change.
The operator agreed to document this process and try a separate installed
engine on a changing checkout. That assent covers the proposal and local
experiment. Selecting a release, changing governance and switching writers
remain separate decisions.

After the trial, the agent initially described the change in verdict as
an isolation defect. The operator clarified that a successor's ability to
change its own checks is a goal of the rewrite. The comparison procedure
in RFC 0242 is an agent proposal. The synthetic policy was never proposed for use.

## Source boundary

Local SpecDraft sketch `agent-friction-swift`, initial revision
`b6a92c84ae514ed39bb9cc88ea172d44`. Nodes `delivery`, `supervisor` and
`swift` carry the operator's concerns. The agent's `authority` and `pilot`
notes describe a possible route. The human `request` links to the agent's
`pair` proposal. Revision
`ae6f7d3db12b4e7198ed2000af1fa36c` adds `bootstrapping`, `branch-question`
and `freeze-question`. The reply `bootstrap-assent` links to the agent's
`bootstrap-probe`. In revision `647de326b5544078814c4c4306f53bca`,
`policy-evolution` clarifies the agent's `observed-policy-change` observation.
This is an attributed, pre-canonical summary. Raw discussion and private
project data remain local.

## Engineering observations

At SpecGraph `3cd8afea`, `make architecture-metrics` reports 60,988 lines
in the legacy Supervisor, 4,689 lines in its largest function and zero files
in the new Supervisor package checked by the style gate. The
[roadmap](../../supervisor_refactor_roadmap.md) records 60,390 lines at its
earlier baseline. These measurements describe concentration of code. They
cannot establish that another language would improve the product.

For a synthetic canonical node with an acceptance list and valid timestamps,
replacing `status: idea` with `status: draft` preserved a passing lint result
but changed the status check to rejection. The relevant implementations are
[lint](../../../tools/spec_yaml.py), [next move](../../../tools/product_workspace_next_moves.py)
and [Supervisor](../../../tools/supervisor.py). This is a comparison fixture,
with separate scopes for each result. The companion
[Black Box proposal](../../proposals/0241_agent_friction_black_box.md)
asks how well the public interface communicates those scopes.
