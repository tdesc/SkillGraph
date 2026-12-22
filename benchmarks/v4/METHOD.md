# SkillBench v4 protocol

[Report](README.md) · [Plan](plan.json) · [Questions](composition.json) · [All measured calls](calls.jsonl) · [Author requests and responses](authoring.json)

## Scope and separation

The [freeze commit](https://github.com/tdesc/SkillGraph/commit/95f52493dd8c81a5783b7a95aa787e4bbdd91d98) predates the 220 measured requests. It includes the router, graph executor, trial runner, arm definitions, prompts, parser, token rules, batch sizes, questions and the [hashes](lock.json) of both keys. The new key stayed outside the checkout until the call ledger was packed. The [230 original questions](../core230/tasks.json) and their published key already existed. Their public availability precludes claims about unseen training data.

Three isolated author requests made through Inference Lab each produced ten new questions with three input records, expected routes from a prescribed assignment, label judgments and short reasons. Each author saw a fixed scenario, a record layout, four public skill descriptions and steps, input schemas and possible labels. The author was given no implementation, bundled fixture or study predictions. The new domains were rail ticketing, warehouse operations and observatory telemetry. An author worked on only one domain. Each batch used the same ten layout patterns, so the 30 questions are not 30 independent templates. The [author ledger](authors.json) separates creation cost from evaluation.

The author model families overlap with the evaluated families. None of the evaluation requests includes an author rationale, reference route, answer key or prior generation. The evaluating client ran in a new temporary directory for each call. There was no reuse of prior model answers. This is independence of contexts and a deterministic scorer inside one project. It is not external replication, human adjudication or independent certification of which weights ran.

## Inputs and comparison

All conditions use English closed-choice decisions on supplied observations. Each Core question has one input. We keep its original option order, replacing `unsupported` with the sentinel `-`. A composition question has records `a`, `b` and `c`. It requires a positional answer for every record, with `-` for unused records, plus a yes/no flag for **any requested fact** that is not available. The flag is separate from skipping an unused input. There are 21 questions with all facts available, six with a partially answerable request, and three with no supported part. Some questions require the same check twice. Many explicitly name the relevant record letters.

| Arm | What the model sees | What determines the final decision |
|---|---|---|
| A | Questions, inputs and label options | Model labels |
| T | A plus eligible names and their full published instructions, including command examples | Model labels |
| F | Questions, inputs and all 23 descriptions with field names | At most one model-selected graph across the question, direct label |
| M | The same flat menu, on composition only | One selection per relevant record, direct labels |
| V | Eligible names per record and a menu restricted to candidates in the batch | Validated v4 plan, direct labels |

F tests a single-selection policy with the same leaf checks. The new runner uses the same executor for F, M and V. F does not invoke the old v3 automatic selector. M is the fairer control for the schema filter on composition. F cannot answer every part of a multi-record question. T already benefits from schema filtering. Neither the old 1.5B/7B study nor historical responses supply a baseline here.

Every one of the 320 records matches one complete, strictly typed schema. That simplifies selection. V still needs the model to judge whether each observation addresses the requested fact. There is one selection opportunity per record. These trials test parallel composition, repeated checks, decoys and partial answers. They do not measure free-form plan writing, conditional execution, arbitrary evidence gathering, overlapping compatible schemas or real repository repair. Dependency, conflict and failure behavior have separate [runtime tests](../../tests/test_v4.py).

## Calls, metrics and accounting

The [runner](trial.py) uses a host Inference Lab CommandProvider and a schema-constrained Codex CLI bridge, with requested reasoning effort `low`, fresh ephemeral sessions and at most two concurrent requests. The host auditor rejects tool items. The four exact requested IDs appear in [plan.json](plan.json). The backend supplied no served-model IDs. All comparisons are grouped by requested profile. The public packet and submitted prompt hashes match within each arm and batch. Client system context, caching and decoding can differ. The CLI did not guarantee a common seed or temperature.

Each profile gets 10 Core batches of 23 questions in each of four arms and three composition batches of 10 questions in each of five arms. Each batch uses new generation. Arm and profile order rotate. The same questions travel together across conditions. This gives 55 requests per profile and 4,280 decisions on 260 tasks overall. Outcomes inside one request may be correlated.

Exact decision accuracy requires every slot and the missing-fact flag to agree with the author. Route accuracy separately compares the selected skill for every record, including unused positions. Invalid envelopes, choices, excess selections and rejected graph inputs remain misses. Correctly choosing a check can still yield a disputed label. [Post-run diagnostics](audit.json) compare the frozen keys with execution of the intended checks. Nothing is relabeled.

The main paired contrast is V minus M on the 30 composite questions per requested model. On Core we compare V with F. Wins and losses count tasks on which only one side is correct. Ties include shared errors. We report descriptive effects since only three composite batches, three authors and one run per cell were observed. Pooling profiles as extra independent tasks would understate uncertainty.

Usage is the observed token count for each entire request, including the client context. Total equals input plus output. Cached input is a subset of input. We never add cached input twice or infer missing usage as zero. Tokens per correct decision divide the arm's entire usage by its correct decisions. Time measures the outer provider calls, excluding the offline execution of selected graphs. The sum of elapsed times can exceed wall time. There is no monetary price estimate.

## Reproduce

From the repository root with Python 3.11+ run the following. All commands below work offline after installation.

```sh
python -m pip install '.[test]'
skillbench tokens benchmarks/v4/calls.jsonl
skillbench v4 benchmarks/v4 --details decisions.jsonl
python -m benchmarks.v4.audit
python -m benchmarks.v4.report > skillbench-v4.html
python -m pytest -q
```

The CLI reads the study directory as data. Use a new path for `--details`. The audit additionally checks the full source manifest on the study revision, regenerates the author shuffle, checks both prompt digests for every call and recomputes labels from graph executions. The interactive reader is self-contained and in Russian. Detailed questions and labels retain their original wording.

### Fresh inference on a configured host

Only the live path requires the separately provisioned Inference Lab host. The host must provide `experiments.uc_inference_lab.uc_lab.providers.CommandProvider` and the trusted `scripts/glass_mind/storm_dev_stdio.py` adapter with Codex CLI access to all four profiles. The host and Python launcher paths below are explicit and trusted. This performs external model calls and consumes usage. The public package itself needs neither a model nor this host to run local checks, score or inspect the evidence.

```sh
python -m benchmarks.v4.trial --lab "$LAB_ROOT" --python "$LAB_PYTHON" --out ../fresh-v4
python -m benchmarks.v4.collect ../fresh-v4 ../fresh-calls.jsonl
skillbench v4 benchmarks/v4 --calls ../fresh-calls.jsonl
```

Use a new output directory. The trial refuses an existing directory unless explicitly resuming. Resume skips completed job files without injecting their contents. An attempt directory with no completed decision halts recovery for reconciliation. The collector requires all job IDs and matching requests. The scorer reconstructs prompts from public inputs and never requests model completions. Reported hashes and times support inspection, not proof independent of the client.
