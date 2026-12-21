---
name: swe-repair-cycle
description: "Repair a reproducible software defect and verify its callers, regression coverage and affected runtime."
---

# Close the repair loop

1. Read the value at the failing boundary. Reproduce the smallest failure on the intended revision. If the measured value already satisfies the contract, investigate the assertion or stale environment first.
2. Name the one behavior to change. Patch its owner. Change an expectation only when the documented contract shows it was wrong.
3. Rerun the failing case, inspect direct callers and configuration, and try a neighboring valid input. Record the first failure if a check changes direction.
4. Add a regression that fails before and passes after. When the original symptom was live, check that same path on the updated build or leave runtime verification open.
5. Hand off the cause, changed surface, tests, remaining uncertainty and a reusable check for recurrence.

## Check recorded observations

Local check: core/swe-repair-cycle

Use true for a completed, successful step. Set live_required from the original symptom. The graph returns the first incomplete step. A verified patch says nothing about deployment.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/swe-repair-cycle`. Never invent a missing observation.

```sh
skillgraph run core/swe-repair-cycle --input '{"reproduced":true,"focused":true,"callers":true,"regression":true,"live_required":true,"live_verified":false}'
```

Expect `verify_runtime` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
