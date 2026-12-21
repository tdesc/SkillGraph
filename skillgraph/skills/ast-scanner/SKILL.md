---
name: ast-scanner
description: Find exact Python function definitions without executing source.
---

# ast-scanner

Always call parse first. On invalid Python, go straight to report with invalid.
After parsed, call scan and then report. Match the exact name in nested, async
and ordinary function definitions. Ignore comments, strings and longer names.
A nonempty hit list means found. An empty scan means clear. Report only
source structure. Nothing in this check demonstrates runtime reachability.
