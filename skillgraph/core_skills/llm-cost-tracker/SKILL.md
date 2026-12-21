---
name: llm-cost-tracker
description: "Reconcile model requests, token use, estimated spend and discarded outputs from usage records."
---

# Account for unique model calls

1. Trace the request builder, provider, response validator and actual consumer. Keep retries, fallbacks and evaluators as distinct calls. Link each to its served model, rate period and stable ID.
2. Reconcile duplicate exports and streaming chunks. Check whether cached and reasoning tokens are already included in totals. Keep unknown usage and pending charges separate from zero.
3. Group records by compatible rate and currency. Separate billed amounts from estimates. Identify which generated fields reached a consumer and which were discarded.
4. Compare cost per verified outcome with latency and quality before recommending an optimization. Trim repeated context only after a paired quality check.

## Check recorded observations

Local check: core/llm-cost-tracker

Use complete call records at one flat rate. Rates are nonnegative integer currency units per million tokens. For fractional prices use a smaller unit such as cents. cost_microunits is in millionths of that chosen unit. Unused counts whole discarded outputs. Conflicting records invalidate the estimate.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/llm-cost-tracker`. Never invent a missing observation.

```sh
skillgraph run core/llm-cost-tracker --input '{"calls":[{"call":"q1","input_tokens":100,"output_tokens":20,"used":true},{"call":"q1","input_tokens":100,"output_tokens":20,"used":true},{"call":"q2","input_tokens":100,"output_tokens":20,"used":false}],"input_per_million":2,"output_per_million":5}'
```

Expect `accounted` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
