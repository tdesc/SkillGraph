---
name: hypothesis-driven-closed-loop
description: "Distinguish competing causes of an ambiguous regression before editing. Skip simple syntax corrections."
---

# Test competing explanations

1. Specify the symptom, intended behavior and smallest reproducible input. Track what the producer requested, what the adapter delivered and what the consumer actually used.
2. Write plausible explanations and one falsifiable prediction per explanation. Choose a probe where the predictions diverge. If only one candidate is credible, state how it could fail.
3. Record predictions before probing. Prefer a read-only observation or focused test. If a probe leaves multiple candidates, choose a different observation or report the ambiguity.
4. Change the earliest supported cause. Repeat the same probe and a negative control. Verify the user-visible outcome separately. If the change fails, reopen the hypothesis set.

## Check recorded observations

Local check: core/hypothesis-driven-closed-loop

Map each candidate to its predicted observation label for one probe. With no predictions return `unsupported` even if the observation is null. Supply at least one prediction before probing. With predictions, a null observation means `probe`. A unique match is still provisional.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/hypothesis-driven-closed-loop`. Never invent a missing observation.

```sh
skillgraph run core/hypothesis-driven-closed-loop --input '{"predictions":{"cache":"old","adapter":"missing"},"observation":"missing"}'
```

Expect `candidate` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
