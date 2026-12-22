# SkillBench 6 · Can an agent learn where to look?

[Русский отчёт](README.ru.md) · [Design](PLAN.md) · [Downloadable reader in Russian](reader.html) · [Execution API](../../V6.md)

We tested 100 online incidents and froze memory for another 100. SkillBench
scores an exact finding on an inspected record. There are five possible
faults and at most two evidence reads. The fixed baseline commits two Core
checks up front. All graph arms use v5 for a separate, optional sandbox filing.
The text arm only diagnoses. The first six rows share the same fresh Sol ranking
for each ticket, including the text control.

| Arm | Online /100 | New industries /80 | Shift /20 | Held out /100 | Held-out reads |
|---|---:|---:|---:|---:|---:|
| Interactive text | 78 | 66 | 17 | 83 | 140 |
| Fixed graph | 64 | 56 | 16 | 72 | 200 |
| Fixed with portable memory | 84 | 69 | 16 | 85 | 200 |
| Dynamic without memory | 78 | 66 | 17 | 83 | 140 |
| Dynamic with portable memory | 88 | 69 | 17 | 86 | 133 |
| Dynamic with Neocortex | 90 | 68 | 16 | 84 | 148 |
| Local word overlap | 68 | 59 | 13 | 72 | 164 |
| Local word overlap with memory | 77 | 66 | 13 | 79 | 144 |

**Primary comparison.** On the 80 new industry tickets portable feedback
won four times against the dynamic control, lost once and tied 75 times
(two-sided exact sign test p = 0.375). This is weak evidence of a gain.
The dynamic control beat fixed planning 11 to 1 with 68 ties. Dynamic
plans have access to fallible referrals revealed by a miss. This comparison
includes the value of those additional signals. Fixed with memory matched
portable accuracy on the 80, using 160 reads versus 103. After the fault
distribution changed, first hits dropped from 14/20 without memory to
10/20 with portable memory and 3/20 with the neighbor decoder. No graph
arm violated the sandbox filing rules. The two local rows are supplementary
model-free runs on the same tickets.

## Evidence and scope

The [environment](../../skillgraph/incidents.py) samples a single fault in each
incident. Five record templates repeat across tickets. Astra authored the
questions and Terra blindly checked the full records against the environment
(200/200). The solver sees records only after choosing a probe. No key or blind
review enters learning. Only ticket wording and industries are new at transfer.
The five installations stay the same. The same seed, repeated installations
and batches of ten limit generalization. This is an internal role-separated
experiment. No external certification or general all-skill result is implied.

[100 live calls](calls.jsonl) used 1,869,987 reported tokens including overhead.
Preparation used 709,371, shared Sol planning 387,928, and interactive text
diagnosis an additional 772,688. Actual served model IDs were unavailable.
No earlier model completions were used for generation. The [adapter](adapter.py)
executed the optional host Neocortex StratifiedMemoryRouter on 195 queries,
including five fallback calls. Five cold starts used the original plan.
[Decoder receipts](router.json) bind its source digest, decisions, action
digest and memory snapshot. The audit reproduces choices with a small independent
distance calculation. Only this local decoder was tested.

**Parser amendment.** The original [freeze](freeze.json) predates the solver.
Three rankings contained internal ASCII spaces (k048, k106, k184). We stripped
spaces only when decoding permutations, retained all raw responses and verified
the original source hash by reversing that one line. No change to incoming
model requests, reward or environment. Counting those rows as wrong with
histories held fixed would give 85 and 83 held-out hits for portable and
Neocortex respectively. See [manifest](manifest.json).

## Reproduce from a checkout

```sh
python -m pip install .
skillbench v6 benchmarks/v6 --details paired.jsonl
python -m benchmarks.v6.audit
python -m benchmarks.v6.offline
python -m benchmarks.v6.reader paired.jsonl
```

Choose a fresh details filename. The first command after installation replays
the recorded inference through 1,200 paired executions. The audit checks
frozen packets, chronology, hashes and adapter parity. The offline command
reruns 400 model-free executions. No private package or network is needed for
these checks. File hashes detect drift relative to this commit, not independent
attestation. The live collection scripts require a compatible Inference Lab
host and optional Neocortex package. With a new empty run directory in R
containing a raw subdirectory, the absolute host checkout in C and its Python
launcher in P, run the modules prepare, trial, adapter and publish under
benchmarks.v6 in that order. Keep the host importable for the adapter only.
Use a separate checkout for a new study because publish writes the dataset.
The included audit of historical parser versions applies to the published run.
