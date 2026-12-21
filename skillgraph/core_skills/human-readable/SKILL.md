---
name: human-readable
description: "Rewrite prose for a specific reader while preserving quantities, uncertainty, commitments and attribution."
---

# Make the reader's decision easier

1. Identify the reader, what they need to understand or decide, and which details must survive verbatim. Keep the author's level of certainty and responsibility.
2. Lead with the consequential fact or request. Give the actor a concrete verb. Replace abstract process descriptions with what happened and why it matters to this reader.
3. Compare the revision against the original sentence by sentence. Preserve negations, units, dates and conditions. Check whether a shorter version silently turned a possibility into a promise.
4. Read it aloud. Return the revised copy in the requested voice. Flag ambiguous facts separately instead of resolving them by invention.

## Check recorded observations

Local check: core/human-readable

Supply literal phrases to preserve. Exact substring matches only flag omissions. They cannot establish readability, numeric equivalence or unchanged meaning.

Use the bundled name below with observed data as one JSON argument. When running this folder by path instead, add `--operation core/human-readable`. Never invent a missing observation.

```sh
skillgraph run core/human-readable --input '{"before":"We may ship 12 units.","after":"We ship 12 units.","preserve":["may","12 units"]}'
```

Expect `lost_detail` in `facts.result`. Check the status and cite the deciding observation. See [cases.yaml](cases.yaml) for contrasting examples. Without the CLI, apply the steps directly and identify any unverified claims.
