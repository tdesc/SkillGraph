---
name: first-causal-break-hunter
description: "Locate the earliest supported divergence in a single execution trace before downstream failures obscure its origin."
---

# Find the first divergent boundary

1. Define the expected invariant at each boundary, allowing documented transformations. Pin the episode, entity, revision and clock. Record the investigation start if timing matters.
2. Order observations by data dependency. Find the last confirmed correct value and first divergent value. Stop at a missing observation or identity switch. If the first sample is wrong, the origin may be upstream.
3. Falsify the suspected edge with a matched intervention and control. A mismatch localizes a candidate. Confirm that repairing it restores the downstream behavior before attributing cause.
4. Report the two boundary records, alternate explanations, falsifier and remaining gap. Measure time to proof separately from time to first suspicion.

## Check recorded observations

Local check: core/first-causal-break-hunter

Pass a chain of normalized string values from one episode. Null observed marks an evidence gap. Supply an explicit row for each required edge. The check finds divergence without proving causality.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/first-causal-break-hunter`. Never invent a missing observation.

```sh
skillgraph run core/first-causal-break-hunter --input '{"chain":[{"name":"ingest","episode":"e","expected":"v2","observed":"v2"},{"name":"apply","episode":"e","expected":"v2","observed":"v1"}]}'
```

Expect `first_divergence` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
