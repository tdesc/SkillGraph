# Automatic compiler · 0.2

This page describes the default v2 behavior. See the [v3 preview](V3.md) for automatic or explicit operation selection, context protection and partial retries.

The automatic compiler targets **local decision support**. It accepts a UTF-8 Markdown document with prose and emits a source-bound version 2 plan. It never interprets arbitrary YAML from a model. No application edits, publishing, command execution or authentication are implemented.

## Compilation

1. Read the original bytes, skip front matter and isolate fenced blocks. Keep section spans, candidate constraints, possible external actions and recognized numeric limits. A heading without prose is insufficient.
2. Match groups of related terms in the body to typed capabilities. The matcher uses English expressions. Skill identifiers, paths, fixtures and expected answers are outside synthesis. A match can be ambiguous, especially in examples or negations.
3. Insert missing prerequisite operations. For example, a definition scan requires parsing. Each insertion has a round number and a reason in `repairs`. Stop after four dependency passes.
4. Lower sections and native operations into a finite state machine. Operator and edge names come from code. Validate all targets, event sets, reachability, limits and exit paths using the strict graph validator. Compile the result to LangGraph before writing the file.
5. On reload, check exact source identity and re-derive the entire plan, including the IR and repairs. Version 2 files are derived data. To author a custom graph, use [version 1](SPEC.md).

```mermaid
flowchart LR
  S[Source sections] --> T[Bound operations]
  T --> R{Any unresolved items?}
  R -->|No| F[Return]
  R -->|Yes| M{Model configured?}
  M -->|No| H[Return partial status]
  M -->|Yes| C[Classify pending items]
  C --> V{Schema and choices valid?}
  V -->|Yes| F
  V -->|No| B{Repair available?}
  B -->|Yes| C
  B -->|No| H
```

The graph is derived from source structure. Section roles such as `reason`, `verify`, `transform` and `branch` select and rank source clauses for model decisions. A section named “verify” is no proof of verification. Only the typed operations below implement specific domain checks. The common runtime also enforces branch conditions, JSON answer shape, candidate membership and retry limits.

| Detected capability | Input contract | Computation |
|---|---|---|
| Function definitions | `source`, `name` | Python AST syntax check and exact nested or async name matching |
| Delivery diagnosis | `requested`, optional `delivered` and `applied` | Locate the first mismatch under exact-value semantics |
| Paired argument check | `a` and `b`, each with `setting`, `context`, `argument`, `effect` | Compare contexts, provider arguments and effects |
| Elapsed time | Endpoint names extracted from “elapsed time from X to Y” | Same-day 24-hour HH:MM to minutes. A missing finish gives unavailable |
| Stop conditions | `focused_attempts` and `new_hypothesis`, or `elapsed_min`, `delivered` and optional `blocker` | Recognized attempt and minute limits can stop an item |

Matching a capability does not guarantee it covers all rules in the source. When multiple contracts apply, the first completed native result wins, subject to budget checks. An incompatible answer vocabulary can require model interpretation. If a budget stop is triggered and the vocabulary excludes that result, execution fails before a model can override it. Do not rely on this mechanism for authorization, policy enforcement or external actions.

## Model-assisted decisions

```sh
skillgraph run ./my-skill --input '{"task":"Select a category","choices":["yes","no"],"batch":[{"question":"..."}]}' \
  --endpoint http://localhost:7339/v1/chat/completions --model mlx-community/Qwen2.5-7B-Instruct-4bit
```

Model use sends selected source lines, the task, choices and pending input objects to the configured endpoint. Use trusted providers and documents. Each section contributes up to four lines. Up to 18 lines enter a prompt. Ranking uses lexical overlap with the request and a role-dependent priority for rule language. It can miss important context. Fenced code is excluded from prompts. No request is made when local operations fully resolve the task.

For offline use, omit endpoint and model. The same interface accepts a single input object or a `batch` of 1–32 objects. With a batch, the optional `choices` field constrains output. Unresolved slots are null. A malformed model answer gets at most one retry with validation feedback. This verifies format rather than truth. Inspect per-item `via`, traces and `facts.coverage` to distinguish native results, model answers, selected lines and unobserved requirements. Rule detection is heuristic. Unmarked rules can still be missed.

| Status | Meaning |
|---|---|
| `ok` | All slots resolved. Correctness still needs testing. |
| `model_required` | At least one decision requires a model. No model was supplied. |
| `invalid_response` | Model validation exhausted its retry budget. |

CLI completion returns 0, incomplete results return 1, and invalid input returns 2. Source and plan size limits are 64 KiB each with at most 40 source sections. The compiler rejects conflicting recognized limits. It cannot detect all contradictions.

## Regression corpus

Keep private skills outside the repository. Create a manifest mapping each subdirectory name to the SHA-256 digest of its SKILL.md. The cases file is a JSON array with one record per name. For example, a skill named `timer` with the README lead time instructions can use this record.

```json
[{"name":"timer","question":"Elapsed minutes?","labels":["10","45"],
  "cases":[{"input":{"queued":"09:20","ready":"10:05"},"expected":"45"}]}]
```

```sh
python -m benchmarks.regress SOURCE_ROOT NEW_OUTPUT MANIFEST.json CASES.json
```

The runner compiles the entire manifest before reading test cases. The native run needs no network. Add `--endpoint URL --model NAME` for the hybrid arm. Add `--compare` for an additional full-text and no-skill comparison. With this flag the full original documents are sent to the endpoint. Output directories contain private source copies, decisions and prompts. Do not publish those directories by default. Use a new destination for each run.
