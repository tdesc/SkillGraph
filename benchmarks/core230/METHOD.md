# Core 230 protocol

[Results](README.md) · [Frozen plan](plan.json) · [Tasks](tasks.json) · [Answer key](key.json) · [Predictions](predictions.jsonl)

## What is being measured?

Given an English question and a JSON record, can a model select the relevant procedure and give the right decision? Each public skill supplies one local check of recorded observations. This measures a constrained decision pipeline. It gives no evidence that the agent can gather those observations, discover or install a skill, operate a browser, deliver a patch or obtain permission to act.

All 23 procedures are the public adaptations at [81138a6](https://github.com/tdesc/SkillGraph/tree/81138a6d13d0302ba6471e0bc7ae5b0112eb9c0a/skillgraph/core_skills). Earlier experiments used private documents or four hand-built graphs. Neither those predictions nor their scores enter this experiment.

### Separation of duties

Three agents in fresh contexts independently wrote 80, 80 and 70 items. Each author had the relevant public instruction text before the command example, an input schema and possible decision labels. They did not receive check implementations, bundled cases, model predictions or the other authors’ assignments. Each author supplied their own answers and short rationales. Each skill was assigned to one author. The authors were separate contexts in one project environment. This was not an external replication, a multi-rater labeling exercise or a test of training-set contamination.

For each skill, nine questions ask for the relevant decision. One asks about an unobserved fact while supplying schema-valid data. All 230 questions and all 230 records are distinct within this study. Eleven event lists or Boolean records match earlier examples by JSON value. These remain in the primary set. A prespecified sensitivity check drops [these records](overlap.json) and reports the other 219. The text condition includes the published example when its procedure is selected.

[The first commit](https://github.com/tdesc/SkillGraph/commit/5efc27a6da37e129514890c3352ce0206dad9988) bound the item order, instructions, checks, definitions, generator and the hash of the withheld key before measured inference. The preparation step used the assigned skill to look up all its labels, including unsupported. It randomized task order and option order with a fixed seed, replaced author IDs, and wrote the key outside the checkout. The runner reads questions, data and options. The prompts omit task IDs, author IDs, reference skill, answers and rationales. The options can reveal the domain. They appear in answer prompts, never in the route prompt. The route menu shows all 23 names and required top-level fields in fixed order plus no-tool. This is assisted selection. Input shape alone can be highly predictive.

### Six pipelines and one reference

| ID | Qwen2.5 Instruct | First request | Following requests |
|---|---|---|---|
| A | 1.5B | Answer the question | None |
| B | 1.5B | Select one procedure | Answer with its complete Markdown if selected |
| C | 1.5B | Select one check | Answer with the actual graph status, result and operation names |
| D | 1.5B | Select with Core guidance | Report with the same guidance and graph observation |
| E | 1.5B | Select with Core guidance | Report as in D, then revise once if flagged |
| F | 1.5B | Select with Core guidance | No further generation. The host delivers the successful result unchanged |
| S | 7B | Same question and options as A | Separate model-size reference |

B includes retrieval error. It does not get the right skill for free. B and C have identical first prompts. D, E and F have identical first prompts with the short [Core guide](run.py), adapted for 23 checks. The earlier use-skillgraph procedure only covers four demos. Each arm issues a new request even for identical prompts. Outputs are never shared across arms. Each model sees one user message per call. The calls within an arm can use only its own intermediate observations and draft. No recorded generation served as a model response.

B through E may answer even after a selection error. E uses [SkillBench feedback](../../skillgraph/feedback.py) based solely on a malformed answer, unavailable result or disagreement with the current graph. The revision is final even if it is worse. F records an explicit no-tool choice as unsupported. An invalid selection or failed graph produces a missing answer, scored as a miss. F measures an end-to-end delivery policy with no recovery. Its contrast with D includes this change in fallback behavior. Look at pairs selecting the same successful graph to isolate reporting descriptively. That subset is selected by model behavior.

The command line invokes 4-bit MLX models, using [pinned weak weights](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/8b403126fc14f14cfc99bb4cfa72ecbc129ea677) directly and a local chat-completions server for S. The gateway reports the model ID but does not supply an immutable weight revision or fixed seed. Both use a requested temperature of 0.01, top-p 0.95 and a cap of four output tokens. Python 3.12, MLX 0.31.2 and MLX-LM 0.31.3 were used for the weak model. Each weak call gets a distinct deterministic seed from its item, arm and stage. The first weak arm rotates by task. The two processes overlap on one machine. Elapsed time is descriptive and includes tool overhead within a decision. Prompt tokens are usage, not monetary cost.

### Scoring

The parser accepts a single uppercase option letter at the start after whitespace, followed by a non-word character or the end of the reply. Trailing punctuation or prose can remain. Invalid letters count as missing. Final labels must match the authors’ key exactly. An accepted wrong-domain answer still counts according to its label. Exact route is tracked independently, including no-tool for unsupported items. Distinguish correctly answering unsupported from explicitly declining a tool.

The planned contrast is F minus D, absolute accuracy in percentage points on all 230 items. An exact two-sided sign test compares the 23 skill totals after excluding tied totals. A 95% percentile interval resamples 23 complete skills with replacement 20,000 times using seed 482731. Task rows inside a skill remain together. This does not account for author clustering. All other comparisons and individual-skill scores are descriptive. No one item or group is dropped for being difficult. The label distribution and number of possible answers vary. The uniform reference is the sum of reciprocal option counts, without a model call.

After inference two local checks help interpret routing errors. One chooses a graph solely by an exact match of input field names when unique. It ignores the question. Another supplies the reference procedure on the 207 supported items and compares its decision with the sealed key. These checks are diagnostics. They do not contribute any answers to A through F or S. Any disagreements are reported without changing the reference labels.

## Reproduce from the repository root

Use Python 3.11 or newer. Scoring the published records only needs the standard library. The other steps require the installed checkout.

```sh
python -m benchmarks.core230.score
python -m pip install '.[test]'
shasum -a 256 -c benchmarks/core230/lock.sha256
python -m benchmarks.core230.audit
python -m benchmarks.core230.diagnostic
python -m benchmarks.core230.report > core230.html
python -m pytest -q tests/test_core230.py
```

Run the full audit on the study revision. It checks hashes of the original engine, CLI and catalog, so later code changes will intentionally fail that check. The standard test suite checks the archived data separately.

The offline audit reconstructs the original six author files and their hashes, randomization, schemas, input overlap and the full decision grid. It reparses raw short completions, rebuilds every prompt hash, re-executes selected local tools, verifies call order and matches S against 230 redacted gateway usage events. No inference takes place in this audit. The timestamps, hashes and usage records support inspection. They are not independent attestation of model execution.

To run fresh inference on Apple silicon, install MLX-LM, point WEIGHTS to a local 1.5B snapshot and ENDPOINT to a trusted server serving the named 7B model. Use a new output root. The following commands do not read published predictions. The runner refuses an existing output directory unless explicitly resuming the same interrupted frozen experiment. Keep the scorer separate until inference finishes.

```sh
python -m benchmarks.core230.run --weak "$WEIGHTS" --out ../new-run/weak
python -m benchmarks.core230.run --strong-endpoint "$ENDPOINT" --out ../new-run/strong
python -m benchmarks.core230.score --path ../new-run
```

Optional packaging with `python -m benchmarks.core230.collect ../new-run ../packed --usage "$USAGE"` expects a gateway JSONL usage ledger with the fields in [gateway.jsonl](gateway.jsonl). Each call is matched to one distinct compatible event using UTC time, prompt and completion counts, model and nearest latency. The collected evidence excludes host paths and unrelated events.
