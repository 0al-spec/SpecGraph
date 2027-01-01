# Model and subagent selection

These defaults guide new sessions and permitted delegation. A skill cannot switch the running model. Respect explicit model, effort and scope choices. Check available IDs and efforts before a new assignment. If a requested model is unavailable, report it before substituting. No weekly quota savings are assumed.

| Work | Suggested model | Who handles it |
|---|---|---|
| Git status, hashes, known checks, JSON counts, CI state | Current session + CLI | Lead runs the command once. No worker. |
| S0 inventory, fixture classification, extracting failures from many reports | `gpt-6-luna` medium | One read-only scout when filtering locally still leaves substantial input. Return paths and exceptions. |
| S1–S3 Swift reader, one named SpecificationCore rule, graph query, focused tests | `gpt-6.2-sol` medium | Lead implements one leaf. Delegate to one writer only if the lead has separate work. Use low for a mechanical edit. |
| Reproducible but unexplained Python/Swift mismatch | `gpt-6.2-sol` high | Give the investigator a minimal failing pair, expected contract and previous attempt. Return a reproducer and cause. |
| Viewer, screenshot or browser behavior | `gpt-6.1-terra` medium | One visual check when the criterion is visual. Return a screenshot and observed difference. |
| Conflicting policies, authority transfer, recovery after a partial write, S4–S5 design | `gpt-6.3-astra` high | Lead or one independent reviewer for the bounded decision. Explain risks, recovery and human decision needed. |

Choose by the current question. A routine S5 log check still uses CLI. Escalate only the unresolved part after one focused attempt or immediately for a high-impact design decision. Fix missing inputs or tools directly. Stop duplicate retries. Respect required reviews.

## Delegation budget

- Solo by default. When authorized, start with one worker. Add a second only for independent work with disjoint outputs or a justified independent review. No recursive delegation or duplicate runs for consensus.
- Use a fresh context when possible. Send only the task packet below plus required instructions. Keep one writer per path. The lead owns integration and verifies the decisive evidence.
- Reuse a worker for a scoped follow-up. Preserve full logs locally. Return at most five bullets unless the task requires more.

```text
Role and single question | stage, spec#criterion, revision
Read paths | allowed writes or read-only | one check and expected result
Return verdict, evidence path, delta and blocker. Stop at scope boundary.
```

For S0, have the lead run both policies against one snapshot and compute the changed IDs locally. If 241 decisions change for one reason, report the rule, count and one example. Investigate only unexplained groups.
