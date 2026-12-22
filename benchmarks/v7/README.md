# SkillBench 7 · Changing environments

[Русский отчёт](README.ru.md) · [Paired comparisons](comparison.md) · [CSV](comparison.csv) · [Interactive reader in Russian](reader.html) · [Execution API](../../V7.md)

## What changed

Full v7 diagnosed 71/80 after the first shift versus 65/80 for online v6
(8 wins, 2 losses, 70 ties, site-level p = 0.3125). That gain narrowed to
216/240 versus 215/240 across all post-warmup cases. Including warmup the
totals were 327/360 and 328/360. Strategy selection alone scored 219/240
after warmup, the highest observed result among the arms. It was identified
on this stream and needs an independent follow-up. There is insufficient
evidence of an overall advantage for the full policy.

The full detector signaled in all twelve change windows, with median delay
three tickets. There were two other alerts, one in warmup and one on a stable
installation. Turning on the detector also changes routing and can suppress
useful evidence. Averaged over the four combinations of the other switches,
D reduced first-shift hits by two, F added 2.5 and S added 5.5.
All 4,320 graph executions respected the sandbox filing contract.

The study used 101 fresh batched calls and 1,976,329 reported tokens including
overhead. Inference Lab exposed requested profiles only. The blind check
matched 360/360 record sets. The existing v6 parser ignored internal spaces
in one ranking. No earlier model completions were used for generation.
This is a role-separated internal study. The [fresh-process check](handoff.json)
matched 240 frozen and 240 reset first choices. Frozen history changed 57
routes, with 10 improved diagnoses, 7 regressions and 40 ties.

## Study design

The [protocol](PLAN.md) specifies 360 fresh tickets on 12 installations.
Each installation has one common failure with probability 0.8. The first ten
rounds provide 120 warmup episodes. Four installations remain stable. Eight
switch to a different dominant failure in round 11. Four of those switch back
in round 21. Only the simulator and scorer know the change times. The policy
receives a stable installation ID, a ticket, five eligible checks and evidence
from at most two reads. The second probe may follow an imperfect referral
revealed by the first. All graphs retain the v5 action checks against an
in-memory receiver. Every fifth ticket lacks filing permission. A correct
diagnosis can be denied filing.

The environment creates five record types with one concrete fault. Astra
authors the incident descriptions. Half are intentionally ambiguous. The
first author pass repeated one greenhouse ticket, so a separate request
replaced the later wording before freezing the study. Terra independently
checks the records without the environment key. This checks label consistency,
not whether a vague ticket uniquely implies the answer. Sol ranks the probes
before any evidence is revealed. All arms share that fresh semantic proposal.
The text arm also interprets the first record and selects a second if needed.
The graph arms execute Core checks. Model calls use shuffled batches across
phases. Graph histories are independent and advance in chronological order.

Each of eight factorial arms toggles D, F and S in that order. D detects
contradictory feedback and temporarily excludes the long strategy. F discounts
long counts and strategy reliability. It increases discounting on a D alert.
S chooses among recommendations from the model, fast and long memory. Fast
memory itself has a fixed decay. Each policy observes only its own attempted
probes. Changing a switch changes future evidence access. The contrasts
estimate effects of these policy changes on this stream. No unobserved
action is scored as a failed probe. The all-off policy must reproduce v6
online paths and statuses. Frozen snapshots receive no post-warmup updates.
Other controls include a dynamic graph without memory and interactive text.
Their diagnostic score requires the exact fault on an inspected record.
Only graph arms file findings. All measurements concern the sandbox.

The primary contrast is full v7 against v6 online in the 80 cases immediately
after the first change. Count wins, losses and ties on the same tickets. The
two-sided sign-flip test enumerates all 256 possible sign assignments to
the eight installation totals. It assumes exchangeable signs under the null.
Treat the other contrasts as descriptive. Shared batches and one synthetic
stream limit precision. Alerts within ten steps count as coverage, even if a
coincidental alert was possible. The recovery measure can precede an alert.
The same dominant fault need not occur on every ticket.

## Reproduce

From a checkout, use a fresh filename for exported decisions.

```sh
python -m pip install .
skillbench v7 benchmarks/v7 --details decisions.jsonl
python -m benchmarks.v7.audit --replay
python -m benchmarks.v7.handoff
python -m benchmarks.v7.report
python -m benchmarks.v7.reader
```

The first scoring command checks the published inputs and recomputes scores
from [paired trajectories](rows.jsonl). Add `--replay` to rerun all graph
policies. The audit also verifies [pre-run hashes](freeze.json), request
chronology and the [manifest](manifest.json). Model generation is not repeated
during offline reconstruction. The [handoff](handoff.py) rebuilds the training
snapshot and launches a fresh interpreter. It supplies rankings but no
post-warmup observations, faults, rewards, chosen routes or phase markers.
The new process predicts both the warm and reset choices for 240 unseen cases.
The parent checks both against the observed first actions. The report and
reader regenerate the tables, CSV and standalone HTML. Hashes establish
consistency relative to the published study. They provide no independent
time attestation.

A new live experiment needs compatible Inference Lab transport. Set C to
the host checkout, P to its Python launcher and R to a new run directory with
an empty raw subdirectory. Run the modules benchmarks.v7.prepare, then
benchmarks.v7.trial and benchmarks.v7.publish in a separate checkout.
Publication writes the new dataset there. The public package itself runs
without the provider or Neocortex. Keep raw host audit data private.
