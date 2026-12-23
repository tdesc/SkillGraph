# SkillBench 9 · Cost and accuracy on held-out real changes

[Русский отчёт](README.ru.md) · [Protocol](PLAN.md) · [Results](results.json) · [CSV](comparison.csv) · [By episode](episodes.csv) · [API](../../V9.md)

**The scheduling change accounts for most observed savings.** At Medium the governor cut total tokens by 82.73% and the observed joint score rose by one task. At High the reduction was 82.48% and the score rose by two tasks. Every arm got all 48 exact review decisions right. The remaining errors were title matches.

| Condition | Joint /48 | Distinguishable /44 | Calls | Input | Output | Total | Seconds per case |
|---|---:|---:|---:|---:|---:|---:|---:|
| Plain Medium | 32 | 32 | 48 | 791,856 | 1,761 | 793,617 | 5.86 |
| Plain High | 32 | 31 | 48 | 791,886 | 3,584 | 795,470 | 6.76 |
| v9 Medium | 33 | 32 | 8 | 136,294 | 749 | 137,043 | 1.24 |
| v9 High | 34 | 33 | 8 | 136,294 | 3,076 | 139,370 | 2.35 |

With v9, Medium won two cases, lost three and tied 43 against High. The two levels received the same number of input tokens. Medium used 75.65% fewer reported output tokens but only 1.67% fewer total tokens. Its summed service time dropped by 47.2%. With plain scheduling Medium saved 0.23% of total tokens. These totals include the host overhead. All 112 calls used 1,865,500 reported tokens.

Use Medium for the first pass when throughput matters. Keep High available for ambiguous decisions and expensive errors. Selective escalation needs its own holdout with an observable trigger. This run does not establish non-inferiority or test a live deployment.

## Design

We took 48 first-parent PR merges from a pinned private engineering repository,
excluding every PR in the earlier transfer study. Four changes were newer and
44 were older unseen changes. This is a retrospective holdout. The actual
titles, paths and GitHub file inventories were acquired before inference.
The task format was constructed for this experiment. It does not measure
repairing a bug or writing code.

Each PR supplies two independently scored decisions.

1. **Title linkage.** Given the first six changed paths in lexical order
   (last two components only), identify the original title among four real
   titles from neighboring merges. Position is shuffled per item. Within a
   batch no two items share the same candidate group. Two pairs of changes
   had identical visible paths inside their group. We kept them and also
   report a separate 44-item slice that excludes these ties.
2. **Exact review signals.** Apply all [four transfer rules](../transfer/PLAN.md)
   to local file counts. Score the exact set against a separate parser of
   GitHub PR file metadata. This verifies consistency of two views of one
   history. A review signal is not proof of a defect.

Joint success requires both decisions. Terra or another LLM judge was
unnecessary. The recorded merge association and the GitHub inventory supply
the two keys. The title linkage task is a narrow semantic proxy. Shared
words between filenames and titles can help. The solver receives no extra
technician note, reference key, previous answer or source diff.

## What changed between arms

All calls requested the same Astra profile at either Medium or High through
Inference Lab. The host verified the requested effort and CLI enforcement
for each call. The backend did not expose a served model identity or a
separate reasoning counter. These settings are independent of the interactive
Codex session. Every response was collected fresh.

Plain sends both tasks together, one PR per call. v9 executes numerical
checks locally, projects the remaining semantic data and batches six PRs per
call. The semantic evidence is identical. The ungoverned control shares the
same transport and validation code, with local resolution disabled and a
batch size of one. This comparison tests the combined scheduling policy.
It cannot isolate the contribution of shorter inputs from batching or
generalize the observed overhead to other providers.

Calls were scheduled in a fixed randomized order with two workers. Compare
effort *within* a schedule. The [timing table](timing.json) sums observed
host call durations, including transport. Dividing by 48 measures amortized
service time. It does not measure latency for a single interactive question
or wall time with concurrent workers. Token totals include the wrapper,
count cached input once, and do not estimate billing.

Paired wins and losses compare the numerator arm with the denominator.
The descriptive sign-flip tail probability uses twelve groups of four
titles. Batches can introduce other dependencies. A single run and a small
sample cannot establish equal reasoning quality.

## Replay

~~~sh
skillbench v9 benchmarks/v9 --replay --details decisions.jsonl
python -m benchmarks.v9.audit
python -m benchmarks.v9.export
~~~

The [study](study.json) contains anonymous decisions, counts, match keys and
usage. Public replay re-executes the scheduler and numerical rules with
opaque semantic items and observed answers. It cannot rerun private model
inference. The [manifest](manifest.json) pins inputs, receipts and source.
Private verification additionally checks Git, saved GitHub file inventories,
the original payload digests, effort controls and private decisions via
`python -m benchmarks.v9.audit --private`. It requires the private host paths
in `C` and `R`. No original titles, paths or model response logs are published.
