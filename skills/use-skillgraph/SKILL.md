---
name: use-skillgraph
description: Choose and run a bundled SkillGraph check for a Python definition, action proposal, paired configuration test or value delivery trace. Use when supplied observations support a local check. Skip unrelated requests.
---

# Use SkillGraph

Choose by the question first. Similar fields alone do not justify a tool call. Use at most one graph per question.

- **ast-scanner** needs Python source and an exact function name. It finds definitions, including nested and async ones. It cannot establish runtime calls.
- **operator-critic** reviews candidates against allowed actions and required evidence labels. It checks at most two proposals. A matching label does not prove a test ran or authorize execution.
- **silent-unwired** compares runs a and b with context, setting, argument and effect. Use when a changed setting should reach the provider. It does not prove causation.
- **hypothesis-driven-closed-loop** locates the first mismatch in one chain from requested to delivered to applied. Omit unobserved values. Explicit null is a value.
- Choose **none** for unsupported questions. Report unknown when the evidence cannot answer them. Do not invent observations.

Use the host's bundled graph tool when available. Otherwise run `skillgraph list` in a trusted directory and call `skillgraph run NAME --input JSON` with the observed object as a single argument. A local folder can shadow a bundled name. Keep source code as data. Never execute it to check a definition.

Check exit status and the returned status. On failure, disclose the missing prerequisite or error. For a relevant successful check, use facts.result exactly, including blocked, held, insufficient or inconclusive. An ok status means the graph finished. Cite the deciding trace step when explaining a result. Stop before taking external action.
