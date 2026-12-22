# SkillBench v4 · Routing and composition

[Study protocol](METHOD.md) · [Frozen plan](plan.json) · [230 Core tasks](../core230/tasks.json) · [30 new compound tasks](composition.json) · [Raw responses and usage](calls.jsonl) · [Scores](results.json) · [Audit](audit.json)

**The strongest practical effect was on the Luna profile.** On the 30 compound questions it gained four correct answers with schema filtering versus the same multi-check policy using the complete menu. Terra lost one, Astra and Sol tied. The comparison gives no evidence of a universal benefit from filtering. Every record had a unique compatible schema, which makes these routing tasks unusually well specified.

Across all 260 questions, v4 consumed **20–22% fewer total tokens than the filtered text arm** on each profile. Text answered more questions correctly on three profiles. No monetary cost was inferred. The IDs below are the requested profiles. No call supplied the served model ID.

## Same questions, fresh responses

A is the unaided model. T supplies full Markdown for eligible checks. F selects at most one graph from a flat menu. M allows multiple calls from that same menu. V uses v4 eligibility and multiple calls. Graph arms deliver local decisions directly. Every decision is scored against the original author key. A tie means the two arms had equal correctness.

### Core · 10 questions per public skill

| Requested model | A · Alone | T · Text | F · Single | V · v4 | V-F pp | Win / tie / loss |
|---|---:|---:|---:|---:|---:|---:|
| gpt-6-luna | 149/230 (64.78%) | 183/230 (79.57%) | 207/230 (90.00%) | 212/230 (92.17%) | +2.17 | 15 / 205 / 10 |
| gpt-6.1-terra | 212/230 (92.17%) | 230/230 (100.00%) | 229/230 (99.57%) | 228/230 (99.13%) | -0.43 | 0 / 229 / 1 |
| gpt-6.3-astra | 225/230 (97.83%) | 230/230 (100.00%) | 229/230 (99.57%) | 229/230 (99.57%) | +0.00 | 0 / 230 / 0 |
| gpt-6.2-sol | 218/230 (94.78%) | 229/230 (99.57%) | 221/230 (96.09%) | 226/230 (98.26%) | +2.17 | 5 / 225 / 0 |

Astra V matched all 230 intended routes including abstentions. Its one label disagreement is T195. With two active runs and `slots: 1` the author read one free slot, while the implementation treats the field as total capacity. The original task, disputed label and graph were retained in all arms. Across the four profiles the V route counts were 213, 229, 230 and 227. Each lost exactly one decision at the graph label stage.

### Composition · three records per question

| Requested model | A · Alone | T · Text | F · Single | M · Multiple | V · v4 | V-M pp | Win / tie / loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| gpt-6-luna | 8/30 (26.67%) | 4/30 (13.33%) | 1/30 (3.33%) | 14/30 (46.67%) | 18/30 (60.00%) | +13.33 | 7 / 20 / 3 |
| gpt-6.1-terra | 28/30 (93.33%) | 30/30 (100.00%) | 6/30 (20.00%) | 30/30 (100.00%) | 29/30 (96.67%) | -3.33 | 0 / 29 / 1 |
| gpt-6.3-astra | 30/30 (100.00%) | 30/30 (100.00%) | 6/30 (20.00%) | 30/30 (100.00%) | 30/30 (100.00%) | +0.00 | 0 / 30 / 0 |
| gpt-6.2-sol | 28/30 (93.33%) | 30/30 (100.00%) | 6/30 (20.00%) | 28/30 (93.33%) | 28/30 (93.33%) | +0.00 | 0 / 30 / 0 |

**Compare V with M to isolate the menu change.** Both allow all three calls. The flat single-check arm F has a ceiling of 6/30 because 24 questions require at least two records. Its score illustrates a capacity limit. It is not a fair estimate of the effect of schema filtering.

* Luna gained seven decisions and lost three against M. This is a net gain of 13.33 percentage points on 30 questions.
* Terra chose the right two calls on C18 but incorrectly marked a requested fact as missing.
* Astra reached the ceiling even in A. This set cannot resolve further gains on that profile.
* Sol dropped one of two requested applications of the same check in C28 and C29, in both M and V.

The graph result agreed with the authors for all 57 requested composition slots. No reference route was fed to the models. The [diagnostic](audit.json) covers 264 reference calls including Core, with T195 the sole disagreement.

## Whole study per requested profile

All rows cover the same 260 questions. M has only 30 observations and is therefore reported separately above. The token comparison is per complete run of one arm. It includes client overhead.

| Profile | A | T | F | V | T tokens | V tokens | V reduction from T |
|---|---:|---:|---:|---:|---:|---:|---:|
| gpt-6-luna | 157 | 187 | 208 | 230 | 317,407 | 247,779 | 21.94% |
| gpt-6.1-terra | 240 | 260 | 235 | 257 | 325,517 | 255,940 | 21.37% |
| gpt-6.3-astra | 255 | 260 | 235 | 259 | 314,302 | 244,739 | 22.13% |
| gpt-6.2-sol | 246 | 259 | 227 | 254 | 341,042 | 271,771 | 20.31% |

The measured study used **220 calls, 4,280 decisions and 4,579,136 tokens** in 890.5 seconds of wall time. Input was 4,542,328 tokens, including 1,222,912 cached. Output was 36,808. Three independent author sessions consumed another 74,143 tokens. The full observed total including authors was 4,653,279.

The public [freeze commit](https://github.com/tdesc/SkillGraph/commit/95f52493dd8c81a5783b7a95aa787e4bbdd91d98) pins the code and keys before the measured run. The composition authors worked in fresh contexts with a prescribed layout. Their model families also appear among the evaluated profiles. These are project-run comparisons on structured observations. They provide no independent verification of backend model identity or general-purpose engineering ability.

## Inspect or reproduce

From this checkout after `python -m pip install .`, run the following. All commands work offline. The standalone Russian reader supports comparison by profile, pair, task and token count. The original questions and reference explanations are in English.

```sh
skillbench tokens benchmarks/v4/calls.jsonl
skillbench v4 benchmarks/v4 --details decisions.jsonl
python -m benchmarks.v4.audit
python -m benchmarks.v4.report > skillbench-v4.html
```

See the [protocol](METHOD.md) for running fresh inference, the [v4 user guide](../../V4.md) for executing a plan and [authoring evidence](authoring.json) for the new inputs.

## Breakdown by skill

Correct answers out of ten. Each cell follows A / T / F / V order. The small groups are descriptive.

| Core skill | gpt-6-luna · A/T/F/V | gpt-6.1-terra · A/T/F/V | gpt-6.3-astra · A/T/F/V | gpt-6.2-sol · A/T/F/V |
|---|---:|---:|---:|---:|
| agent-session-audit | 5 / 7 / 9 / 9 | 9 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 9 / 10 / 9 / 10 |
| audit-architecture-conformance | 7 / 10 / 9 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| causal-chain-test-audit | 4 / 10 / 9 / 10 | 8 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 9 / 10 / 9 / 10 |
| circuit-breaker | 8 / 6 / 10 / 10 | 9 / 10 / 10 / 10 | 9 / 10 / 10 / 10 | 9 / 10 / 10 / 10 |
| closed-loop-verifier | 5 / 6 / 9 / 9 | 7 / 10 / 10 / 10 | 8 / 10 / 10 / 10 | 7 / 10 / 10 / 10 |
| coordinate-agent-tests | 5 / 7 / 8 / 9 | 9 / 10 / 9 / 9 | 10 / 10 / 9 / 9 | 9 / 10 / 9 / 9 |
| fable-review | 8 / 9 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| first-causal-break-hunter | 6 / 8 / 8 / 10 | 9 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| git-pr-velocity | 6 / 10 / 10 / 8 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| graph-risk-repair | 4 / 8 / 9 / 9 | 7 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 8 / 9 / 10 / 10 |
| human-readable | 7 / 7 / 10 / 8 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| hypothesis-driven-closed-loop | 6 / 8 / 8 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 9 / 10 |
| llm-cost-tracker | 7 / 9 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 9 / 10 |
| nla-operator-critic | 8 / 8 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| nobody-asked | 7 / 7 / 9 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| playwright | 9 / 10 / 9 / 8 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| schema-contract-audit | 7 / 8 / 9 / 9 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| silent-unwired | 7 / 7 / 9 / 10 | 8 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 9 / 10 / 10 / 10 |
| skill-router | 6 / 8 / 6 / 6 | 9 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| swe-repair-cycle | 5 / 9 / 9 / 9 | 7 / 10 / 10 / 10 | 8 / 10 / 10 / 10 | 8 / 10 / 10 / 10 |
| unnecessary-gate-audit | 7 / 8 / 9 / 9 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 8 / 8 |
| wasted-time | 6 / 6 / 9 / 9 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 |
| why-is-that | 9 / 7 / 9 / 10 | 10 / 10 / 10 / 9 | 10 / 10 / 10 / 10 | 10 / 10 / 8 / 9 |

## Detailed usage and accuracy

“Route + flag” requires the exact set of calls, including any skipped slots, and the correct missing-fact signal. “Missing cases exact” counts fully correct decisions among the 23 Core and nine composition cases containing an unobserved fact. Cached counts are included in input. Times sum observed provider calls, which can run concurrently.

### Core

| Profile · arm | Exact | Route + flag | Missing cases exact | Batches | Input | Cached | Output | Total | Tokens / hit | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gpt-6-luna · A | 149 | — | 12 | 10 | 185,255 | 56,832 | 1,279 | 186,534 | 1,251.91 | 59.66 |
| gpt-6-luna · T | 183 | — | 11 | 10 | 248,026 | 71,040 | 1,268 | 249,294 | 1,362.26 | 69.49 |
| gpt-6-luna · F | 207 | 208 | 10 | 10 | 189,661 | 42,624 | 1,696 | 191,357 | 924.43 | 66.48 |
| gpt-6-luna · V | 212 | 213 | 19 | 10 | 189,415 | 56,832 | 1,655 | 191,070 | 901.27 | 64.35 |
| gpt-6.1-terra · A | 212 | — | 23 | 10 | 191,531 | 133,632 | 1,256 | 192,787 | 909.37 | 59.57 |
| gpt-6.1-terra · T | 230 | — | 23 | 10 | 254,294 | 103,936 | 1,253 | 255,547 | 1,111.07 | 59.86 |
| gpt-6.1-terra · F | 229 | 230 | 23 | 10 | 195,931 | 103,936 | 1,669 | 197,600 | 862.88 | 65.64 |
| gpt-6.1-terra · V | 228 | 229 | 23 | 10 | 195,677 | 148,480 | 1,667 | 197,344 | 865.54 | 75.68 |
| gpt-6.3-astra · A | 225 | — | 23 | 10 | 182,889 | 0 | 1,442 | 184,331 | 819.25 | 75.91 |
| gpt-6.3-astra · T | 230 | — | 23 | 10 | 245,646 | 0 | 1,272 | 246,918 | 1,073.56 | 77.09 |
| gpt-6.3-astra · F | 229 | 230 | 23 | 10 | 187,295 | 28,416 | 1,669 | 188,964 | 825.17 | 82.77 |
| gpt-6.3-astra · V | 229 | 230 | 23 | 10 | 187,049 | 28,416 | 1,688 | 188,737 | 824.18 | 89.08 |
| gpt-6.2-sol · A | 218 | — | 23 | 10 | 202,821 | 79,360 | 2,186 | 205,007 | 940.40 | 82.48 |
| gpt-6.2-sol · T | 229 | — | 23 | 10 | 265,578 | 63,488 | 1,997 | 267,575 | 1,168.45 | 79.27 |
| gpt-6.2-sol · F | 221 | 222 | 23 | 10 | 207,221 | 31,744 | 2,740 | 209,961 | 950.05 | 91.76 |
| gpt-6.2-sol · V | 226 | 227 | 23 | 10 | 206,967 | 79,360 | 2,662 | 209,629 | 927.56 | 93.17 |

### Composition

| Profile · arm | Exact | Route + flag | Missing cases exact | Batches | Input | Cached | Output | Total | Tokens / hit | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gpt-6-luna · A | 8 | — | 1 | 3 | 55,892 | 0 | 409 | 56,301 | 7,037.62 | 17.63 |
| gpt-6-luna · T | 4 | — | 1 | 3 | 67,718 | 14,208 | 395 | 68,113 | 17,028.25 | 17.54 |
| gpt-6-luna · F | 1 | 1 | 1 | 3 | 57,005 | 0 | 393 | 57,398 | 57,398.00 | 17.42 |
| gpt-6-luna · M | 14 | 14 | 2 | 3 | 56,956 | 0 | 495 | 57,451 | 4,103.64 | 21.52 |
| gpt-6-luna · V | 18 | 18 | 5 | 3 | 56,246 | 14,208 | 463 | 56,709 | 3,150.50 | 17.58 |
| gpt-6.1-terra · A | 28 | — | 9 | 3 | 57,781 | 14,848 | 369 | 58,150 | 2,076.79 | 17.25 |
| gpt-6.1-terra · T | 30 | — | 9 | 3 | 69,601 | 29,696 | 369 | 69,970 | 2,332.33 | 16.29 |
| gpt-6.1-terra · F | 6 | 6 | 6 | 3 | 58,876 | 14,848 | 351 | 59,227 | 9,871.17 | 16.37 |
| gpt-6.1-terra · M | 30 | 30 | 9 | 3 | 58,839 | 44,544 | 467 | 59,306 | 1,976.87 | 19.70 |
| gpt-6.1-terra · V | 29 | 29 | 9 | 3 | 58,129 | 14,848 | 467 | 58,596 | 2,020.55 | 19.52 |
| gpt-6.3-astra · A | 30 | — | 9 | 3 | 55,179 | 0 | 382 | 55,561 | 1,852.03 | 23.55 |
| gpt-6.3-astra · T | 30 | — | 9 | 3 | 67,015 | 0 | 369 | 67,384 | 2,246.13 | 24.76 |
| gpt-6.3-astra · F | 6 | 6 | 6 | 3 | 56,292 | 0 | 364 | 56,656 | 9,442.67 | 21.81 |
| gpt-6.3-astra · M | 30 | 30 | 9 | 3 | 56,249 | 0 | 467 | 56,716 | 1,890.53 | 23.65 |
| gpt-6.3-astra · V | 30 | 30 | 9 | 3 | 55,535 | 0 | 467 | 56,002 | 1,866.73 | 22.45 |
| gpt-6.2-sol · A | 28 | — | 9 | 3 | 61,084 | 0 | 486 | 61,570 | 2,198.93 | 21.11 |
| gpt-6.2-sol · T | 30 | — | 9 | 3 | 72,910 | 31,744 | 557 | 73,467 | 2,448.90 | 21.66 |
| gpt-6.2-sol · F | 6 | 6 | 6 | 3 | 62,185 | 0 | 679 | 62,864 | 10,477.33 | 24.60 |
| gpt-6.2-sol · M | 28 | 28 | 9 | 3 | 62,144 | 0 | 754 | 62,898 | 2,246.36 | 26.92 |
| gpt-6.2-sol · V | 28 | 28 | 9 | 3 | 61,436 | 15,872 | 706 | 62,142 | 2,219.36 | 24.85 |
