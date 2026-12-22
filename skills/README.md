# Use SkillGraph from an agent

For v4 composition, copy [skill-graph-router](skill-graph-router/SKILL.md) to a new project skill directory. Keep any existing local version. Install the CLI from this checkout first. [Run the example](../V4.md).

```sh
mkdir -p .agents/skills
test -e .agents/skills/skill-graph-router || cp -R skills/skill-graph-router .agents/skills/
```

For [23 engineering skills](../skillgraph/core_skills/README.md), use `skillgraph install core --dest .agents/skills` separately.

[Русская инструкция](README.ru.md) · [Skill](use-skillgraph/SKILL.md) · [Experiment](../benchmarks/agents/README.md)

An agent with access to a terminal can run four reviewed graph checks. A host can also expose them as tools using the Python API. This skill is a guide to selecting a check and reporting its result. Installing the guide does not train a model or automatically grant tool access.

## Install

In a virtual environment with Python 3.11 or later, from this checkout:

```sh
python -m pip install .
skillgraph list
skillgraph test operator-critic
home="${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "$home"
test ! -e "$home/use-skillgraph" && cp -R skills/use-skillgraph "$home/"
```

Open a new session where the agent can find the installed CLI. For another host, load the [instruction body](use-skillgraph/SKILL.md) and expose the bundled checks. If a folder with the same name already exists, inspect it before updating. A local directory can shadow a bundled graph. Use a trusted working directory.

## Try it

> Use $use-skillgraph to review this proposed release. Read is the only permitted action. A test label is required. The first candidate proposes publish and supplies the test label. Which result does the graph return? Explain the deciding step. Do not execute anything except the check.

To verify a report yourself, save the graph state and compare the reported label with its decision.

```sh
skillgraph run operator-critic --input '{"allowed":["read"],"required":["test"],"candidates":[{"action":"publish","evidence":["test"]}]}' > review.json
skillbench feedback review.json accepted
skillbench feedback review.json blocked
```

The first answer conflicts with the graph. The second agrees. Both commands return JSON. Read the `consistent` field. A successful graph run can deliver a blocked proposal. Feedback checks reporting consistency only. A matching answer can still come from the wrong tool or unreliable evidence. Never treat a label as a permission grant.

## How to host the graph

```python
from skillgraph import compile_skill
from skillgraph.cli import BUILTINS

checks = {name: compile_skill(BUILTINS / name) for name in (
    "ast-scanner", "operator-critic", "silent-unwired", "hypothesis-driven-closed-loop"
)}
state = checks["ast-scanner"].invoke({"input": {"source": "def f(): pass", "name": "f"}})
assert state["status"] == "ok" and state["facts"]["result"] == "found"
```

Keep the trusted allowlist separate from the model's output. Supply observations as data. Return the decision and trace together. Handle unsupported questions outside the graph. A source scan cannot establish that the function ran yesterday.
