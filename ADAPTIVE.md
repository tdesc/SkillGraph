# Adaptive delivery

Use `skillgraph adaptive` when the same agent handles how-to questions, decisions on observations and explanations. The host chooses how to answer after a reviewer or a model identifies the work. [Ordinary v4 routing](V4.md) remains available for graph-only workflows.

## Try it locally

From a checkout installed with `python -m pip install .`, run the following.

```sh
skillgraph adaptive examples/adaptive/request.yaml
skillgraph adaptive examples/adaptive/request.yaml --plan examples/adaptive/selection.yaml
skillgraph adaptive examples/adaptive/request.yaml --plan examples/adaptive/selection.yaml --execute
```

The first command lists all procedure descriptions and the eligible checks per record. The second previews the decision. The third runs `why-is-that` and returns its `gap` label, `persisted` as the missing link and the Markdown guide for interpreting that evidence. No model is needed for these commands. A missing witness leaves the actual fate of the invoice unknown.

### What changes the mode?

| Situation | Delivery |
|---|---|
| Only a procedure is requested | `text` gives the selected Markdown or a model answer based on it. No graph runs. |
| A decision follows from supplied observations | `graph` preserves the direct labels and evidence. |
| The question asks for an explanation or also asks for guidance | `hybrid` executes the checks, then supplies their evidence and instructions together. |
| A graph reports conflicting claims or an [ambiguous outcome](skillgraph/adaptive.py) such as `inconclusive` | An initially direct answer becomes `hybrid` after execution. |
| Nothing can be established | `abstain` returns `unsupported`. A partial selection keeps its supported parts. |

A selection extends a v4 plan with optional `guides` and `explain` fields. Each guide must be a bundled Core name without the `core/` prefix. A guide can explain a procedure without any recorded observation. A step must match the record's full input schema. Use the same `after`, `when` and `claim` rules as in v4. For a procedure alone the following selection is sufficient.

```yaml
version: 4
steps: []
guides: [coordinate-agent-tests]
unanswered: false
```

## Evidence limits

A valid record can still lack the evidence needed for a conclusion. To see the difference, run this example locally. The command returns JSON and exits with code 1.

```sh
skillgraph adaptive examples/adaptive/evidence.yaml --plan examples/adaptive/evidence-plan.yaml --execute
```

The printer ran at different speeds, but neither driver argument was captured. The wiring result is `inconclusive` with `reason: unobserved_argument`. The second record has no predictions to test. Its result is `unsupported` with `reason: no_predictions`. The overall status is `partial` and `unanswered` becomes true.

| Observation | How to encode it | Result for a controlled pair |
|---|---|---|
| The effective arguments must differ | `expected_change: true` or omit it for legacy inputs | Equal observed arguments yield `unwired` |
| Intentional normalization | `expected_change: false` | `unsupported` |
| The required contrast is unknown | `expected_change: null` | `inconclusive` |
| An argument was never observed | `argument: null` in that run | `inconclusive` under a required contrast |
| Distinct arguments, unknown effect | `effect: null` in that run | `inconclusive` |

Migrate string placeholders at the point that captures the observations. A string such as `"unavailable"` may be a real provider value. The runtime treats strings literally and never extracts contract flags from free text. For an empty `predictions` map, supply at least one candidate with a falsifiable prediction. A pending observation with actual predictions still returns `probe`.

Explicit evidence gaps take precedence over a text preference from model history. On execution, an unsupported check cannot satisfy dependencies or contribute a claim. A standalone unsupported decision abstains. An explicit explanation may use the procedure and the recorded reason to explain the gap. It cannot change the status or authorize a dependent step. A standalone Core run reports the label in `facts.result`. Compose and adaptive delivery also reflect it in the step status.

## Model access

With an explicitly configured chat-completions endpoint the CLI can select a plan and write the response. Only use a trusted destination. Without a local plan, preview sends the question, all records and the catalog for selection. With `--plan`, the selector never contacts the endpoint. Execution can make one further generation for text or hybrid delivery. The text stage receives the question, selected instructions and relevant observations or graph results. The provider may receive sensitive data. No automatic remote retry or model substitution takes place.

```sh
skillgraph adaptive examples/adaptive/request.yaml --endpoint "$CHAT_URL" --model "$MODEL" --execute
```

Check `mode`, `reason`, `plan` and `status`. The graph's `results` and `conflicts` are authoritative for executed checks. Model prose appears only in `model_text` and may be incorrect. It never feeds guards or replaces evidence. If generation fails, hybrid delivery retains the graph and reports the error. A failed model-only factual answer falls back to local checks. A failed how-to answer retains the original instructions. Unsupported or incomplete execution returns exit code 1. Invalid input returns 2.

## Optional model history

An agent can opt in to a heuristic based on [SkillBench v4](benchmarks/v4/README.md). To preview the history for a simple decision without sending anything, run the following.

```sh
skillgraph adaptive examples/adaptive/decision.yaml --plan examples/adaptive/check.yaml \
  --calibration benchmarks/v4/results.json --model gpt-6.3-astra
```

Try `gpt-6-luna` on the same input. The first profile favors text, the second favors the graph. The returned `prior` identifies the exact profile, population and counts used. The policy compares aggregate T and V accuracy for one-record Core or three-record composition. Equal scores favor fewer total tokens when both counts are available, otherwise the graph. No question IDs, answers or stored completions enter selection. An unmatched model or another record count defaults to the graph.

This preference applies only to independent factual checks. A dependency, shared claim, repeated record or declared gap keeps the graph. An explanation or additional procedure keeps both sources. These historical scores cover closed-choice tasks, whereas the new text stage returns prose. The [paired study](benchmarks/applicability/README.md) compares both policies on a small targeted sample. Recheck the preference for your own workload. Use `skillgraph route` for mandatory machine-readable verdicts. If a historical preference requires a text answer without an available model, execution returns `model_required` with instructions.

## Python API

```python
from pathlib import Path
from skillgraph.adaptive import adaptive
from skillgraph.compiler import load_yaml

request = load_yaml(Path("examples/adaptive/request.yaml").read_text())
selection = load_yaml(Path("examples/adaptive/selection.yaml").read_text())
out = adaptive(request, lambda packet: selection, execute=True)
assert out["mode"] == "hybrid"
assert out["results"]["check"]["result"] == "gap"
```

For generation, pass `generate=your_callable`, a function taking a prompt string and returning text. `model_selector(your_callable)` builds a selection callback. A selector alone does not grant permission to generate a second answer.

## Live smoke check

[Five fresh questions and outcomes](benchmarks/adaptive/smoke.json) · [Eight call receipts](benchmarks/adaptive/calls.jsonl)

The pilot used the Inference Lab bridge with requested profile `gpt-6.3-astra` at low effort. The bridge wrapped each response in a JSON string and reported no served model ID. No prior was supplied. Each question started a fresh selection. Three questions also needed a text response. No prior answers were reused to make predictions.

| Question | Observed delivery | Check |
|---|---|---|
| Avoid a duplicate test run | Text | Shared scheduling procedure |
| Did the tracking ID survive? | Graph | `dropped` |
| Explain the missing photo-import witness | Hybrid | `gap` at `resize` |
| Who signed an export approval? | Abstain | No signer in the evidence |
| Is the print target unique? | Hybrid after execution | `ambiguous` with two matches |

All five expected modes occurred. This checks execution on five authored examples. It does not measure comparative accuracy or validate the historical preference. Recount usage with `skillbench tokens benchmarks/adaptive/calls.jsonl`. The observed total was 137,576 tokens, including 137,038 input (13,952 cached) and 538 output.
