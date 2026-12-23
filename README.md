# SkillGraph

[Codex Core hook and Acceptance](ACCEPTANCE.md) · [Four-mode study](benchmarks/acceptance/README.md)

[Русский README](README.ru.md) · [Engineering Core · 23 skills](skillgraph/core_skills/README.md) · [Инженерное ядро](skillgraph/core_skills/README.ru.md)

Compile a Markdown procedure into a bounded [LangGraph](https://github.com/langchain-ai/langgraph) decision workflow. The compiler extracts sections, candidate rules and limits, links supported operations and builds every transition locally. A model can handle unresolved decisions when explicitly connected.

**[Automatic plans](AUTO.md)** · **[v3 preview](V3.md)** · **[Hand-authored YAML](SPEC.md)** · **[Examples](skillgraph/skills)** · **[License](LICENSE)**

The [v3 automatic selector](V3.md#automatic-operation-selection) can choose a local computation from the task at runtime. Enable it with `--operation auto` on a version 3 plan.

## Batch routing · v11

[Price a batch before splitting it](V11.md) and learn when a second opinion fixes more decisions than it spoils. [Eight policies on 96 previously unused changes](benchmarks/v11/README.md).

`skillbench v11 benchmarks/v11 --replay`

## Adaptive Model Routing · v10

[Route bounded decisions](V10.md) across four profiles or two cascades, or learn from verified outcomes. [Compare seven modes on 96 real changes](benchmarks/v10/README.md).

`skillbench v10 benchmarks/v10 --replay`

## Token Governor · v9

[Run deterministic checks first](V9.md), forward only the unresolved questions to a bounded model batch and keep separate scopes apart. The first example runs offline. [Compare Medium and High on 48 new historical changes](benchmarks/v9/README.md).

```sh
skillgraph v9 examples/v9/local.yaml
skillbench v9 benchmarks/v9 --replay
```

## How well do the results transfer to real changes?

[SkillBench transfer](benchmarks/transfer/README.md) compares text, v7 and v8 on 120 historical pull requests. A two-read budget, no additional clue and a separately acquired file inventory expose missed review signals. Replay uses anonymized counts and choices.

```sh
skillbench transfer benchmarks/transfer --replay
```

## Replan after a checked observation with v8

[Feedback and evidence](V8.md) lets a planner revise the next diagnostic check, requires a second source before filing and tracks the observed outcome separately. Explore [nine modes on 192 new incidents](benchmarks/v8/README.md). The CLI is read-only and runs offline by default.

```sh
skillgraph v8 examples/v8/review.yaml
skillbench v8 benchmarks/v8
```

## Respond to changing conditions with v7

[Adaptive memory](V7.md) tracks contradictory evidence, discounts past observations and compares the planner with short and long histories. The first choice can be inspected in a fresh process without supplying any records. [Compare 13 modes on 360 new incidents](benchmarks/v7/README.md).

```sh
skillgraph v7 examples/v7/first.yaml --learn-to warehouse-v7.json
skillgraph v7 examples/v7/unseen.yaml --memory warehouse-v7.json --choose-only
```

## Learn which evidence to inspect with v6

[Dynamic graphs](V6.md) choose a first check from a semantic ranking and optional local experience. Each observed result can end the search or redirect the next read. A separate v5 contract controls any action. [Compare eight modes on 100 training and 100 held-out incidents](benchmarks/v6/README.md).

```sh
skillgraph v6 examples/v6/first.yaml --learn-to warehouse.json
skillgraph v6 examples/v6/next.yaml --memory warehouse.json
```

## Guard execution with v5

[v5](V5.md) runs mandatory checks before a host-owned action. Authority, a bounded critic loop and an atomic reservation precede dispatch. Only a separate consumer readback can complete it. [Compare text, graph and adaptive execution on 230 tasks](benchmarks/v5/README.md).

```sh
skillgraph v5 examples/v5/contract.yaml examples/v5/records.yaml
```

## Route a compound task with v4

[Version 4](V4.md) filters the 23 checks by the structure of each record. An agent, a reviewed plan or an explicitly connected model chooses which checks answer the question. Independent branches can run together. Later checks can depend on exact earlier results.

```sh
python -m pip install .
skillgraph route examples/v4/request.yaml --plan examples/v4/plan.yaml --execute
```

[Install the router guide](skills/README.md) · [Compare four models on 260 tasks](benchmarks/v4/README.md)

## Adaptive answers

[Adaptive delivery](ADAPTIVE.md) can return a procedure, a direct graph decision or an explanation backed by graph evidence. Try the offline example below. Optional SkillBench history can inform the choice for a named model.

```sh
skillgraph adaptive examples/adaptive/request.yaml --plan examples/adaptive/selection.yaml --execute
```

[Represent missing evidence](ADAPTIVE.md#evidence-limits) · [Compare modes on 32 new cases](benchmarks/applicability/README.md)

## Start with the 23 engineering skills

Use Python 3.11+ in a virtual environment. From this checkout run the following.

```sh
python -m pip install .
skillgraph list --core
skillgraph test core
skillgraph run core/why-is-that --input '{"chain":["saved","read","used"],"witnessed":["saved","used"]}'
```

The result is `gap`. The missing observation is `read`. Inspect [the catalog](skillgraph/core_skills/README.md) or export procedures to a project with `skillgraph install core --dest .agents/skills`. Each includes agent instructions, a generated v3 graph and tests. The graph checks supplied observations locally. External investigations remain with the agent.

[Core 230](benchmarks/core230/README.md) compares six pipelines on ten new questions per public skill. Direct delivery preserved all 24 successful graph decisions, but the small model selected an incompatible graph on the other 206 questions. Check both the input schema and the question before trusting a result.

## Give an agent a graph check

[Install use-skillgraph](skills/README.md) · [Русская инструкция](skills/README.ru.md) · [Six-arm comparison](benchmarks/agents/README.md)

An agent can select a local check, inspect its trace and report the decision. Use `skillbench feedback STATE.json LABEL` to check whether a reported label agrees with the graph. A matching label says nothing about whether the agent chose the right check.

## SkillBench

Install this checkout with the command below to get both CLIs. Run `skillbench demo` offline, inspect a local Markdown procedure with `skillbench check PATH`, or [compare four arms on external SkillsBench tasks](benchmarks/external/README.md). The external runner checks the actual output files in a fresh container using the upstream verifier. See [the paired receipts](benchmarks/external/results.json) for the scope of the experiment.

## Compile prose with no editing

Use Python 3.11+ in a virtual environment. From a checkout run the following.

```sh
python -m pip install '.[test]'
mkdir my-review
printf '%s\n' '# Lead time' 'Measure elapsed time from queued to ready.' > my-review/SKILL.md
skillgraph compile ./my-review --auto --mermaid
skillgraph run ./my-review --input '{"queued":"09:20","ready":"10:05"}'
skillgraph explain ./my-review
```

This example produces 45 minutes. The generated `skill.graph.yaml` contains source line references and the derived machine. Keep it with the original Markdown. The loader re-derives the plan and rejects changes to either file. Use a fresh directory to rebuild after a source edit.

**The distinction between building and executing matters.** A procedure can compile while still requiring a model for every decision. Check `status`, `facts.evidence` and `facts.coverage` before using a result. Only a small set of checks has local implementations. An ordinary language instruction cannot grant an external capability.

## Run the first skill

Python 3.11+ in a virtual environment.

```sh
git clone https://github.com/tdesc/SkillGraph.git
cd SkillGraph
python -m pip install '.[test]'
skillgraph list
skillgraph test operator-critic
skillgraph run ast-scanner --input '{"source":"async def save(): pass","name":"save"}'
skillgraph compile operator-critic --mermaid
skillgraph explain silent-unwired
python -m pytest -q
```

The scanner returns `found` with the location of the async function. Inspect `trace` to see which tools ran. The CLI accepts either a bundled name or a directory. A local directory takes precedence.

## Original comparison · four manually specified workflows

We ran 20 paired engineering cases with Qwen2.5-7B-Instruct-4bit. The model chose each tool in the text arm. LangGraph chose tools in the graph arm. Both asked the same model for a final answer using their own observations.

| Measurement | Text | Graph |
|---|---:|---:|
| Exact tool sequence | 8/20 | 20/20 |
| Correct model answer | 13/20 | 16/20 |
| Both correct | 6/20 | 16/20 |
| Model calls | 84 | 20 |
| Reported tokens | 22,275 | 5,784 |
| Median time per case | 19.8 s | 6.6 s |

Routing improved in 12 pairs. Answers improved in three. The model still misreported four graph outcomes. For example, an empty candidate list produced `held` in the workflow and `blocked` in the model reply. Use the checked state for automated decisions.

These are purpose-built fixtures with hand-reviewed graphs, one run per arm. Timing depends on local server load. [Inspect every paired decision](benchmarks/RESULTS.md).

## What changes when you add a graph?

Consider a reviewer checking a series of proposed actions. A proposal outside the allowed scope ends the review. Missing evidence permits one more proposal. The caller still owns every real-world decision.

```mermaid
flowchart LR
    A[Propose] -->|candidate| B[Review]
    B -->|accept or block| C[Report]
    B -->|revise| A
    A -->|empty or limit reached| C
```

See the [instructions](skillgraph/skills/operator-critic/SKILL.md), [executable graph](skillgraph/skills/operator-critic/skill.graph.yaml) and [cases](skillgraph/skills/operator-critic/cases.yaml). Change `max_visits` from 2 to 1 in a copy. The missing-evidence case with a valid second proposal now stops at `held`.

| Skill | Input | Observable outcome |
|---|---|---|
| [ast-scanner](skillgraph/skills/ast-scanner) | Python source and an exact function name | Find nested and async definitions, distinguish invalid input from an empty scan |
| [operator-critic](skillgraph/skills/operator-critic) | Candidates, allowed actions, evidence labels | Block out-of-scope actions and bound revisions |
| [silent-unwired](skillgraph/skills/silent-unwired) | Two captured runs | Check a setting at the argument and observed effect boundaries |
| [hypothesis-driven-closed-loop](skillgraph/skills/hypothesis-driven-closed-loop) | Requested, delivered and applied values | Locate the first mismatch or report missing evidence |

## Choose a format

- Use `skillgraph compile DIR --auto` for plain Markdown. Network access is unnecessary during compilation. See [runtime setup and limitations](AUTO.md).
- For precise event contracts, use a [version 1 fenced graph](SPEC.md#offline-example). The importer writes a draft for manual review.
- Use `init --legacy` with an explicit chat endpoint and model only to reproduce the earlier generative YAML importer. It sends the entire Markdown file and can generate invalid transitions.

## Python API

```python
from skillgraph import compile_skill
from skillgraph.cli import BUILTINS

graph = compile_skill(BUILTINS / "ast-scanner")
state = graph.invoke({"input": {"source": "def save(): pass", "name": "save"}})
assert state["status"] == "ok" and state["facts"]["result"] == "found"
```

## Reproduce the comparison

[Read the protocol](benchmarks/PROTOCOL.md) or replay the saved responses without a model.

```sh
python -m benchmarks.report benchmarks/text.jsonl benchmarks/graph.jsonl
python -m benchmarks.compare > comparison.html
```

Open `comparison.html` locally to filter cases and inspect tool observations and raw model replies side by side.

For fresh inference, start a compatible local endpoint with the model above. The runner creates new files and refuses to overwrite results.

```sh
python -m benchmarks.run --arm text --output text-new.jsonl
python -m benchmarks.run --arm graph --output graph-new.jsonl
python -m benchmarks.report text-new.jsonl graph-new.jsonl
```

## Trust and license

Use trusted inputs. SkillGraph provides no sandbox for custom Python operators. Built-ins examine supplied observations and labels. They never execute suggested actions or authenticate evidence. Never treat a review result as a permission grant.

[Custom source-available license](LICENSE) based on MIT terms. Anthropic, PBC and its controlled subsidiaries are excluded. Claude users remain eligible. Dependencies retain their own licenses.
