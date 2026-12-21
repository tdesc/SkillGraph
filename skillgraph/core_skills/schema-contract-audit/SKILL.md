---
name: schema-contract-audit
description: "Trace required fields through serialization, persistence and dispatch when versions, nulls or types may change."
---

# Compare a contract at each handoff

1. Read the producer and consumer schemas. Identify the authoritative version, required fields, defaults, aliases, null policy and any sanctioned conversion.
2. Capture one object before and after each handoff. Preserve identity, revision and type. Include zero, false, explicit null, absent key and unknown-version controls when allowed.
3. Compare required fields in contract order. Check serialization and readback separately from downstream use. For nested aliases, project both sides to the same documented representation.
4. Correct the first incompatible boundary. Test an older supported record, a current round trip and a malformed input. Verify the real dispatch path still consumes the field.

## Check recorded observations

Local check: core/schema-contract-audit

Compare top-level required keys and their JSON values for one version. A missing key differs from explicit null. Received extras are outside this check. Validate full types and migration rules separately.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/schema-contract-audit`. Never invent a missing observation.

```sh
skillgraph run core/schema-contract-audit --input '{"version":"2","read_version":"2","required":["count"],"sent":{"count":0},"received":{"count":false}}'
```

Expect `changed` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
