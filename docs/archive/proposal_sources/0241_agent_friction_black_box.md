# Working draft for Black Box

On 12 December 2026 the operator described a recurring cost of product
authoring. Agents looked inside SpecGraph to discover operations such as
YAML formatting. The operator asked whether a black box could expose where
tools, templates or skills fell short. Simplifying installation and reconsidering
the implementation language were related questions.

The agent suggested two proposals, one on observing friction and one on
a staged Swift migration. The operator requested both through SpecDraft.
The comparison arms, instrumentation design and acceptance cases are
agent proposals for review. The request covers drafting only.

## Source boundary

Local SpecDraft sketch `agent-friction-swift`, revision
`b6a92c84ae514ed39bb9cc88ea172d44`, nodes `friction`, `black-box`,
`missing-guidance` and `pilot`. The human `request` links to the agent's
`pair` proposal. The sketch is pre-canonical. These are attributed excerpts
with no independent authentication. Only this summary is published.

## Why the example matters

An operator-selected product run contained evidence of source inspection
and direct script invocation before reaching review. Another command only
searched filenames. Retained structured events covered a subset of the runs.
These observations motivate the controls, and provide no estimate of the
frequency of source dependency. The raw journals remain local.

The [earlier formatting observation](0239_native_yaml_format.md) documents
a related workaround in an installed snapshot. [RFC 0239](../../proposals/0239_native_yaml_format.md)
added a public correction route. The [lint contract](../../proposals/0237_native_spec_yaml_lint.md)
still covers a narrower question than readiness for refinement. These
examples distinguish an interface improvement from a remaining diagnostic gap.
