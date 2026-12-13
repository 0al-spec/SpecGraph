# Why check cycles before recommending work?

The operator asked the agent to continue the staged SpecGraph migration
under the existing review and resource limits. The agent proposed checking
cycles in Swift and documenting a possible transfer of the preview portion
of `--dry-run`. The operator authorized continued investigation and
implementation of the comparison. Adoption of a new route remains open.

## Reproduction from S3.1

The Python reference was restored from
`3cd8afea4f207974b67b5f84d048a3c0751f62b1`. The Swift probe was built at
`61844ce95fe91bbb5801e6810e4445a90072aaf9` and its source tree was merged
unchanged in [#947](https://github.com/0al-spec/SpecGraph/pull/947).
The Python selector and policy matched the restored reference.

1. Copy the 72-node graph and local queues to a disposable workspace.
   On the observed snapshot both implementations chose `SG-SPEC-0068`
   for ordinary refinement.
2. Append that ID to its own `depends_on`. Run the installed Python
   Supervisor with `--dry-run` against the copy. Export the same copy
   with `tools/specgraphkit_snapshot.py --workspace DIR` and feed the
   resulting bytes to the S3 command.
3. Python stopped with exit 1 and the self-edge. The raw Swift query
   returned exit 0, selected the same ID and reported `ancestor_reconcile`.
   The missing check belongs before selection. Keep cycle-tolerant
   inspection available.

The observed clean snapshot SHA-256 was
`a15a3c9359cd801ac23f69fbb561ecd597c6eacbc88fc5fa118e06dc82e82240`.
The changed snapshot SHA-256 was
`004853834dff066e7a496c587de89289ed81fa100566400a9ab496d3d8a8f762`.
Local queue contents are excluded. For a portable counterexample, use
one outlined node A with `depends_on: [A]` and empty queues. The required
preflight result is a closed path A → A, independent of queue contents.

## Source boundary

Agent summary from local SpecDraft `agent-friction-swift`, revision
`4b9ca33c57e24d52840d806f37894158`. The operator's response in
`s4-continue` refers to the agent's proposal in `s4-offer`. The observed
gap and the recovery trial are recorded separately in `s4-cycles` and
`s4-recovery`. These are pre-canonical records. The command name and
comparison contract are agent proposals.
