---
name: coordinate-agent-tests
description: "Avoid duplicate test runs and resource contention when agents share test infrastructure."
---

# Coordinate a shared test run

1. Identify the test subset, source revision including dirty changes, runner options, dependencies and exclusive resources. Group equivalent requests by all of those properties.
2. Consult the shared scheduler or owner. Attach to an equivalent active run. A different revision needs its own result. Avoid running overlapping writes or restarting another agent's service.
3. If capacity exists, request an atomic reservation. Recheck ownership after waiting. Record the exact command, start time, lease and owner. Release your reservation on exit.
4. Share a result with its revision, failing assertion, skipped cases and logs. A queued job or expired lease gives no test verdict. Without a shared coordinator, agree on one runner before overlapping work.

## Check recorded observations

Local check: core/coordinate-agent-tests

Use request as a suite and environment key. Map active keys to revision IDs. Slots measure shared capacity. The snapshot can suggest requesting a slot but cannot reserve it.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/coordinate-agent-tests`. Never invent a missing observation.

```sh
skillgraph run core/coordinate-agent-tests --input '{"request":"api-linux","revision":"c1","active":{"api-linux":"c1"},"slots":2}'
```

Expect `join_existing` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
