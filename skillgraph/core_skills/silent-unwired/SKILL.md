---
name: silent-unwired
description: "Check whether accepted settings actually change the intended provider argument using a controlled pair of runs."
---

# Find a setting that disappears before use

1. Select one setting whose contract requires a different effective argument. Record defaults, normalization, feature flags, the invocation boundary and the expected observable effect.
2. Trace the value from parsing through storage and request assembly into the actual provider call. If no call was observed, mark consumption unknown.
3. Run a matched pair varying only this setting. Verify the provider, cache state, revision and comparison context. Distinguish intentional normalization from a dropped value.
4. If arguments differ but behavior stays unchanged, inspect downstream masking. If they coincide unexpectedly, locate the first edge that discarded the difference and repeat the pair after repair.

## Check recorded observations

Local check: core/silent-unwired

Use normalized observations from two invocations. Equal settings or different contexts are `incomparable`. Set the pair’s `expected_change` to true when distinct effective arguments are required (the legacy default), false for intentional normalization (`unsupported`), or null when the contract is unknown (`inconclusive`).

Use null for an unobserved `argument` or `effect`. Every string is treated as an actual observation. An unobserved argument makes the check `inconclusive`. Equal observed arguments under a required contrast indicate `unwired`. For distinct arguments, missing or equal effects are `inconclusive`. Changed effects alone cannot establish the cause.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/silent-unwired`. Never invent a missing observation.

```sh
skillgraph run core/silent-unwired --input '{"a":{"context":"control","setting":"low","argument":"default","effect":"slow"},"b":{"context":"control","setting":"high","argument":"default","effect":"slow"}}'
```

Expect `unwired` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
