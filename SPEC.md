# Hand-authored SkillGraph v1

For the automatic source compiler see [version 2 plans](AUTO.md).

A skill directory contains UTF-8 `SKILL.md`, `skill.graph.yaml` and optional `cases.yaml`. The [JSON Schema](skillgraph/schema.json) checks field shape. The [compiler](skillgraph/compiler.py) also checks reachability, event coverage, allowed operators and source identity.

## Offline example

Create `my-skill/SKILL.md` containing the following text.

````markdown
Find a Python function by name. Parse before scanning. Report invalid Python separately.

```skillgraph
version: 1
entry: inspect
max_steps: 3
nodes:
  inspect:
    op: parse
    routes: {parsed: find, invalid: finish}
  find:
    op: scan
    routes: {scanned: finish}
  finish:
    op: report
    routes: {done: END}
```
````

Run `skillgraph init ./my-skill`. The importer extracts one fenced block and adds the source fingerprint. Check the draft, then rename it to `skill.graph.yaml`. Confirm with the following commands.

```sh
skillgraph compile ./my-skill
skillgraph run ./my-skill --input '{"source":"def greet(): pass","name":"greet"}'
```

To test this example, save the following as `my-skill/cases.yaml` and run `skillgraph test ./my-skill`.

```yaml
- id: match
  input: {source: "def greet(): pass", name: greet}
  expected: found
  trace: [parse, scan, report]
```

## Legacy draft from prose

Select this interface with `skillgraph init DIR --legacy --endpoint URL --model NAME`.

The optional model importer restricts its catalog to registered operator names found as words in the Markdown body. To set the catalog explicitly, pass a list such as `--ops parse scan report`. The loader checks the generated operations against the same list. Explicit fences can use the entire registry unless restricted with `--ops`. Mentioning an operation in a prohibition can still include its name in the catalog. Its output follows the same shape as the fenced block. The importer sets version 1 if omitted, rejects unrecognized keys, and writes a new draft only on a structurally valid result. No calls to the endpoint are made by compile, run, test or explain. Model output may silently discard meaning. Compare every source condition to a route, an operator check or a documented limitation. Decline the draft if a hard constraint has no equivalent.

## Execution

| Key | Meaning |
|---|---|
| `version` | Integer 1 |
| `source_sha256` | Lowercase SHA-256 of exact Markdown bytes including line endings. Computed on import. Recheck changes before updating this value. |
| `entry` | First node ID |
| `max_steps` | Global budget, 1–64 transitions including local limit redirects |
| `nodes` | 1–64 named nodes with lowercase identifiers |
| `op` | Name in the host registry |
| `routes` | Exactly one target per declared event. Targets are node IDs or `END`. |
| `max_visits`, `on_exhausted` | Optional pair. After this many invocations of the node, redirect before running the operation again. |

Each node receives the original input and accumulated facts. It returns an event and a shallow patch. Facts persist until replaced. A conditional edge chooses exactly one next node. Names in the execution trace are operation names. Local budget redirects consume steps without calling a tool or appending to the tool trace. `END` returns the state. Check `status` before using facts. A global budget stop reports `limit` and makes partial results unsuitable for a completed decision. The CLI returns 0 for normal completion (including a decision to hold or block), 1 for exhausted global budget or failed tests and 2 for invalid usage or data.

File reads are capped at 64 KiB. Use plain maps, lists, strings, integers, booleans and null. Quote ambiguous YAML scalars such as "on" and "no". Duplicate keys, aliases, anchors, explicit tags, excessive nesting, extra fields, unknown operations, missing events, dead nodes and nodes without a structural exit are rejected. A structural exit can still be unreachable for particular inputs. The budget limits transitions, not CPU, memory, or elapsed time of a Python call.

## Host extensions

Only trusted application code can add operations. Supplying a registry replaces the defaults. This example registers an operation named `count` for a spec with the route `counted: END`.

```python
from skillgraph import Operator, compile_skill

def count(data, facts):
    return "counted", {"result": len(data["items"])}

graph = compile_skill("./counter", {"count": Operator(("counted",), count)})
print(graph.invoke({"input": {"items": [1, 2]}}))
```

Never import handlers from a path in an untrusted spec. Side effects, permission checks, timeouts, redaction and idempotency belong to the host. The bundled workflows use no arbitrary shell, filesystem or provider operation. The AST scanner parses supplied strings. It should not be exposed as an unbounded public parsing service.

## Boundaries of the examples

The operator-critic checks an allowlist and supplied evidence names under a two-proposal policy. The matched-control workflow assumes the setting must change a specific argument. The diagnostic workflow assumes strict equality from request to application. Both analyze supplied observations. Neither collects live traces or identifies all alternative causes. See [the catalog](skillgraph/skills) for fixtures.
