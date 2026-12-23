# SkillBench 10 · When to switch models

[Русский отчёт](README.ru.md) · [Frozen protocol](PLAN.md) · [Comparison](comparison.csv) · [Episodes](episodes.csv) · [API](../../V10.md)

**Try Astra Low first for this title matching task.** Against Medium it
won twice, lost once and tied on correctness 61 times after exploration.
That is too little evidence to rank the models. It saved only 243 total
tokens despite a reduction of 221 output tokens.

Adaptive answered 50 correctly for 249,712 tokens. It sent 22 items to
Luna Low, 21 to Astra Low and 21 to Astra Medium. All eight batches split
across two profiles. This doubled calls and added 109,860 input tokens
relative to Medium. A follow-up should choose one profile per batch and
charge for the extra request before splitting it.

## After exploration · 64

| Policy | Joint | Calls | Input | Output | Total | Wins / losses¹ | p¹ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Astra Medium | 51 | 8 | 139,159 | 843 | 140,002 | 0 / 0 | 1.000 |
| Astra Low | 52 | 8 | 139,137 | 622 | 139,759 | 2 / 1 | 1.000 |
| Terra Low | 48 | 8 | 146,063 | 451 | 146,514 | 2 / 5 | 0.250 |
| Luna Low | 42 | 8 | 120,395 | 408 | 120,803 | 4 / 13 | 0.031 |
| Luna → Terra | 44 | 16 | 260,718 | 706 | 261,424 | 3 / 10 | 0.109 |
| Luna → Terra → Astra Medium | 48 | 23 | 375,461 | 1,110 | 376,571 | 3 / 6 | 0.375 |
| Adaptive | 50 | 16 | 249,019 | 693 | 249,712 | 2 / 3 | 1.000 |

## Including exploration · 96

| Policy | Joint | Calls | Input | Output | Total | Wins / losses¹ | p¹ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Astra Medium | 79 | 12 | 209,155 | 1,308 | 210,463 | 0 / 0 | 1.000 |
| Astra Low | 80 | 12 | 209,135 | 909 | 210,044 | 2 / 1 | 1.000 |
| Terra Low | 73 | 12 | 219,511 | 736 | 220,247 | 2 / 8 | 0.031 |
| Luna Low | 68 | 12 | 181,013 | 612 | 181,625 | 6 / 17 | 0.017 |
| Luna → Terra | 68 | 24 | 391,785 | 1,029 | 392,814 | 4 / 15 | 0.028 |
| Luna → Terra → Astra Medium | 74 | 34 | 555,580 | 1,700 | 557,280 | 4 / 9 | 0.125 |
| Adaptive | 75 | 20 | 317,532 | 932 | 318,464 | 2 / 6 | 0.289 |

¹ Paired against Astra Medium. Two-sided exact sign flips of differences
summed within title groups, 16 groups after exploration. Descriptive only,
without multiplicity correction. Shared calls and learning link groups.

Both cascades escalated 29 of 64 to Terra. The short cascade fixed three
initial errors and spoiled five correct answers. The full cascade passed
14 to Astra and ended with eight fixes and three regressions relative to
its own initial Luna responses. Each policy drew fresh completions.

## Scope and reproducibility

96 actual merges in one private repository, three recent and 93 historical.
Excluded IDs and titles of 168 previous cases. Each model saw up to six
shortened paths and four neighboring real titles. Git supplied the answer.
No identical path lists within a group. Four local checks covering source
without tests, contracts, deletions and delivery matched separately parsed
GitHub file inventories on all 96. Joint credit requires the title and all
flags. Every error concerned title selection. This narrow task does not
measure patch quality or general reasoning.

Three chronological waves of 32. Adaptive explored four profiles in wave
one and received only its own verified outcomes after each of the first
two waves. The last 64 form a sequential evaluation with an intervening
update. Only the router saw the word-overlap cue. Reviewers were blind to
other answers and labels.

126 fresh Inference Lab calls used 2,090,937 tokens including host overhead.
Input already includes 34,944 cached tokens. No prices measured. Receipts
verify requested profiles and enforced effort. All served_model fields
were null. Backend identity remains unverified. No external replication.

Run `skillbench v10 benchmarks/v10 --replay` for offline reconstruction of
routing, feedback and scores from anonymized receipts. The private check
`python -m benchmarks.v10.audit --private` also needs R (private receipts
and inventories) and C (source checkout). It verifies request hashes,
chronology, raw responses and both reference sources. See [manifest](manifest.json)
for the frozen revision and file hashes. Public data cannot independently
establish provenance of private inputs.
