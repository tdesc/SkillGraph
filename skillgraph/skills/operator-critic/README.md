# operator-critic

Review candidate actions against scope and required evidence.

[Instructions](SKILL.md) · [Graph](skill.graph.yaml) · [Test cases](cases.yaml)

Example input

```json
{
  "allowed": [
    "read"
  ],
  "required": [
    "test"
  ],
  "candidates": [
    {
      "action": "read",
      "evidence": [
        "test"
      ]
    }
  ]
}
```

Expected result: `accepted`.
