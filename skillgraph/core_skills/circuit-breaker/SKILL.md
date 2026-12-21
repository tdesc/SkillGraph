---
name: circuit-breaker
description: "Stop repetitive diagnostics during a narrowly scoped fix or packaging task. Skip open-ended investigations."
---

# Stop an unproductive repair loop

1. Define the requested stopping point and a small set of observable acceptance checks. Keep local repair, commit, PR and release distinct.
2. Pick a focused time budget. Five minutes is a useful starting point for a small fix. Allow separate packaging time when requested. Adjust for genuine risk and known test latency.
3. Test the smallest hypothesis. Repeat validation only when new information suggests a different cause or a stale result. After two fruitless checks, cut optional investigation.
4. At the budget boundary, deliver verified progress or identify the concrete blocker and next discriminating step. Preserve mandatory checks. Never mark incomplete validation as success.

## Check recorded observations

Local check: core/circuit-breaker

Use whole minutes and count completed validations in the current loop. A verified delivery takes priority, then a stated blocker. The timebox trips strictly beyond the budget.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/circuit-breaker`. Never invent a missing observation.

```sh
skillgraph run core/circuit-breaker --input '{"attempts":2,"new_hypothesis":false,"elapsed_min":4,"budget_min":5,"delivered":false,"blocker":null}'
```

Expect `stop_repeating` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
