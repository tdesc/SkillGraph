# Pre-run protocol · SkillBench 6

Does feedback improve a constrained plan on new incidents? Competing explanations
are better semantic guesses, access to a second observation and context learning.
Keep one fresh Sol proposal per incident paired across every arm. Compare Sol text
with interactive observations, a v5 fixed pair, a fixed pair with portable learning,
dynamic without memory, dynamic with portable learning, and dynamic with the optional
Neocortex StratifiedMemoryRouter. Run the latter two in separate histories.
The fixed pair always reads both probes. All arms get at most two of five probes.
Dynamic plans stop on a verified fault and may use a follow-up referral after
a miss. Referrals are evidence from the environment, hidden before the first read.
Score exact skill AND finding on a probed record. Record reads, hits on first read,
redirects, memory decisions, token use and guarded action receipts separately.
A scripted in-memory filing through v5 checks binding, independent evidence,
review and consumer status. A filing denial is independent of diagnostic accuracy.
Text is evaluated for diagnosis only. No operational effects.

Use seed 612221. Each block contains two episodes per installation, shuffled.
Each of five installations has a different frequent fault (60% probability,
otherwise uniform across the other four). In 50% of episodes misses return
a referral, correct with probability 75%, otherwise a distinct wrong probe.
Astra writes new short English tickets in batches of ten without seeing installation,
profile, referrals, solution records or execution. Half are deliberately vague.
Terra blindly diagnoses all five records as a key check, never a training signal.
Gold comes from the test environment. Sol sees a ticket and installation, no records
until a probe. No stored model answers from other studies. Calls may be batched
within phase. Preserve every case including disagreement. Fix tasks and code hashes
before the first Sol request. No outcome-based tuning or dropping episodes.

100 online training cases. Update only on attempted checks after execution.
Freeze each policy. Evaluate 80 fresh tickets from unseen industries on the same
installations and 20 stress cases with the frequent fault rotated by one.
Never feed transfer outcomes back. Primary comparison is portable dynamic versus
cold dynamic on the 80, using paired wins/losses and two-sided exact sign test.
Also show each arm, all 100 held out, stress separately, and first/last 25 training
cases. No claim about arbitrary real traffic, all Core skills or model weight updates.

## Execution details before the solver run

The planner sees the same five short fault definitions in every arm. One rank
and one confidence flag are shared, with no training transcripts in the model
context. The text control diagnoses the first record and, on demand, a second
in fresh calls. Performance credits only a probed finding. Graph arms use the
same Core v4 compiler and v5 filing contract, with every fifth ID denied.
In fixed arms the two probes are committed together before seeing the first result.
The portable rule ranks by (hits + 1)/(tries + 2), with a 0.65 or 0.15 bonus
for a strong or weak first recommendation and 0.05/rank-index for the rest
(index starts at one for the runner-up). The optional router picks the most
similar successful ranking by Euclidean distance within installation and
confidence, falling back to the installation if the stratum has no positives.
Break ties by recency. Verify the optional decoder against an independent
portable calculation. Each policy observes its own results only. The reported
read count measures evidence access, excluding repeated validation of a record
already in memory. Questions are new. The five record templates intentionally
repeat. No claim of transfer to unseen skills or new installations.
