---
name: graph-risk-repair
description: "Audit stateful workflows for invalid dispatch, premature completion, approval bypass or activity past a terminal state."
---

# Check the execution path before repairing a graph

1. Map legal states and who owns each transition. Distinguish an approval, dispatch attempt, execution result, observed effect and user-facing completion.
2. Reconstruct one request from durable events. Compare checkpoint, replay, UI and authoritative state. Check that the selected branch consumes the right input revision and that a replay cannot duplicate an effect.
3. Try rejection, interrupted dispatch, stale approval and missing observation paths in isolation. Locate the first transition that violates a required invariant.
4. Repair the transition owner and verify both normal and interrupted paths. Keep user decisions explicit and respect terminal states. Never infer successful execution from presentation alone.

## Check recorded observations

Local check: core/graph-risk-repair

Use one ordered action trace. This compact protocol accepts approve, dispatch, observed and success, or a terminal reject. Indices start at zero. Terminal describes finality and includes rejection. It does not grant execution rights.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/graph-risk-repair`. Never invent a missing observation.

```sh
skillgraph run core/graph-risk-repair --input '{"events":["approve","dispatch","success"]}'
```

Expect `unproven_success` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
