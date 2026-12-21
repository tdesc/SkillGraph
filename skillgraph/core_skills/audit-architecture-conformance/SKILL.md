---
name: audit-architecture-conformance
description: "Audit whether a value originates with the documented owner and reaches the intended consumer at the correct revision."
---

# Verify ownership and projection

1. Pick one semantic field, scope, episode and consumption phase. Read the architectural decision, current schema and implementation. Mark proposed designs separately from adopted requirements.
2. Draw the write path through persistence, projection, admission and read. Name the canonical writer and the component responsible for each transformation. A cache or display can be a valid projection without owning the source.
3. Compare facts with aligned scope, units, timestamps and provenance. Distinguish a stale read from a wrong value. Do not equate compatible partial views with a contradiction.
4. Replay a changed value and a control at the first suspect edge. Check the actual consumer. Assign the correction to the earliest violating owner and record what the evidence cannot establish.

## Check recorded observations

Local check: core/audit-architecture-conformance

Normalize values according to the agreed projection before comparison. Use null for a missing read or revision. Ownership and freshness are checked before value equality.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/audit-architecture-conformance`. Never invent a missing observation.

```sh
skillgraph run core/audit-architecture-conformance --input '{"owner":"ledger","writer":"ledger","produced":"paid","consumed":"open","revision":"b","read_revision":"a"}'
```

Expect `stale` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
