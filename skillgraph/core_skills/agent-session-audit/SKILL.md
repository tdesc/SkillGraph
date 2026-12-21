---
name: agent-session-audit
description: "Reconstruct delegated work from session traces and compare validated outcomes, latency and failed handoffs."
---

# Reconstruct actual delegation

1. Freeze the goal, input set, revision, capabilities and acceptance rule. Keep materially different attempts in separate cohorts.
2. Map each request ID to its parent, dispatched worker, time interval, retries, tool evidence and terminal outcome. Separate a proposed call from an admitted or completed one.
3. Check missing parents and cycles before counting. Overlap contributes to summed work but only once to elapsed wall time. Compare distinct verified outcomes separately from successful attempts.
4. Find the first handoff that lost a constraint or evidence. Cite the two sides, explain the user-visible consequence and give a minimal repair. Redact private transcript content.

## Check recorded observations

Local check: core/agent-session-audit

Use one clock and finished attempts. Parent is null for a root. Set verified from independent output checks. Wall is the overall span. Work sums intervals, including nested waits. Verified counts attempts.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/agent-session-audit`. Never invent a missing observation.

```sh
skillgraph run core/agent-session-audit --input '{"attempts":[{"id":"main","parent":null,"start":0,"end":10,"verified":false},{"id":"review","parent":"main","start":3,"end":8,"verified":true}]}'
```

Expect `summarized` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
