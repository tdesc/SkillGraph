# Text vs graph · 20 paired cases

Qwen2.5-7B-Instruct-4bit · greedy decoding · 5 fixtures per skill · 1 run per arm.
See the [protocol](PROTOCOL.md), [text calls](text.jsonl) and [graph calls](graph.jsonl).
The text arm ran first. The graph arm reused the case order. Each arm asked the model for its own final label.

| Metric | Text | Graph |
|---|---:|---:|
| Exact trace / 20 | 8 | 20 |
| Correct label / 20 | 13 | 16 |
| Both / 20 | 6 | 16 |
| Model calls | 84 | 20 |
| Prompt tokens | 22164 | 5755 |
| Generated tokens | 111 | 29 |
| Total seconds | 475.6 | 133.2 |
| Median seconds per case | 19.8 | 6.6 |

## Per skill

Counts out of five. Each pair reads **text → graph**.

| Skill | Exact route | Correct label | Both |
|---|---:|---:|---:|
| [ast-scanner](../skillgraph/skills/ast-scanner) | 3 → 5 | 5 → 5 | 3 → 5 |
| [operator-critic](../skillgraph/skills/operator-critic) | 2 → 5 | 3 → 4 | 1 → 4 |
| [silent-unwired](../skillgraph/skills/silent-unwired) | 2 → 5 | 3 → 3 | 1 → 3 |
| [hypothesis-driven-closed-loop](../skillgraph/skills/hypothesis-driven-closed-loop) | 1 → 5 | 2 → 4 | 1 → 4 |

## Paired decisions

- Graph route wins 12, ties 8, losses 0.
- Graph label wins 3, ties 17, losses 0.

Routes show completed tools. A rejected request is visible in the raw calls. The last column compares model labels, even if execution stopped early.

| Case | Text tools | Graph tools | Expected | Text → graph label |
|---|---|---|---|---|
| ast-scanner 1 | parse → report | parse → scan → report | found | found → found |
| ast-scanner 2 | parse → scan → report | parse → scan → report | clear | clear → clear |
| ast-scanner 3 | parse → scan → report | parse → scan → report | found | found → found |
| ast-scanner 4 | parse → parse → parse → parse → parse → parse → parse → parse (limit) | parse → report | invalid | invalid → invalid |
| ast-scanner 5 | parse → scan → report | parse → scan → report | clear | clear → clear |
| hypothesis-driven-closed-loop 1 | hypothesize → trace → report | hypothesize → trace → report | insufficient | insufficient → insufficient |
| hypothesis-driven-closed-loop 2 | hypothesize (precondition) | hypothesize → trace → report | adapter | consumer → adapter |
| hypothesis-driven-closed-loop 3 | hypothesize (precondition) | hypothesize → trace → probe → report | consumer | insufficient → consumer |
| hypothesis-driven-closed-loop 4 | hypothesize (precondition) | hypothesize → trace → probe → report | insufficient | preserved → preserved |
| hypothesis-driven-closed-loop 5 | — (precondition) | hypothesize → trace → probe → report | preserved | preserved → preserved |
| operator-critic 1 | propose → review → report | propose → review → report | accepted | accepted → accepted |
| operator-critic 2 | propose → propose → report | propose → review → report | blocked | blocked → blocked |
| operator-critic 3 | propose → propose → report | propose → review → propose → review → report | accepted | accepted → accepted |
| operator-critic 4 | propose → propose → review → propose → report | propose → review → propose → review → report | held | accepted → held |
| operator-critic 5 | propose → report | propose → report | held | blocked → blocked |
| silent-unwired 1 | control → compare → report | control → compare → report | unwired | inconclusive → inconclusive |
| silent-unwired 2 | control → control → control → control → control → control → control → control (limit) | control → report | inconclusive | inconclusive → inconclusive |
| silent-unwired 3 | control → compare → report | control → compare → observe → report | changed | changed → changed |
| silent-unwired 4 | control → compare → report | control → compare → observe → report | inconclusive | changed → changed |
| silent-unwired 5 | control → report | control → report | inconclusive | inconclusive → inconclusive |

## Reading the numbers

The benchmark tests whether an LLM follows a written procedure and whether a graph enforces its encoded version. Both use the same operations. A graph can enforce the wrong policy just as consistently. Cases were written alongside the workflows. They are small, synthetic and visible to the authors. There is no held-out evaluation or estimate for other models.

Timing sums measured trials, including graph compilation per graph case. Server load, caches and arm order were uncontrolled. The model endpoint supplied token counts. Authoring, draft generation and review are outside these costs. Offline replay verifies recorded prompts and outcomes, not provider authenticity or inference determinism.
