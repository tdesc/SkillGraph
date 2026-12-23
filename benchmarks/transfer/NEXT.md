# What to test next

## Cheap checks before an expensive decision

For file-based impact review, [dorny/paths-filter](https://github.com/dorny/paths-filter)
already demonstrates how to route jobs by changed files. Start with one
inventory and compute every cheap predicate. Keep evidence for each match.
Ask the model about the unresolved questions, such as whether the change
affects a downstream caller or whether an inline test covers a changed
contract. Measure downstream defects detected per minute and per token.
A changed path by itself is insufficient evidence of a defect.

## Better controls

[SkillsBench](https://arxiv.org/abs/2602.12670) pairs tasks with deterministic
verification and compares skill conditions. For the next transfer study,
schedule the same solver and the same number of calls for text, fixed
graph and adaptive graph. Randomize opaque IDs and isolate each case in
all arms. Use three matched alternatives after the exact same first miss,
with only the original ranking, the raw count, or the count and checked
label. Keep an independent no-model branch. Freeze a future time window
before seeing its outcomes. Use actual CI failures or confirmed review
findings as labels, with a reviewer blind to arm assignment for disputed
cases. Keep the negative examples.

## Real outcomes and repeated trials

[τ-bench](https://arxiv.org/abs/2406.12045) checks the final environment
state and consistency across repeated attempts. On a disposable checkout,
ask each agent to pick a regression test that fails before a known fix and
passes afterward. Verify both observations with a separate runner on pinned
revisions. Count consistent success over repeated runs, including timeouts.
Report the fraction of changes for which an independent reproducer exists.
Audit the test for coupling to a specific implementation, a failure mode
documented in the [SWE-bench Verified review](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/).

## Preserve the action boundary

[LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
provides checkpoints. On recovery, bind each saved decision to its source
revision, evidence digests, policy version and host reservation. Revalidate
those bindings before dispatch. Test interrupted recovery after dispatch
and before observation. The success criterion is a verified readback of a
single effect. Unknown outcomes require reconciliation. Keep this recovery
test separate from read-only transfer results.
