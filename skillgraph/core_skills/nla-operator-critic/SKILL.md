---
name: nla-operator-critic
description: "Review a proposed consequential action before execution and compare the expected outcome with independent evidence afterward."
---

# Check a proposal and its outcome

1. State the requested artifact, exact proposed action, affected resource, expected change and stopping point. Supply the actual permission scope separately from the proposal.
2. Take a critical pass. Check that the proposal serves the goal and falls within scope. Check evidence against the same target, inputs and revision. Record any missing prerequisite or safer narrower step.
3. If an action is permitted and independently performed, verify the resulting state at its consumer. A queue ID proves submission only. A successful process may still produce an unusable file.
4. Report the proposal, reason for holding or proceeding, observed outcome and any unresolved discrepancy. Label a self-review as such. Never treat this check as authorization.

## Check recorded observations

Local check: core/nla-operator-critic

Compare action names, required evidence labels and the observed outcome ID. Use null before an observation exists. Labels require independent inspection.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/nla-operator-critic`. Never invent a missing observation.

```sh
skillgraph run core/nla-operator-critic --input '{"action":"publish","allowed":["read"],"required":["test"],"evidence":["test"],"expected":"artifact-2","observed":null}'
```

Expect `blocked` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
