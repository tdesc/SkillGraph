# SkillGraph

Turn a written procedure into an inspectable, bounded [LangGraph](https://github.com/langchain-ai/langgraph) workflow. Keep the original `SKILL.md`, review the routing rules in YAML and test the exact tool sequence against examples. Built-in operations run locally without API keys.

**[Paired experiment](benchmarks/RESULTS.md)** · **[Specification](SPEC.md)** · **[Four examples](skillgraph/skills)** · **[License](LICENSE)**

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

## Text vs graph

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

## Bring your own instructions

Start with a directory containing `SKILL.md`. Use a [fenced graph](SPEC.md#offline-example) for deterministic import. For unstructured prose you can explicitly opt in to an OpenAI-compatible chat completions endpoint. This sends the whole Markdown file to that endpoint. Choose one you trust.

```sh
skillgraph init ./my-skill --endpoint http://localhost:7339/v1/chat/completions --model mlx-community/Qwen2.5-7B-Instruct-4bit
```

For prose, the importer offers only registered operator names mentioned in the body. Supply `--ops parse scan report` to choose an explicit vocabulary for a Python scanner. See [the import rules](SPEC.md#from-prose).

Inspect `skill.graph.draft.yaml` against the original. Check each restriction, event, retry and stop. If satisfied, rename it to `skill.graph.yaml` and add a `cases.yaml`. Run `skillgraph test ./my-skill`. The loader ignores draft files.

Version 1 targets procedures that can be expressed with registered Python operations. A model can omit a requirement or invent a route. Validation checks structure and source drift. Semantic review remains necessary. The four bundled specifications were authored by hand.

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
