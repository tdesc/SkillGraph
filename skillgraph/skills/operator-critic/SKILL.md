---
name: operator-critic
description: Review candidate actions against scope and required evidence.
---

# operator-critic

Call propose for the next candidate, then review it. If propose says empty,
report held. If review says block (outside allowed actions), report blocked
immediately. If it says accept (all required evidence present), report accepted.
On revise (missing evidence), call propose again and review the new candidate.
Allow at most two proposals in total. After a second revise, report held.
Always end with report. This checks supplied evidence labels, never executes an action
and cannot authenticate a claim or grant permission.
