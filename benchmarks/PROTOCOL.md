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
