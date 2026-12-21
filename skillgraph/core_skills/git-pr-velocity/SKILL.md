---
name: git-pr-velocity
description: "Measure time from goal receipt to the first open pull request, including waiting, test and integration costs."
---

# Measure delivery through the first pull request

1. Assign one work ID. Record the observed goal receipt, adopted base commit, first edit, validation, review, packaging and first PR URL with timestamps and time zones.
2. Separate wall time from overlapping activity. Attribute intervals to work, waiting, rework or unknown time using observed boundaries. Preserve base changes and retries.
3. Pair duration with change scope, test results and outstanding defects. A fast empty diff or a draft link alone cannot demonstrate useful delivery.
4. Report missing timestamps and open intervals. The measurement does not authorize creating, pushing or merging a PR.

## Check recorded observations

Local check: core/git-pr-velocity

Provide ordered ISO 8601 timestamps with UTC offsets. Null pr_opened leaves the interval open. Setup includes the wait for base adoption. Checks can be passed, failed or unknown.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/git-pr-velocity`. Never invent a missing observation.

```sh
skillgraph run core/git-pr-velocity --input '{"goal_received":"2026-03-01T23:55:00Z","base_adopted":"2026-03-02T00:00:00Z","pr_opened":"2026-03-02T01:15:00+01:00","checks":"passed"}'
```

Expect `measured` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
