---
name: causal-chain-test-audit
description: "Audit whether a test can detect a broken production link using a controlled mutation and restoration."
---

# Challenge the test oracle

1. State the exact behavior the test claims to protect. Identify the real producer, transformation, consumer and observable outcome. Document where a fixture replaces any part of that path.
2. Link input, branch activation and output to one episode. Ask what could be disconnected while the test remained green. A mock returning the expected value can hide a missing call.
3. In an isolated test, start with a passing baseline. Change only the suspect link and confirm the intervention reached it. Verify the failure reason and restore the intact behavior.
4. Distinguish sensitivity to the mutation from broader product correctness. If the mutation passes, strengthen the assertion at the first unobserved consumer and repeat the control.

## Check recorded observations

Local check: core/causal-chain-test-audit

Set mutation to true when the test still passes after a confirmed mutation. Use episode IDs from the target and the consumer witness. Do not fill missing control results with false.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/causal-chain-test-audit`. Never invent a missing observation.

```sh
skillgraph run core/causal-chain-test-audit --input '{"episode":"a","witness_episode":"a","real_consumer":true,"baseline":true,"mutation":true,"restored":true}'
```

Expect `blind_test` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
