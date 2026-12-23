# SkillBench transfer · PR review triage

[Русский отчёт](README.ru.md) · [Offline reader](reader.html) · [Paired tables](comparison.md) · [Per-change CSV](comparison.csv) · [Next experiments](NEXT.md) · [Protocol](PLAN.md) · [Scores](results.json)

**The live second decision delivered no measurable benefit here.** Text found 32/33 flagged holdout changes and raised one false alarm. Both graph versions found the same 31/33 with no false alarms. Against text the online graph gained zero and lost one (descriptive block p = 1). This sample cannot establish superiority or equivalence.

| Mode | Holdout detection | False alarms | Primary + extra reads | Solver tokens, all 120 |
|---|---:|---:|---:|---:|
| Text | 32/33 | 1 | 167 + 0 | 528,076 |
| v7 | 31/33 | 0 | 172 + 0 | 193,165 |
| v8 fixed | 31/33 | 0 | 172 + 31 | 193,165 |
| v8 online | 31/33 | 0 | 171 + 31 | 1,509,238 |

Across all 120 changes Sol revised 98 times. Seven choices differed from the next ranked check, with zero immediate gains or losses. The blind Terra check agreed on 120/120 inventories. All 146 calls together used 2,053,987 reported tokens including the audit and shared planning. Each table row counts planning independently. The 98 unbatched revisions alone cost 1,316,073 tokens including wrapper overhead. The 7.8× ratio versus v7 is specific to this harness.

Three examples explain the gap. On q045 text flagged A with four runtime sources and one standalone test path. The rule requires zero test paths. On q059 all arms missed D after checking C and A. On q085 the short-memory expert replaced B with D in both graph versions. The next check was B, pushing the true A out of budget. Text read B then A.

In exploratory controls a fixed pair AB selected on warmup found 29/33. Running the two title-ranked checks with deterministic rules found **32/33 with no false alarms**, reproduced with cold fixed v8. The local scan caught 33/33 in 313 logical reads without a model. The scan computes the same policy predicates as the reference from a second view. It checks consistency, with no claim about semantic code review. Prefer the scan for this kind of inventory. Save model calls for unresolved questions about behavior.

## Scope and independence

The sample contains the latest 120 eligible pull requests in a fixed local
snapshot of a private engineering repository. We walked first-parent merges
backwards, selected ordinary GitHub merge subjects with an original title,
and reversed the sample into chronological order. No selection on the
screening result. All 120 titles are distinct. These are historical titles
at merge time. They can reflect work already done. This is a retrospective
review task, with no attempt to predict a fix from a pre-implementation issue.

We asked which review signals a two-read agent can identify. An inspection
reveals a count or count pair, never the other counts. A means a runtime
source path changed without a separate test path. B means a configuration
or interface path changed. C means a path disappeared. D means a deployment
or workflow path changed. [Exact predicates](PLAN.md) were fixed before
solver calls. Inline Rust tests, test quality and actual defects are outside
these rules. The first 24 changes warm up the graph policies. On the final
96 they continue learning chronologically from their own observed checks.
The reported detection denominator includes only changes with at least one
reference signal. Any correct observed signal counts once. Absence of a hit
in two reads is an abstention. It cannot certify that all four checks passed.

Two readers acquired evidence separately. The primary reader parsed local
Git first-parent diffs. The reference reader classified GitHub PR file
metadata with separate regex predicates, including both sides of renames.
They view the same underlying history. One test path count differed (21
versus 23), with no effect on any flag. GitHub counts were available to v8
only as a second view of a selected finding. The complete reference was
withheld from selection. An independent Terra pass applied all rules to the
reference counts without titles or predictions. It was a cross-check, never
the scoring authority. No production action was authorized or attempted.

## Arms

All arms share fresh title-only Sol rankings. No generated incident,
technician note, PR body, source code, correctness label or old completion
was supplied. Calls used Inference Lab requested profiles. The provider
did not attest to the underlying model identity.

| Mode | First check | Continuation |
|---|---|---|
| Text | first ranked | Sol applies the written rules to counts and can request one other read |
| v7 | stock online memory | next unused ranked probe |
| v8 fixed | v8 online memory | next unused ranked probe plus confirmation on a hit |
| v8 online | v8 online memory | fresh Sol selection after a checked miss plus confirmation on a hit |

The graph adapter maps A to a missing evidence link, B to deviation from
zero interface touches, C to contradiction of path retention and D to
refutation of zero deployment touches. The projection is deterministic and
already carries domain knowledge. It is not a test of free-form log parsing.
The v8 callback sees the original title, order, inspected count, checked
negative label and remaining menu. It runs synchronously, one decision per
miss. Text calls batch up to ten decisions. Model rankings and text batches
use a fixed shuffle. Batching, wrapper context and token costs differ.

Each mode has a separate chronological trajectory. The online versus fixed
comparison can therefore include different histories. We also count local
switches against the next ranked probe at the same actual first read, with
no counterfactual retraining. The two-sided sign-flip calculations use
eight contiguous blocks of twelve. Dependence across changes, low event
counts and one run limit inference. The following extra baselines are
exploratory. A fixed pair maximizes coverage on the initial 24 local
inventories, ties broken alphabetically. Title-only takes the first two
ranked checks. A simple scan checks A through D until first detection.
All counts come from a single file inventory per source. Logical reads
are not network requests. Checking all four locally is cheap.

## Reproduction

From an installed checkout, use the commands below. The wheel needs no
private infrastructure to replay the public observations.

~~~sh
skillbench transfer benchmarks/transfer
skillbench transfer benchmarks/transfer --replay --details paired.jsonl
python -m benchmarks.transfer.audit
python -m benchmarks.transfer.export
python -m benchmarks.transfer.inspect_change . "$(git rev-parse HEAD)"
~~~

The last command checks a local commit against its first parent and prints
counts and signals only. The optional `--files PATH` accepts a complete JSON
array of GitHub file metadata. It reads no credentials. Check changes from
a trusted repository.

The [public study](study.json) contains ordered numeric inventories, rankings,
bounded decisions and traces. The [manifest](manifest.json) binds the study,
private input and call ledger to a frozen source snapshot. Public replay
re-executes both graph versions and validates text choices against recorded
decisions. It cannot independently re-fetch the private source or attest
model identity. Private verification via `python -m benchmarks.transfer.audit
--private` also re-derives inventories and verifies the packet hashes, call
ordering and private receipts. It needs the original private directory in
`R` and checkout in `C`. The [preparation utility](prepare.py) illustrates
selection for a separate, authorized repository. Fresh generation needs a
compatible Inference Lab host, a new private directory and permission to send
titles and counts to the model. Never commit private inputs or job logs.
