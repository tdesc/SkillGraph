---
name: nobody-asked
description: "Check scope creep when a useful suggestion might silently become an unrequested external action."
---

# Separate the request from optional work

1. Read the active goal, previous authorizations and latest corrections. Name the deliverable and list the actions needed to produce it.
2. For each extra action, ask what would fail without it. Keep optional improvements as suggestions. Distinguish a necessary local check from an external mutation.
3. Compare each consequential action with the exact resource and operation already authorized. If an essential decision is missing, ask once and continue independent work.
4. When scope changes, discard obsolete steps and preserve completed evidence. Report what actually changed and which suggestions remain proposals.

## Check recorded observations

Local check: core/nobody-asked

Use precise action IDs including resource scope. External is the set of effects requiring explicit permission. An action can be authorized yet irrelevant to this request. The graph never grants authority.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/nobody-asked`. Never invent a missing observation.

```sh
skillgraph run core/nobody-asked --input '{"proposed":["edit","deploy"],"requested":["edit"],"prerequisites":["test"],"external":["deploy"],"authorized":[]}'
```

Expect `proposal_only` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
