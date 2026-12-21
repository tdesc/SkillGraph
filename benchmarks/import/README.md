# Single prose import probe

This separate check starts from the [scanner instructions](../../skillgraph/skills/ast-scanner/SKILL.md) without a graph block. Qwen2.5-7B-Instruct-4bit initially inserted unrelated proposal and review steps when offered the whole catalog. That draft passed structural validation. We narrowed the import catalog and validated the operator set before writing a draft.

The second call used the default word-based filter. Its [generated draft](ast-scanner.draft.yaml) routed parsed Python to scan, invalid Python to report, and completed scanning to report. After review we tested it without editing. All five scanner cases passed. Its step budget was four, compared with eight in the hand-authored version. This is one development example and was excluded from the paired benchmark.

To repeat, use a fresh directory, copy only the scanner SKILL.md and cases.yaml into it, then follow the prose import commands in the [README](../../README.md).
