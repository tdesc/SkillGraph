# Paired protocol v1

Freeze the twenty synthetic cases (five per skill), instructions and expected
traces before inference. Use one pass per arm, seed 42 for case order, greedy
Qwen2.5-7B-Instruct-4bit, up to 20 generated tokens per call, no outcome-based
retries. Both arms use the same local operator functions, task, input, and
answer prompt. The text controller sees the instructions, input, available
tools and prior observations each turn, with up to eight tool requests. It
can repeat or skip steps. Stop on report, invalid tool, unmet prerequisite
or budget. The graph controller executes the reviewed YAML. Neither receives
the expected label or expected trace. Both get a final model call even if
routing failed. Remove the operator result field before showing observations.

Score exact ordered calls with successful termination, exact normalized final
label, and the conjunction separately. Lowercase and strip surrounding whitespace
and backticks. Also count model calls, reported tokens and elapsed seconds
including orchestration. Log every completion. Treat endpoint failures as
incomplete runs. No retries for wrong answers. This measures following these
procedures on known examples, not generalized software development quality.
The graph encodes the intended routes. Exact trace scores are conformance
checks. A different trace can still give a correct answer.

## Replication details

The recorded run used CPython 3.12.9, LangGraph 1.0.1, PyYAML 6.0.4,
jsonschema 4.26.0 and an MLX endpoint reporting
`mlx-community/Qwen2.5-7B-Instruct-4bit`. Text ran as one batch followed
by graph as a second batch. The CLI's `--arm both` interleaves them instead.
Use the separate commands in the README for the published order. No model
revision or provider-side seed was recorded. Each trial starts without
conversation history. The seed affects case ordering only.

Only a completed operator is counted in a trace. A rejected precondition
ends the tool loop. A label can therefore be correct using just the input.
The text arm also receives the list of operator names from the graph and its
global call budget. Per-node limits are in its written instructions. In the
graph arm those limits are enforced before dispatch. The final model sees
the same input and instructions, plus the observations each arm actually
collected. A review event such as `accept` can itself signal the answer.

During the run the YAML serialization of repeated fixtures was expanded to
remove anchors. Parsed input and expected data were checked for equality.
Input checks were hardened for malformed permissions and typed JSON values.
Replay rebuilds all calls from the published code, including the actual trace
and the exact prompts for both arms. Changes that affect any recorded prompt,
observation or scored decision fail replay.
