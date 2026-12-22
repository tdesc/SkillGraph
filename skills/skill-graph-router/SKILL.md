---
name: skill-graph-router
description: Route a SkillGraph v4 task to one or more local Engineering Core checks. Use for compound questions, alternative branches, repeated observations or a check that depends on a previous result.
---

# Skill Graph Router

Use a host with SkillGraph v4 installed. The CLI runs bundled read-only checks on supplied evidence. Do not send the observations to a model service without authorization.

1. Split the question into requested conclusions. Assign each input record a stable ID. Keep observed values and types, including missing values. If an observation is unavailable, state what is missing.
2. Write a YAML file with `question` and `records`, a map from record ID to observed fields. Run `skillgraph route request.yaml`. Inspect the eligible menu. Use `skillgraph explain core/NAME` for the full input contract. A compatible input alone does not establish that the check can answer the question.
3. Build a plan like the example. Give each check its own ID. Use distinct steps for complementary conclusions and repeated observations. Put prerequisites in `after`. Use `when` for exact labels on prior successful steps. Leave independent checks unconnected. If a distinction cannot be made from observations, leave that part unanswered. An entirely unsupported question gets `steps: []` and `unanswered: true`.
4. Validate and execute with `skillgraph route request.yaml --plan plan.yaml --execute`. Preserve every step's status, evidence and result. Mention skipped checks and failed prerequisites separately. Report contradictions under the same `claim` without voting. If a check fails, keep results from unrelated branches. Never infer deployment, permission or a live action from an offline result.

## When a procedure or explanation is needed

Use `skillgraph adaptive request.yaml --plan selection.yaml --execute`. Start from the v4 plan and add `explain: true` for interpretation or `guides: [why-is-that]` for procedural advice. Use an empty step list for a how-to alone. Keep `unanswered: true` for facts the observations cannot establish. Check the returned `mode` and `reason` after execution. An ambiguous check can switch to hybrid delivery. Preserve the authoritative labels even if `model_text` disagrees. Use a model endpoint only when the user has authorized disclosure of the submitted data.

For `silent-unwired` use null for missing arguments or effects. Declare `expected_change` on the pair, using false for intentional normalization or null for an unknown contract. Pass strings only for observed values. For `hypothesis-driven-closed-loop` supply falsifiable predictions. If a check returns `unsupported`, report the reason and keep dependent steps blocked.

## Example

For example, the following plan checks field transmission and the evidence trail independently. A pair of provider calls matters only when the field survived transmission.

```yaml
version: 4
unanswered: false
steps:
  - {id: payload, skill: schema-contract-audit, record: message}
  - {id: trail, skill: why-is-that, record: trace}
  - id: provider
    skill: silent-unwired
    record: runs
    when: {payload: preserved}
```

An exit code of 1 can accompany a partial, unsupported, conflicting or failed result. Inspect the JSON even then. Exit code 2 indicates invalid invocation or input.
