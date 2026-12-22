# SkillBench 7 · protocol before inference

Hypothesis: with only two reads per incident, a controller that detects a change,
discounts stale feedback and competes with the current semantic proposal can
outperform cumulative online memory after a change. Alternatives include
ordinary online adaptation, a preference for the model, or a costly increase in
false alarms. Test all eight on/off combinations of D (drift response), F
(forgetting), and S (expert selection). Include the actual portable v6 online
policy, frozen v6, cold dynamic and interactive text. The all-off cell must
agree with v6 online. Only attempted probes provide binary feedback. Use a
separate trajectory per arm, no ground truth or phase signal in the planner,
router or updates. Identical semantic proposals and evidence per case across
arms. Independent author and blind key checks before any solver calls. Freeze
their outputs and the code before solver inference. Never tune on test outcomes.

12 installations × 30 fresh tickets. Each has one dominant failure with 80%
probability, otherwise uniform across the other four. Rounds 1–10 warm up.
At round 11 eight installations rotate their dominant failure. The other four
are stable controls. At round 21 four return to the original and four keep the
new distribution. No reset signal to the player. Freeze separate copies of
v6 and full v7 after round 10 for additional transfer controls. Shuffle tickets
across phases for inference. Score in time order. Seed 712221. Different
industries from v6. Keep all records and check new ticket uniqueness. A miss
may give a fallible referral, independent of policy. The sandbox has exactly
one positive probe. Only a matching label on inspected evidence counts.
Host filing authorization and confirmation are scored separately.

Primary endpoint: exact diagnoses on rounds 11–20 at the eight shifted sites
(80 tasks), full vs v6 online. Two-sided sign-flip test over eight paired site
totals. Other contrasts descriptive. Show first hits and total evidence reads,
the four stable controls over rounds 11–30, returns and persistent shifts over
rounds 21–30, and all 240 post-warmup cases. Report alert coverage within ten
rounds of each true switch, first alert delay (one-based), false alerts on
stable controls and during warmup, and time to two consecutive correct first
probes after a change (include unrecovered sites). Also report marginal D/F/S
effects over the other switches. No evidence of general benefit from a single
stream. Evaluate a separate-process memory handoff with a reset control.

## Frozen rules

D establishes an anchor with at least 2.5 effective observed hits and a
smoothed hit rate of at least 0.58. After three net contradictions (−2 on
confirmation, floor zero) demote long memory for two completed updates. No
alert can affect the decision that produced it. F discounts long counts and
expert reliability to 93% on each update, or 12% on a detected change. S
selects among semantic, long and fast recommendations by observed success,
with a 0.35 semantic bonus for high confidence. Fast memory retains 55%
per step independently of F. A strategy receives evidence only if its
recommended probe was actually executed. These are selection-biased scores.
The frozen policies learn through round 10 only. Every fifth episode lacks
filing permission, independent of diagnosis. All graph paths share v5.
Rank parsing permits internal ASCII spaces as in the v6 publication.
No Neocortex is required. The model routes are Astra for tickets, Terra
for blind checking and Sol for semantic ranking and interactive text.

Pre-solver uniqueness check: the first author pass repeated one greenhouse
ticket (j080 and j082). Re-requested wording for the later ID only, same
environment and ambiguity, before freezing tickets. Both call receipts count.
