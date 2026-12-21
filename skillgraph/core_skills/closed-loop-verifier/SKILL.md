---
name: closed-loop-verifier
description: "Evaluate a claimed dependency using a matched baseline, read interruption, sham and restoration."
---

# Verify that a recorded read mattered

1. Pin the episode, build, input, randomness and observable success criterion. Validate the intact baseline and verify the consumer actually read the source.
2. Isolate that read in a controlled environment. Compare a matched run with the read removed, a sham change preserving the read and a restoration. Record failures of the apparatus separately.
3. If the sham or restoration fails, leave attribution open. If the cut also succeeds, state the tested dependency was undetected. Check for an alternate data path.
4. Report graph integrity, causal sensitivity, usefulness and product outcome separately. For a claimed learned repair, verify its recorded origin and later use on a fresh case.

## Check recorded observations

Local check: core/closed-loop-verifier

Booleans describe observed success under each condition. Matched must include comparable inputs and working instrumentation. A missing run cannot be encoded as failure.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/closed-loop-verifier`. Never invent a missing observation.

```sh
skillgraph run core/closed-loop-verifier --input '{"matched":true,"baseline":true,"cut":false,"sham":true,"restored":true,"read_observed":true}'
```

Expect `dependency_supported` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
