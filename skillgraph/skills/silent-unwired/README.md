# silent-unwired

Locate a setting that fails to change its intended provider argument.

[Instructions](SKILL.md) · [Graph](skill.graph.yaml) · [Test cases](cases.yaml)

Example input

```json
{
  "a": {
    "context": "x",
    "setting": "a",
    "argument": "a",
    "effect": "1"
  },
  "b": {
    "context": "x",
    "setting": "b",
    "argument": "a",
    "effect": "1"
  }
}
```

Expected result: `unwired`.
