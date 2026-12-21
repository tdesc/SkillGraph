# Fresh paired evaluation of automatic v3

This test compares the full Markdown procedure, frozen v2 at b8be065 and v3 at 852ac95 with automatic operation selection. It measures closed-choice decisions on new inputs for existing skills. It does not measure end-to-end software delivery.

| Measurement | Text | v2 | v3 auto |
|---|---:|---:|---:|
| Correct out of 92 | 52 | 57 | 61 |
| Accuracy, % | 56.52 | 61.96 | 66.3 |
| All four correct, groups | 5 | 8 | 6 |
| Local decisions | 0 | 14 | 10 |
| Model calls | 23 | 25 | 26 |
| Input tokens | 39479 | 18350 | 27913 |
| Output tokens | 338 | 356 | 319 |
| Missing answers | 0 | 12 | 2 |
| Total elapsed, s | 483.6 | 341.9 | 370.5 |
| Separate controls, correct out of 12 | 12 | 3 | 12 |

## Where the four extra hits came from

V3 produced ten fewer missing answers, at the cost of 52.1% more input tokens than v2. Both graphs answered 79 items. On this shared subset, v2 got 57 right and v3 got 56. On the other 13, v3 recovered five correct labels and v2 got none. This exploratory breakdown depends on the observed outputs. The primary comparison still includes all 92 items.

The clearest regression is G12. An instruction to classify the earliest mismatch followed the main question. V3 treated it as a second task and abstained from native delivery tracing. The model got zero of four correct. V2 ran the local computation and got four of four. This motivates testing how the selector handles multi-sentence instructions before changing defaults.

## Paired differences

Positive differences favor v3. Item and group counts are wins, ties and losses for v3 in that order. Each skill contributes four decisions. The intervals resample complete skills, preserving within-batch dependence.

| Baseline | Delta, percentage points | 95% cluster interval | Items | Skills | Exact sign test p |
|---|---:|---:|---|---|---:|
| Text | +9.78 | +0.00 … +18.48 | 13 / 75 / 4 | 9 / 12 / 2 | 0.06543 |
| v2 | +4.35 | -9.78 … +17.39 | 11 / 74 / 7 | 8 / 12 / 3 | 0.22656 |

On the primary set, the two graph variants sent identical, nonempty prompt sequences in 3 groups. All 12 predictions matched between graphs in those groups. Model sampling can move the totals even when routing does not change.

The separate controls ask for an archived field while supplying unrelated input columns that match a local operator. Native computations on this task are unintended. The three groups contain 12 rows and deliberately stress a known v2 failure mode. Native decisions were 12 for v2 and 0 for v3. An incidental match still counts toward label accuracy. The controls are excluded from primary scores, timings and tests.

## Method and limitations

- The same author designed the cases and implementation. The 23 private source documents were used in earlier development. All 92 primary inputs and 12 controls are new. No per-skill operation hints were supplied. Source hashes, questions, keys, order, code and analysis plan were fixed before generation.
- Full text used the direct regression wrapper. Graphs used their native context policy, stop conditions, typed computations and format repair. Each arm saw the same task, options and input order. Arm order rotated through all six permutations. The test compares complete pipelines, including their different wrappers and retry policies.
- Python 3.12.9, LangGraph 1.0.1, PyYAML 6.0.4. The local model was Qwen2.5-7B-Instruct-4bit on MLX, with a 96-token output limit per call and fresh requests without conversation history. The client requested temperature 0. The running gateway source maps zero to 0.7. Treat sampling as stochastic. No fixed sampling seed or immutable model-weight revision was observed.
- 80 HTTP completions (74 primary, 6 controls) were individually matched to distinct gateway usage events by time, reported model, latency and token counts. No stored completion was used as input or as a substitute for inference. Times cover execution and retries, excluding compilation. They depend on machine load.
- Scores use exact label matches. A missing answer is a miss. The sign test is two-sided on non-tied skill groups. Percentile intervals use 20,000 paired resamples with seed 7403. A single model, authored tasks and a small set of skills limit generalization. The diagnostic prompt comparison is exploratory.

## Recompute the table

Run `python benchmarks/holdout/score.py` from the repository root. The standard-library scorer uses the anonymized [paired data](paired.json). Each hit vector follows the shared item order within its four-item group. Missing indices are zero-based. Timings are rounded to milliseconds per group. No private source text, model output or machine path is included. This allows arithmetic verification. A fresh replication with the exact same inputs requires the private corpus and cases.

SHA-256 of the private pre-run lock manifest is `f9353f6087d8c79fdb9d69f17b165e42216d687fe26c7335351bff9c78d90e27`.
