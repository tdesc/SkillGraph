# SkillBench on two external SkillsBench tasks

This adapter runs two reviewed Python tasks from [SkillsBench](https://github.com/benchflow-ai/skillsbench/tree/c4fd665ad7221c9071263668fd77adf6ad3703d7/tasks). It uses the original tasks, Dockerfiles, input files and verification scripts. It implements a single-generation Python agent. Treat these numbers as a small independent check of file-level correctness. They are outside the official leaderboard.

## Paired results

All eight submissions earned zero upstream reward. The reference earned 1 on each task and the empty control earned 0 on each. This run cannot rank the four arms.

| Outcome | No skill | Text | v2 | v3 auto |
|---|---:|---:|---:|---:|
| Dialogue parser, passing checks | 0/6 | 0/6 | 0/6 | 0/6 |
| Prefix cache, passing checks | 0/6 | 0/6 | 1/6 | 0/6 |
| Mean upstream reward | 0 | 0 | 0 | 0 |
| Programs exiting successfully | 1/2 | 0/2 | 1/2 | 0/2 |
| Input tokens | 783 | 5,021 | 2,175 | 2,765 |

On dialogue parsing, the baseline and both graphs imported unavailable networkx despite the standard-library instruction. Text used a local variable before assignment. Both graphs sent identical prompts and returned identical code in separate requests. On cache replay, the baseline and v2 wrote reports that failed verification. Text looked up a nested config key at the top level and v3 tried to remove a missing item from a list. Failure causes were inspected in isolated follow-up executions with no changes to the submissions.

The v3 selector fell back to the model on both tasks. No typed local operation solved these requests. A future test should measure a separate agent that can inspect inputs and run its own code before submission. Keep the upstream verifier hidden until the submission is frozen.

The [pre-run hashes](pre-run.sha256) cover the arm order and generation module. Verify them from the repository root with `shasum -a 256 -c benchmarks/external/pre-run.sha256`.

## Run locally

From a SkillGraph checkout with Python 3.11 or later, install the package in a virtual environment. The first three commands after installation work offline.

```sh
python -m pip install .
skillbench demo
skillbench check ./skillgraph/skills/operator-critic
python benchmarks/external/score.py
```

For a new experiment use a clean checkout of the upstream tasks. A normal Git checkout is sufficient for these two profiles. Extra files under their environment, oracle or verifier directories invalidate the pins.

```sh
git clone --filter=blob:none --no-checkout https://github.com/benchflow-ai/skillsbench.git ../skillsbench-input
git -C ../skillsbench-input sparse-checkout set tasks/dialogue-parser tasks/llm-prefix-cache-replay
git -C ../skillsbench-input checkout --detach c4fd665ad7221c9071263668fd77adf6ad3703d7
skillbench skillsbench ../skillsbench-input
skillbench run ../skillsbench-input/tasks/dialogue-parser ../dialogue-run --order none v3 text v2
skillbench run ../skillsbench-input/tasks/llm-prefix-cache-replay ../cache-run --order v2 text v3 none
```

The scan compiles Markdown only. The two runs require Docker and an OpenAI-compatible chat-completions server. The default is Qwen2.5-7B-Instruct-4bit at http://127.0.0.1:7339/v1/chat/completions. Override with `--endpoint` and `--model` to use another trusted inference server. Task text and references go to that server. Use fresh output directories outside the upstream checkout. Each run stores raw completions and untrusted code locally, then writes report.json. Never run generated code directly on the host.

To compare a private skill without Docker, pass a Markdown path and a JSON file with a task string, batch of records and optional choices to `skillbench compare SKILL.md input.json`. Add `--mlx` only if you intend to send the inputs and skill to local inference. Without that option the two direct arms are marked model_required.

## Method and evidence

[Plan](plan.json) · [Results](results.json) · [Recompute](score.py)

* Tasks were chosen for Python inputs, inspectable file outputs and independently authored tests. The experimenter chose the slice and wrote the adapter. No separate research group replicated the experiment.
* Each arm receives the same public task body. The control has no reference. Text receives every SKILL.md in path order, including distractors. v2 and auto v3 compile that same combined source into a temporary graph. At the model boundary the adapter keeps the ranked clauses, replaces the classification wrapper with the shared code-generation instructions, and wraps the completion as a one-item response. This tests reference selection for code generation. No arm gets helper modules, a shell, test feedback, or a repair attempt.
* Each request uses a fresh one-message context, temperature 0.1 and a 1,600-token output cap. The first Python fence or entire raw answer becomes solution.py. The Docker image adds the exact pytest packages requested by each verifier at build time. Candidate execution has no network or host mounts and a 60-second program timeout. Only fixed output files up to 4 MB each cross into a clean verifier container. The verifier uses the original inputs and read-only tests. The reference control alone receives the upstream oracle and helper scripts.
* The runner rejects task drift before building, checks both a successful reference and an empty submission, and requires one result per arm. The upstream reward file determines credit. The dialogue task gives fractional credit. The cache task requires a full pass. The test counts below are the counters used by the upstream CTRF reporter, which can group parametrized tests.
* The first experiment ran generation and verification separately while the CLI was being assembled. The plan and generation source were hashed before inference. Some early scores were visible during collection. No prompt, decision rule or submitted code was tuned in response. An application update interrupted the cache text client. Its uncollected completion is excluded. The replacement request waited behind it, so latency is unsuitable for ranking. Gateway events were matched by model, token counts, time and latency. This matching is specific to the study. A fresh CLI run uses its own HTTP receipts.
* The published data omit raw model output. The scorer checks arithmetic, arm order, controls and comparable conditions. Fresh replication requires the external files and fresh inference. No immutable weight revision or fixed sampling seed was available. Two tasks and one measured submission per arm cannot establish general superiority.
