---
name: why-is-that
description: "Explain why a decision or test result follows from evidence and identify the first missing link in the production path."
---

# Trace an explanation to its evidence

1. Restate the exact question, the decision actually made and the stronger interpretation a reader might infer.
2. Walk backward from the verdict to the governing rule, measured input, producer and original observation. Then order these links in the direction of execution.
3. For each link, cite one inspectable artifact from the same episode. Separate synthetic fixtures, local execution and live consumption. A test double witnesses only its own boundary.
4. Explain the last supported inference in plain language. Identify the earliest missing link and the smallest observation that could settle it. Avoid claiming causality from mere order.

## Check recorded observations

Local check: core/why-is-that

Pass an ordered list of unique link IDs and the IDs witnessed for one episode. The result identifies a documentation gap, independently of whether the inference is sound.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/why-is-that`. Never invent a missing observation.

```sh
skillgraph run core/why-is-that --input '{"chain":["stored","loaded","used"],"witnessed":["stored","used"]}'
```

Expect `gap` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
