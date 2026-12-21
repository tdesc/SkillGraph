---
name: hypothesis-driven-closed-loop
description: Distinguish a changed value in an adapter from a consumer ignoring it.
---

# hypothesis-driven-closed-loop

Start with hypothesize to frame adapter loss and consumer mismatch.
Then call trace to compare requested and delivered values. When delivery is
unknown, report insufficient. When lost, report adapter immediately. Only for
delivered, call probe to check the applied value, then report. Missing applied
evidence means insufficient, a mismatch means consumer, equality means preserved.
Stop at the earliest supported boundary. These are replayed observations under
an exact-value contract, not authorization to change code.
