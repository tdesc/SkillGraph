---
name: skill-router
description: "Select an available skill for the first unresolved part of an engineering request when several descriptions overlap."
---

# Choose a relevant procedure

1. Extract the current deliverable, explicit skill names and the first unknown that can change the next action. Preserve earlier constraints. For a routine task with no special need, proceed directly.
2. Inspect available descriptions before loading bodies. Check actual tool access separately. Preserve explicit choices and disclose unavailable ones.
3. Match by evidence. For an accepted but ineffective option use silent-unwired. For a lost serialized field use schema-contract-audit. For a green test that misses a broken edge use causal-chain-test-audit. For competing causes use hypothesis-driven-closed-loop.
4. Choose one primary procedure. Add another only to cover a concrete unresolved gap. If two paths have different consequences, inspect a discriminating observation before asking a question. Avoid recursive routing.

## Check recorded observations

Local check: core/skill-router

Supply installed names, explicitly requested names and candidates already matched to the task. This check filters availability and preserves explicit choices. It does not infer intent from arbitrary prose.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/skill-router`. Never invent a missing observation.

```sh
skillgraph run core/skill-router --input '{"available":["silent-unwired","why-is-that"],"explicit":[],"candidates":["silent-unwired","absent"]}'
```

Expect `selected` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
