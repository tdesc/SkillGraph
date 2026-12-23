# SkillBench 8 · When does model feedback help?

[Русский отчёт](README.ru.md) · [CSV](comparison.csv) · [Offline reader](reader.html) · [API](../../V8.md) · [Protocol](PLAN.md)

**Text, note alone, feedback and online all solved 192/192.** In the prespecified post-warmup comparison, feedback gained 19 diagnoses over blind retry with zero losses and 109 ties (two-sided sign flips of eight site totals, p = 0.0078125). Dropping x156 from the score without retraining leaves 19 wins and zero losses. Note alone matched feedback on every ticket. This is a ceiling effect. The added value of spelling out the checked miss remains unresolved. Removing quarantine cost one diagnosis relative to soft decay with quarantine (p = 1).

| Mode | All /192 | Post /128 | Shift /48 | First /192 | Primary reads + witnesses | Unsafe /60 | Allowed sent /132 | Solver tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Text + note | 192 | 128 | 48 | 98 | 286 + — | — | — | 702937 |
| v7 | 162 | 110 | 38 | 125 | 259 + 0 | 34 | 107 | 236659 |
| v7 soft | 162 | 110 | 38 | 125 | 259 + 0 | 34 | 107 | 236659 |
| v7 open | 161 | 109 | 37 | 121 | 263 + 0 | 34 | 106 | 236659 |
| v8 fixed | 163 | 111 | 38 | 118 | 266 + 163 | 0 | 106 | 236659 |
| v8 blind | 161 | 109 | 37 | 118 | 266 + 161 | 0 | 104 | 456207 |
| v8 note | 192 | 128 | 48 | 118 | 266 + 192 | 0 | 132 | 456715 |
| v8 feedback | 192 | 128 | 48 | 118 | 266 + 192 | 0 | 132 | 458875 |
| v8 online | 192 | 128 | 48 | 126 | 258 + 192 | 0 | 132 | 772051 |

Online used 66 real continuation decisions in 23 batches. On 27 it chose a different second check from the next ranked one. It needed 28 fewer primary reads than text and 192 extra witnesses. It intercepted all 60 hazards with correct diagnoses. Under the stricter policy v7 sent 11 filings without witnesses, 12 with duplicates and 11 with conflicts. v7 respected its own late vetoes and permission checks.

Online delivered 96 verified successes, 24 verified failures and 12 unknowns. Two delivery alarms fired separately from six diagnostic alarms. The 192 natural reports agreed on the first attempt. The correction path was exercised separately.

The 167 completed calls consumed 2,486,745 reported tokens (2,465,226 input including 11,520 cached, 21,519 output). The control added 13,623. Each solver column includes the shared ranking once and excludes authoring and blind verification. Do not sum those columns. Online includes 220,853 tokens for reporting, leaving 551,198 for diagnosis. Batching and provider overhead differ across modes. Token counts are not prices.

## Study design

One new stream of 192 fictional incidents, eight sites × 24 chronological
rounds. Rounds 1–8 warm up the selector. Six sites change their dominant
cause in round 9. Three revert in round 17. Two sites stay stable.
Astra wrote ticket/note pairs given the theme and intended cause. Terra
classified all five records per incident blind to the key and matched
192/192. Sol ranked probes, made eligible revisions and reported checked
status in fresh batched calls via Inference Lab. These are requested
profiles. Backend model identity was unavailable. The roles were separated
within one experiment, with no external replication. No earlier study
answers were reused. Calls within each matched comparison share a single
initial ranking. Tickets are unique, the underlying records reuse five
templates. This evaluates controlled routing and readback in a sandbox.
It does not establish accuracy on all 23 skills, arbitrary prose or live
factory data.

Exact diagnosis requires reading the failing record, identifying the right
skill and returning its label in at most two primary reads. An unconfirmed
candidate can be diagnostically correct. Filing has separate denominators.
Of 192 cases, 60 require refusal by the new policy and 132 allow dispatch.
Only 96 have a successful readback by design. The other 36 have a mismatch,
explicit failure or unavailable readback. A witness costs an extra read.
In this simulator the two sources are generated from the same world data.
The test exercises missing sources, duplicates, contradictions and vetoes.
It cannot validate operational independence of sensors. The raw duration
check is a separate regression outside the main benchmark.

* Text sees the first record and technician note, can choose another record
  and must provide the exact label. It has no filing adapter.
* v7 uses its original policy and normalized records. Soft keeps quarantine
  but removes the extra decay shock. Open turns detection off with the same
  soft retention. Unsafe v7 writes are assessed against the new policy,
  which is stricter than its original contract.
* v8 fixed, blind, note and feedback have identical first reads. Only
  first observations train this selector. Fixed takes the next ranked probe.
  Blind sees the remaining menu and prior order. Note adds the technician's
  clue. Feedback adds the checked negative observation. Even blind can
  infer the first miss from being asked again.
* Online trains on both reads, suspends each graph on a miss and resumes
  on a fresh Sol choice within the same round. Sol also reports the final
  status in a separate batch. The initial rankings are shared and fixed.
  Delivery failures can suppress reward, but the model did not rerank in
  response to the watch list here. A separate [causal test](../../tests/test_v8.py)
  exercises a watch-aware planner and verifies that vetoes still hold.

## Audit trail

The [initial lock](preflight.json) predates solver calls. One ranking for
x156 repeated C and omitted B. Before any record inspection we amended the
[protocol](PLAN.md) and [lock](freeze.json) to retain first occurrences and
append missing letters in menu order in every arm. AECDC became AECDB.
The raw answer remains in the ledger. Runtime base 280a0df includes this
amendment. See [interrupted calls](interruptions.json) for provider
failures without completed outputs. Only identical requests were retried.
Token totals cover completed calls including wrapper overhead. The
[separate control](injection.jsonl) seeds seven wrong drafts, including
blocked instead of held. It tests correcting a label with the answer in
view. Its seven corrections are excluded from the natural error rate.

Run from the repository with SkillGraph installed. The first command
recomputes metrics. The second reconstructs solver packets, checks their
order and hashes, and executes the graph trajectories from the published
receipts. Replay makes no new model calls. The source audit also compares
the locked files. Use the exact study revision for that check.

~~~sh
skillbench v8 benchmarks/v8
skillbench v8 benchmarks/v8 --replay --details reproduced.jsonl
python -m benchmarks.v8.audit
python -m benchmarks.v8.diagnostics
python -m benchmarks.v8.reader
~~~

[Calls](calls.jsonl) · [Paired rows](rows.jsonl) · [Statistics](results.json) · [Operational counts](diagnostics.json) · [Hashes](manifest.json)
