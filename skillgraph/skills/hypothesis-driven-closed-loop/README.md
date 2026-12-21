# hypothesis-driven-closed-loop

Distinguish a changed value in an adapter from a consumer ignoring it.

[Instructions](SKILL.md) · [Graph](skill.graph.yaml) · [Test cases](cases.yaml)

Example input

```json
{
  "requested": "fast"
}
```

Expected result: `insufficient`.
