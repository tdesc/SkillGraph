# Acceptance · receipt consistency

The question is whether a receiver has the requested file at the referenced
revision. It does not measure CI success, human approval or deployment.

[Acquisition plan](PLAN.md) · [Anonymized records](study.json) · [Replay](score.py)

| Mode | False ready / 72 | Valid held / 24 | Holds | Model tokens |
|---|---:|---:|---:|---:|
| Script with matching rules | 0 | 0 | 72 | 0 |
| Astra Medium + textual NLA rule | 0 | 0 | 72 | 137,822 |
| Graph | 0 | 0 | 72 | 0 |
| Graph + independent Medium veto | 0 | 0 | 72 | 137,826 |

A digest-only script missed all 24 wrong revisions. We added the
matched-rule script after observing that omission. All four policies tied.
This run gives no evidence that a graph reduces false readiness over a
script with the same checks. Holds are potential follow-ups. No human
review time was measured.

## Method and limitations

For each of 24 historical Colony merges with a modified file, compare the
first eligible GitHub file blob ID with the merged Git tree. Selection
requires matching IDs and a different parent blob. No naturally failed
deliveries were sampled. Each positive has three injected negatives
(predecessor blob, absent readback, unrelated review revision). The
review field models a revision binding, not a real reviewer signature.
Delivery is assumed. The two file readers share Git provenance.
Opaque 16-hex aliases preserve equality only for the experiment.

The two model arms used separate fresh requests, 12 shuffled cases per
call, eight calls each. The model received an explicit short NLA rule,
not the full private skill. No control labels or other answers were
shown. The provider confirmed requested effort but returned no served
model ID. Hybrid accepts only when both the model and graph agree.
The cases share source changes and the checks are simple. This is an
internal paired experiment, not external replication.

Run `python -m benchmarks.acceptance.score` from the checkout.
The private acquisition script requires an authorized repository, GitHub
access, Inference Lab and a new private R/raw directory. Replay uses none
of those. The public data cannot authenticate private observations.
