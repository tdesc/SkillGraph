# Engineering Core

[По-русски](README.ru.md) · [Compiler](../../V3.md) · [License](../../LICENSE)

Each of these 23 directories is a standalone agent skill. Read the `SKILL.md` to investigate the problem. Use the associated LangGraph check to evaluate one explicit part of the procedure on recorded observations. Each folder includes the source, a generated v3 plan and contrasting cases with expected outcomes.

## Get started

Use Python 3.11+ in a virtual environment. From the repository root run the following.

```sh
python -m pip install .
skillgraph list --core
skillgraph test core
skillgraph explain core/schema-contract-audit
skillgraph run core/schema-contract-audit --input '{"version":"2","read_version":"2","required":["retry"],"sent":{"retry":false},"received":{"retry":0}}'
```

Read `facts.result` and `facts.evidence[0]`. Here the result is `changed` and the first changed field is `retry`. Boolean false and numeric zero differ. Finding that difference alone cannot tell you where conversion happened. Run the same check at successive boundaries.

## Give skills to an agent

Run one of these commands **from the project where the agent works**. Keep the environment with `skillgraph` on its PATH.

```sh
skillgraph install core/schema-contract-audit core/why-is-that --dest .agents/skills
```

For the whole set, use this command in a clean destination.

```sh
skillgraph install core --dest .agents/skills
```

The installer checks for collisions before copying. It leaves existing skill directories alone and exits with an error on a name conflict. It never edits global agent settings. Point other hosts to their own skill directory. With no CLI, copy a complete folder and use the written workflow. Running a real browser, reading a repository or checking a live service requires separate tools and appropriate access.

Try this in a fresh session with the selected skills available.

> Use $schema-contract-audit. The v2 writer sent retry=false. The v2 reader saw retry=0. Check the field, show the observation and say what remains unknown.

For an agent without native skill discovery, provide the relevant Markdown file and the CLI. Ask it to inspect `skillgraph explain core/NAME` for the JSON schema and sample. Keep missing observations unknown. The four older [examples](../skills/README.md) and their [agent guide](../../skills/README.md) remain available by short name. The names `core/silent-unwired` and `core/hypothesis-driven-closed-loop` select separate checks with different inputs.

## Choose a procedure

| Skill | Question answered by its offline check |
|---|---|
| [swe-repair-cycle](swe-repair-cycle/SKILL.md) | Which verification step is still open? |
| [git-pr-velocity](git-pr-velocity/SKILL.md) | How long did it take to open the first PR? |
| [playwright](playwright/SKILL.md) | Is the recorded UI target current, unique and visible? |
| [coordinate-agent-tests](coordinate-agent-tests/SKILL.md) | Should a test request join, wait or request capacity? |
| [hypothesis-driven-closed-loop](hypothesis-driven-closed-loop/SKILL.md) | Which predictions survive an observation? |
| [silent-unwired](silent-unwired/SKILL.md) | Did a changed setting reach the provider argument? |
| [first-causal-break-hunter](first-causal-break-hunter/SKILL.md) | Where did a single trace first diverge or lose evidence? |
| [graph-risk-repair](graph-risk-repair/SKILL.md) | Which transition violates the action protocol? |
| [why-is-that](why-is-that/SKILL.md) | Which link in the explanation lacks a witness? |
| [nla-operator-critic](nla-operator-critic/SKILL.md) | Does a proposal fit scope, evidence and observed outcome? |
| [fable-review](fable-review/SKILL.md) | Which claim has missing or contradictory evidence? |
| [closed-loop-verifier](closed-loop-verifier/SKILL.md) | Do matched interventions support a dependency? |
| [causal-chain-test-audit](causal-chain-test-audit/SKILL.md) | Did a test catch a confirmed broken link? |
| [audit-architecture-conformance](audit-architecture-conformance/SKILL.md) | Does the read match the canonical owner, revision and value? |
| [schema-contract-audit](schema-contract-audit/SKILL.md) | Did a required JSON field change or disappear? |
| [unnecessary-gate-audit](unnecessary-gate-audit/SKILL.md) | Can different answers change the downstream path? |
| [circuit-breaker](circuit-breaker/SKILL.md) | Is a focused retry still justified? |
| [wasted-time](wasted-time/SKILL.md) | Did a small trial exercise a meaningful change? |
| [llm-cost-tracker](llm-cost-tracker/SKILL.md) | What is the flat-rate estimate after duplicate removal? |
| [nobody-asked](nobody-asked/SKILL.md) | Which proposed actions exceed the supplied scope? |
| [skill-router](skill-router/SKILL.md) | Which requested or relevant skills are actually available? |
| [agent-session-audit](agent-session-audit/SKILL.md) | Are attempt relationships consistent and how much time elapsed? |
| [human-readable](human-readable/SKILL.md) | Did a rewrite retain the specified literal details? |

## Host integration and limits

```python
from skillgraph.core import compile_core, describe

name = "core/schema-contract-audit"
graph = compile_core(name)
state = graph.invoke({"input": describe(name)["example"]})
assert state["status"] == "ok"
assert state["facts"]["result"] == "changed"
```

Selecting a bundled name explicitly enables its local check. If using a directory path, pass `--operation core/NAME` with `skillgraph run PATH`. The Python equivalent is `compile_skill(path, operation="core/NAME")`. A generic v3 folder without a selected operation can return `model_required`. Use a single input object or `{"batch":[...]}` for up to 32 records. Do not mix task text or control fields into individual records.

These portable adaptations use new instructions and examples. They exclude private systems, wrappers, credentials and transcripts. The browser workflow assumes a separate Playwright host for live interaction. No browser binary or third-party skill files ship in these folders. The local operations are implemented in [engineering.py](../engineering.py). The compiler links a declared check and generates the plan. It does not derive arbitrary decision logic from prose. A graph cannot authenticate supplied evidence, grant permission or prove that an agent performed the surrounding workflow.

The historical [paired study](../../benchmarks/holdout/README.md) used different, private source documents. Its scores do not measure these adaptations. The [regression suite](../../tests/test_core.py) rebuilds the published plans and exercises local behavior and the documented commands.

[Core 230](../../benchmarks/core230/README.md) compares six ways to answer ten new questions per public skill, with a larger model as a separate reference. See the [method](../../benchmarks/core230/METHOD.md) for what was supplied to the agent and how failed selections were scored.
