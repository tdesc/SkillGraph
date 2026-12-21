# Can an agent use the right graph and report its decision?

[Install the guide](../../skills/README.md) · [Frozen plan](plan.json) · [Questions](tasks.json) · [Separate answer key](key.json) · [Primary records](primary.jsonl) · [Single-item records](single.jsonl)

## Primary comparison

The smaller model with graphs, guidance and feedback answered 2 of 30 correctly. The larger model without skills answered 10. Neither result supports relying on free-form model reporting for these decisions.

| Arm | Model and context | Correct | Missing or invalid | Route correct | Model calls | Input tokens | Output tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| A | 1.5B alone | 0 | 21 | — | 6 | 2,569 | 98 |
| B | 1.5B with four text procedures | 1 | 15 | — | 6 | 5,407 | 159 |
| C | 1.5B with a graph menu | 2 | 19 | 10 | 12 | 6,979 | 198 |
| D | C with use-skillgraph | 1 | 25 | 9 | 12 | 10,857 | 186 |
| E | D with one feedback pass | 2 | 24 | 9 | 18 | 17,401 | 390 |
| S | 7B alone | 10 | 2 | — | 6 | 2,569 | 104 |

The primary contrast E minus S is −26.7 percentage points. E won two items, tied 18 and lost ten. A batch contains five questions sharing a model request. The paired batch totals favored E once and S five times. The exact two-sided sign test gives p = 0.21875 with six batches. The sample is too small to infer a reliable population effect. The observed lead of 7B over 1.5B without skills was ten answers.

### Where answers were lost

With the reference route supplied **after** inference, the four local graphs agreed with all 24 supported labels. This sanity check uses the answer key and is excluded from agent scores. In D the model chose the correct graph seven times and correctly abstained twice. Six of those seven correct graph decisions were lost in the model's final answer. In E, 27 answers triggered feedback. One error was fixed and no correct answer was lost. Feedback never changed the chosen route.

A separate diagnostic takes the existing graph decision whenever the selected graph completed, otherwise keeping the model answer. It scores 9/30 for C and 7/30 for both D and E. This post-hoc calculation reuses the same trials. It can still give a wrong answer when the selected tool does not address the question.

## Single-item diagnostic

The primary run lost many answers to validation. A second run sent one case per request, including for the larger model. It used the same 30 items with fresh completions. It is exploratory and shares the original test set. Batch composition, context length, feedback exposure and sampling streams change with the request size.

| Arm | Model and context | Correct | Missing or invalid | Route correct | Model calls | Input tokens | Output tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| A | 1.5B alone | 0 | 22 | — | 30 | 4,785 | 163 |
| B | 1.5B with four text procedures | 2 | 23 | — | 30 | 18,975 | 197 |
| C | 1.5B with a graph menu | 1 | 23 | 5 | 60 | 14,411 | 341 |
| D | C with use-skillgraph | 6 | 19 | 13 | 60 | 34,310 | 264 |
| E | D with one feedback pass | 7 | 13 | 13 | 85 | 50,192 | 391 |
| S | 7B alone | 11 | 2 | — | 30 | 4,785 | 94 |

E won six items, tied 14 and lost ten against S. On the 24 supported questions E scored 6 and S scored 5. On the six unsupported questions E scored 1 and S scored 6. Neither D nor E chose to abstain on any unsupported question. The one correct unsupported answer in E came despite a wrong route.

With the guide, correct routing rose from 5 to 13 out of 30 in this run. E still failed to report seven of its 13 correct graph decisions. Of 25 feedback requests, one corrected a wrong answer and none turned a correct answer into an error. E consumed over ten times the input tokens of S.

Reusing completed graph results directly would give D and E 14/30 each in the single-item records. This is a post-hoc calculation on existing traces. It scored only 7/30 in the primary run. A future study should test automatic result delivery together with an explicit check for unsupported questions on fresh cases.

## How the evidence was collected

- An isolated evaluation agent wrote the new cases and labels from the four public contracts without access to the implementation, predictions or prior fixtures. The 30 tasks cover six examples per graph and six unsupported questions with similar input fields. Task design and labels are independent of the tested models. The same project team built the harness and analyzed outcomes. This is a local study of structured decisions, separate from external SkillsBench.
- The [pre-run commit](https://github.com/tdesc/SkillGraph/commit/46dd220) contains the guide, generator, tasks, plan and hashes including the withheld key. The key was stored outside the checkout until all primary predictions were written. The follow-up ran with the key present on disk. Neither generator reads it. Inputs include only the question and data, plus the arm-specific context. The harness has no lookup from case IDs to routes during inference.
- A and S receive the same prompt and label vocabulary. B adds all four SKILL.md files. C, D and E choose an integer tool ID or zero. The harness runs only an allowlisted graph with the original input object. It returns the actual status, result and trace or an invalid-input error. D and E receive the full installed instruction body. The harness provides structured tools directly, so this study does not measure installation, implicit skill discovery, shell use or extraction of fields from free text.
- The graph arms generate a separate final answer. E alone may revise flagged answers once. [Feedback](../../skillgraph/feedback.py) is computed from the draft and the same agent's observation. It can identify a malformed label, failed check or conflict with facts.result. It has no reference labels. Correctness is evaluated separately with the frozen key.
- Each request starts with one user message. The same questions and order are used across arms. Weak-arm order rotates. A reply must be a JSON array with exactly one output per item, optionally fenced. Route IDs must be integers. Unknown labels become missing, as do all entries in a malformed array. Answer matching ignores case and surrounding whitespace. Missing predictions count as errors. No output was substituted from saved model responses.
- Both models are Qwen2.5 Instruct at 4 bits. The smaller model ran directly through MLX-LM with seed 69823 plus batch and stage offsets, using [pinned 1.5B weights](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/8b403126fc14f14cfc99bb4cfa72ecbc129ea677). The 7B model ran through a local chat-completions gateway. The [36 gateway events](gateway.jsonl) are matched by time, reported model, latency and both token counts. There was no fixed seed or immutable revision for 7B. Backend and sampling differences limit comparisons. Temperature was 0.1, top-p 0.95 and the output cap 112 tokens. Call budgets differ by design.
- JSONL files contain parsed answers, actual tool observations, per-call token counts, durations and prompt and response hashes. A null prediction can arise from more than one format error. The audit reconstructs model inputs and reruns the local tools. Raw generations were not retained, so their parsing cannot be rechecked from hashes alone.

## Reproduce

From the repository root, recompute scores with Python 3.11 or newer. The audit also needs the installed project.

```sh
shasum -a 256 -c benchmarks/agents/lock.sha256
shasum -a 256 -c benchmarks/agents/single.sha256
python -m benchmarks.agents.score
python -m benchmarks.agents.score --single
python -m benchmarks.agents.audit
python -m benchmarks.agents.report > comparison.html
```

Open comparison.html to filter the two runs by skill or by pairwise wins and inspect individual tool traces. The report is self-contained and uses no network resources.

For fresh inference on Apple silicon, install the checkout and MLX-LM in an isolated environment. The study used Python 3.12, MLX 0.31.2, MLX-LM 0.31.3 and LangGraph 1.0.1. Set WEIGHTS to a local copy of the pinned 1.5B snapshot. Use a trusted endpoint serving the 7B model. Supply empty output directories to avoid mixing runs.

```sh
python -m benchmarks.agents.run --weak "$WEIGHTS" --out ../fresh-primary
python -m benchmarks.agents.run --strong-endpoint "$ENDPOINT" --out ../fresh-primary
python -m benchmarks.agents.score --out ../fresh-primary
python -m benchmarks.agents.single --weak "$WEIGHTS" --out ../fresh-single
python -m benchmarks.agents.single --strong-endpoint "$ENDPOINT" --out ../fresh-single
python -m benchmarks.agents.score --single --out ../fresh-single
```

The scorer rejects missing and duplicate batches. If a run is interrupted, restart in a fresh directory. Published model completions are never inputs to the generators.
