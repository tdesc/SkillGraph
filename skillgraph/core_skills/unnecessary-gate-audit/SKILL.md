---
name: unnecessary-gate-audit
description: "Identify clarification or approval steps whose possible answers lead to identical behavior."
---

# Test the value of a decision gate

1. Identify who asks, who answers and which downstream operation should change. Protect mandatory authority, privacy and safety checks even when recent answers were identical.
2. Trace the full set of plausible answers through defaults, overrides and validation to the actual consumer. Compare resource, side effects, timing, evidence and risk as well as output.
3. Replay two materially different answers with the same surrounding state. A changed form field alone is weak evidence. Check whether a later gate silently overwrites it.
4. Recommend removing, merging or defaulting a gate only if outcomes are equivalent and authority permits it. Preserve an override and test a case that genuinely needs clarification.

## Check recorded observations

Local check: core/unnecessary-gate-audit

Map answer IDs to normalized downstream path IDs, including effects and risk. Supply mandatory separately. A redundant candidate requires review before any removal.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/unnecessary-gate-audit`. Never invent a missing observation.

```sh
skillgraph run core/unnecessary-gate-audit --input '{"paths":{"yes":"same","no":"same"},"mandatory":false}'
```

Expect `redundant_candidate` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
