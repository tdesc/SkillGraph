---
name: wasted-time
description: "Contain long retries or supervision loops when an expensive run may never exercise the intended change."
---

# Decide whether another run can teach anything

1. Define the product transition, time budget, owner and decisive signal before starting. Check that the target build includes the change and can reach the relevant branch.
2. Run one small canary. Observe the actual treatment and baseline at the consumer. Identical treatments cannot test the intended difference even if both completed.
3. Separate preparation, waiting, execution and evaluation. Poll only when a new state could change the decision. Reconcile a moving base before scaling.
4. Stop redundant attempts at the budget. Retain the last observation, remaining uncertainty and the cheapest discriminating next step. Scale only after evaluating the canary.

## Check recorded observations

Local check: core/wasted-time

Use one time unit for elapsed and budget. Baseline and treatment describe effective inputs. An outcome calls for assessment even if it is unfavorable.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/wasted-time`. Never invent a missing observation.

```sh
skillgraph run core/wasted-time --input '{"elapsed":4,"budget":5,"activated":true,"baseline":"old","treatment":"old","outcome":null}'
```

Expect `no_contrast` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
