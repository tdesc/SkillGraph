# ast-scanner

Find exact Python function definitions without executing source.

[Instructions](SKILL.md) · [Graph](skill.graph.yaml) · [Test cases](cases.yaml)

Example input

```json
{
  "source": "def save(): pass",
  "name": "save"
}
```

Expected result: `found`.
