# Core 230 · Can an agent choose a skill and deliver its decision?

[Protocol and reproduction](METHOD.md) · [Frozen plan](plan.json) · [Tasks](tasks.json) · [Author key](key.json) · [Raw calls](predictions.jsonl) · [Scores](results.json) · [Diagnostics](diagnostic.json)

**Direct delivery preserved 24 of 24 correct graph results. The model chose an incompatible graph on the other 206 tasks.** Across the full set, the best small-model pipeline was guided reporting with feedback, scoring 47/230. The larger model alone scored 60/230. These scores are too low to recommend autonomous selection from this menu.

Three agents working in separate contexts split the [23 public procedures](../../skillgraph/core_skills/README.md) between them. They wrote ten English questions per procedure, 230 total. Each procedure had nine questions answerable from the supplied data and one about a missing fact. Authors used the instructions, input schemas and possible labels, without implementation code, examples or predictions. The same authors set the answer key. This is a project-run study with independent task authoring and no external replication.

The [freeze commit](https://github.com/tdesc/SkillGraph/commit/5efc27a6da37e129514890c3352ce0206dad9988) committed to the questions, withheld key hash, study design, runner and catalog before measured inference. We collected 1,380 decisions across A–F and 230 separate reference decisions in S. Each of the 2,753 model calls used fresh generation. No arm received a saved model reply. The key was brought into the checkout after packing and hashing the completed records.

## Same 230 questions in every column

All rows except S use Qwen2.5 1.5B Instruct. S uses Qwen2.5 7B Instruct with the same prompts as A. Both models use 4-bit MLX weights. Each question offers shuffled labels. Each routing request offers all 23 procedure names with their field names and one no-tool choice. B must retrieve a procedure before reading its text. D–F use a short Core guide adapted for this menu. F gets its own fresh route and passes through `facts.result` on success. A failed selection in F counts as a miss. B–E can still answer.

| Pipeline | Correct /230 | Accuracy | In scope /207 | Out of scope /23 | Missing | Distinct from earlier inputs /219 |
|---|---:|---:|---:|---:|---:|---:|
| A · 1.5B alone | 29 | 12.61% | 6 | 23 | 0 | 28 |
| B · Selected Markdown | 37 | 16.09% | 19 | 18 | 0 | 37 |
| C · Graph + report | 36 | 15.65% | 16 | 20 | 0 | 35 |
| D · Guided graph + report | 32 | 13.91% | 11 | 21 | 0 | 32 |
| E · D + feedback | 47 | 20.43% | 26 | 21 | 0 | 46 |
| F · Guided graph, direct | 24 | 10.43% | 24 | 0 | 206 | 24 |
| S · 7B alone (reference) | 60 | 26.09% | 37 | 23 | 0 | 60 |

Only the accuracy column gives a percentage. The last column excludes 11 inputs whose event lists or Boolean records match earlier examples, as planned. All 230 questions are distinct. E still leads A–F on the remaining 219.

Uniform guessing among the supplied labels gives an expectation of 49.85/230 (21.67%). Every small-model arm fell below that expectation in this run. The responses skewed toward `unsupported`. A chose it on 210 items and S on 166, although only 23 questions required it. A correct unsupported answer can follow a wrong tool choice.

## Direct delivery versus guided reporting

The prespecified difference F − D was **−3.48 percentage points**. F alone was correct on 17 items and D alone on 25. They had equal correctness on 188. The 95% bootstrap interval for the mean difference across whole skills was **−9.57 to +3.48 points**.

Across skill totals F won 4, tied 2 and lost 17. The two-sided sign test on the 21 untied skills gives p = 0.0072. This tests how often a skill favors one policy. The bootstrap estimates the size of the average difference. Many small losses and a few large gains explain why the sign test and the interval tell different stories. With just three task authors the interval also cannot capture uncertainty from authorship.

| F and D routing outcome | Questions | F correct | D correct |
|---|---:|---:|---:|
| Same successful graph | 24 | 24 | 7 |
| Same graph rejected the input | 204 | 0 | 25 |
| Different selections | 2 | 0 | 0 |
| **Total** | **230** | **24** | **32** |

The 24 successes span only seven skills and are selected by model behavior. On T017 both arms ran `causal-chain-test-audit` and got `sensitive`. D reported `unlinked`. On T012 the question asked which replica served a request. Both arms selected an incompatible graph. D correctly answered `unsupported` while F delivered nothing. This contrast includes recovery after failure as well as result reporting.

## Selection, execution and reporting

| Pipeline | Right skill /207 | Correct abstention /23 | Graph ran | Rejected input | Correct graph label | Correct label lost |
|---|---:|---:|---:|---:|---:|---:|
| B | 25 | 0 | — | — | — | — |
| C | 25 | 0 | 27 | 201 | 25 | 16 |
| D | 24 | 0 | 24 | 206 | 24 | 17 |
| E | 24 | 0 | 24 | 206 | 24 | 10 |
| F | 24 | 0 | 24 | 206 | 24 | 0 |

The last two columns count graph results that match the key and how many of those the final answer lost. C also had one malformed route and one explicit no-tool selection on an in-scope question. No arm correctly selected no-tool on any of the 23 out-of-scope questions. In F just three procedures accounted for 160 selections, despite ten questions per skill.

E revised 223 drafts, fixing 16 answers and breaking one. Seven fixes followed a successful graph and nine followed an input rejection. Feedback did not change the route. These counts compare E with its own first draft. D was generated separately.

### What happens if the host chooses a graph?

Two **post-run diagnostics** used no model calls. Neither supplies predictions to the comparison.

* All 230 records uniquely identified a schema by their top-level field names. Invoking that graph alone gave **206/230** (89.57%). This shortcut ignored the question and missed **all 23** out-of-scope requests. Schema uniqueness makes the result specific to this dataset.
* Given the reference skill on the 207 supported items, local graph decisions agreed with the authors on **206/207**. On T195 the author treated `slots: 1` as one free slot with two tests running. The [procedure](../../skillgraph/core_skills/coordinate-agent-tests/SKILL.md) describes shared capacity. The [implementation](../../skillgraph/engineering.py#L107-L113) treats it as total capacity, returning `wait` where the author expected `request_slot`. We retained the original key, input and scores.

For a new trial, test schema-compatible candidate filtering followed by a separate check that the question is answerable. Include procedures with overlapping schemas and missing fields. A successful execution alone does not establish relevance.

## Correct answers out of ten per procedure

| Public procedure | A · Alone | B · Text | C · Graph | D · Guide | E · Feedback | F · Direct | S · 7B |
|---|---:|---:|---:|---:|---:|---:|---:|
| [agent-session-audit](../../skillgraph/core_skills/agent-session-audit/SKILL.md) | 1 | 4 | 3 | 1 | 4 | 0 | 1 |
| [audit-architecture-conformance](../../skillgraph/core_skills/audit-architecture-conformance/SKILL.md) | 2 | 3 | 2 | 2 | 6 | 6 | 3 |
| [causal-chain-test-audit](../../skillgraph/core_skills/causal-chain-test-audit/SKILL.md) | 1 | 1 | 1 | 3 | 5 | 6 | 1 |
| [circuit-breaker](../../skillgraph/core_skills/circuit-breaker/SKILL.md) | 1 | 3 | 2 | 1 | 2 | 0 | 5 |
| [closed-loop-verifier](../../skillgraph/core_skills/closed-loop-verifier/SKILL.md) | 2 | 1 | 2 | 1 | 2 | 0 | 1 |
| [coordinate-agent-tests](../../skillgraph/core_skills/coordinate-agent-tests/SKILL.md) | 1 | 2 | 1 | 1 | 1 | 0 | 3 |
| [fable-review](../../skillgraph/core_skills/fable-review/SKILL.md) | 1 | 0 | 2 | 1 | 2 | 0 | 4 |
| [first-causal-break-hunter](../../skillgraph/core_skills/first-causal-break-hunter/SKILL.md) | 1 | 3 | 1 | 1 | 1 | 0 | 1 |
| [git-pr-velocity](../../skillgraph/core_skills/git-pr-velocity/SKILL.md) | 1 | 1 | 1 | 1 | 1 | 0 | 2 |
| [graph-risk-repair](../../skillgraph/core_skills/graph-risk-repair/SKILL.md) | 2 | 1 | 1 | 1 | 1 | 0 | 1 |
| [human-readable](../../skillgraph/core_skills/human-readable/SKILL.md) | 1 | 1 | 1 | 1 | 1 | 0 | 2 |
| [hypothesis-driven-closed-loop](../../skillgraph/core_skills/hypothesis-driven-closed-loop/SKILL.md) | 1 | 2 | 1 | 1 | 1 | 0 | 2 |
| [llm-cost-tracker](../../skillgraph/core_skills/llm-cost-tracker/SKILL.md) | 1 | 1 | 1 | 1 | 1 | 0 | 1 |
| [nla-operator-critic](../../skillgraph/core_skills/nla-operator-critic/SKILL.md) | 1 | 1 | 1 | 2 | 2 | 5 | 6 |
| [nobody-asked](../../skillgraph/core_skills/nobody-asked/SKILL.md) | 1 | 2 | 1 | 1 | 1 | 0 | 4 |
| [playwright](../../skillgraph/core_skills/playwright/SKILL.md) | 1 | 1 | 2 | 2 | 3 | 1 | 2 |
| [schema-contract-audit](../../skillgraph/core_skills/schema-contract-audit/SKILL.md) | 2 | 1 | 5 | 1 | 1 | 1 | 2 |
| [silent-unwired](../../skillgraph/core_skills/silent-unwired/SKILL.md) | 2 | 1 | 1 | 2 | 2 | 1 | 4 |
| [skill-router](../../skillgraph/core_skills/skill-router/SKILL.md) | 1 | 1 | 1 | 1 | 1 | 0 | 4 |
| [swe-repair-cycle](../../skillgraph/core_skills/swe-repair-cycle/SKILL.md) | 1 | 1 | 2 | 0 | 1 | 0 | 2 |
| [unnecessary-gate-audit](../../skillgraph/core_skills/unnecessary-gate-audit/SKILL.md) | 1 | 1 | 0 | 2 | 4 | 4 | 2 |
| [wasted-time](../../skillgraph/core_skills/wasted-time/SKILL.md) | 2 | 1 | 1 | 2 | 2 | 0 | 3 |
| [why-is-that](../../skillgraph/core_skills/why-is-that/SKILL.md) | 1 | 4 | 3 | 3 | 2 | 0 | 4 |
| **Total** | 29 | 37 | 36 | 32 | 47 | 24 | 60 |

These small groups describe this set of questions. Do not rank the procedures by their scores. A low total can reflect a procedure the model never selected.

## Observed usage

| Pipeline | Model calls | Input tokens | Output tokens | Mean seconds per item |
|---|---:|---:|---:|---:|
| A | 230 | 30,368 | 460 | 0.40 |
| B | 460 | 212,782 | 920 | 1.77 |
| C | 460 | 138,531 | 920 | 1.32 |
| D | 460 | 166,666 | 920 | 1.50 |
| E | 683 | 221,944 | 1,366 | 2.07 |
| F | 230 | 117,598 | 460 | 0.97 |
| S | 230 | 30,368 | 230 | 1.88 |

Elapsed time includes tool work within each decision. The models ran concurrently for part of the trial and used different serving paths. Token counts are usage measurements. The study does not estimate a price.

## Inspect an individual decision

From the repository root, generate a standalone Russian-language reader. It includes a comparison matrix, pair filters, original questions, graph outcomes, raw choices and author rationales.

```sh
python -m benchmarks.core230.report > core230.html
```

The [offline audit](audit.py) checks 86 locked files, all decisions and prompt hashes and the [230 separate 7B usage events](gateway.jsonl). See the [method](METHOD.md) for running fresh inference. This benchmark measures decisions on structured records. It does not evaluate collecting evidence, open-ended software tasks or deployment readiness. The [earlier four-graph trial](../agents/README.md) used different prompts and tasks, so a change in scores across those studies cannot be attributed to the catalog.
