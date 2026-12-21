---
name: fable-review
description: "Review a plan, patch or completion report when its claims may outrun the available evidence."
---

# Review claims against the actual deliverable

1. Quote the requested outcome and identify the review stage. For a plan, test feasibility and the proposed acceptance criteria. For a patch, inspect the diff and its callers. For a completion report, reopen the exact output.
2. Split the main claim into independently falsifiable statements. Link each to an artifact and its revision. Try a counterexample that could pass the current checks while violating the request.
3. Distinguish a contradiction from missing proof. A successful build alone cannot establish that the released package includes the file.
4. Lead with the consequential gap, a reproducible observation and the smallest correction. Recheck the corrected artifact. If review alone was requested, leave the change as a proposal.

## Check recorded observations

Local check: core/fable-review

Give each claim a stable ID. A contradiction takes precedence over supporting labels. The check compares IDs and cannot authenticate the underlying evidence.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/fable-review`. Never invent a missing observation.

```sh
skillgraph run core/fable-review --input '{"claims":["build","installed"],"observed":["build"],"contradicted":[]}'
```

Expect `unverified` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
