# SkillBench 11 · Does splitting a batch pay?

[Русский отчёт](README.ru.md) · [Protocol](PLAN.md) · [Comparison](comparison.csv) · [Episodes](episodes.csv) · [Results](results.json) · [API](../../V11.md)

**v11 saved 32.6% of Adaptive v10 tokens after calibration.** It solved
54 of 64 against 53, winning two and losing one. Including calibration,
v11 spent 1.3% more and solved 82 of 96 against 78. Fixed Astra Medium
solved 84 of 96 for fewer tokens.

Across the 32 paired calibration decisions Medium neither fixed nor spoiled
a single Low result. Its mean call used 17,516.75 tokens versus 17,518.25
for Low. A 1.5-token difference decided all eight evaluation batches.
v11 went directly to Medium every time, without splitting or escalating.
The gap to standalone Medium shows run-to-run variation. There is no
established quality advantage.

**Scope of the result.** The run demonstrates avoiding repeat calls.
No positive escalation by v11 occurred, so the value of triggering one
remains untested on live inputs. Unit tests cover fixes, regressions,
splits and shared calls. Prefer a fixed profile for this workload.
A future study should test tolerance to small variations in measured costs.

## After exploration · 64

| Policy | Joint | Calls | Input | Output | Total | Wins / losses¹ | p¹ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Astra Medium | 56 | 8 | 139,296 | 777 | 140,073 | 0 / 0 | 1.000 |
| Astra Low | 55 | 8 | 139,312 | 604 | 139,916 | 1 / 2 | 1.000 |
| Terra Low | 49 | 8 | 146,214 | 445 | 146,659 | 0 / 7 | 0.062 |
| Luna Low | 37 | 8 | 120,540 | 408 | 120,948 | 1 / 20 | 0.001 |
| Luna → Terra | 45 | 16 | 262,919 | 750 | 263,669 | 1 / 12 | 0.016 |
| Luna → Terra → Astra Medium | 49 | 24 | 395,465 | 1,238 | 396,703 | 1 / 8 | 0.062 |
| Adaptive v10 | 53 | 12 | 207,074 | 952 | 208,026 | 0 / 3 | 0.250 |
| v11 | 54 | 8 | 139,290 | 820 | 140,110 | 0 / 2 | 0.500 |

## Including exploration · 96

| Policy | Joint | Calls | Input | Output | Total | Wins / losses¹ | p¹ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Astra Medium | 84 | 12 | 209,068 | 1,034 | 210,102 | 0 / 0 | 1.000 |
| Astra Low | 83 | 12 | 209,088 | 849 | 209,937 | 1 / 2 | 1.000 |
| Terra Low | 78 | 12 | 219,446 | 649 | 220,095 | 1 / 7 | 0.156 |
| Luna Low | 57 | 12 | 180,934 | 612 | 181,546 | 1 / 28 | <0.001 |
| Luna → Terra | 72 | 24 | 393,818 | 1,083 | 394,901 | 2 / 14 | 0.016 |
| Luna → Terra → Astra Medium | 75 | 36 | 592,537 | 1,750 | 594,287 | 1 / 10 | 0.016 |
| Adaptive v10 | 78 | 16 | 275,363 | 1,215 | 276,578 | 0 / 6 | 0.031 |
| v11 | 82 | 16 | 278,834 | 1,416 | 280,250 | 0 / 2 | 0.500 |

¹ Paired against Astra Medium. Two-sided sign flips of summed differences
within each title group, 16 groups after exploration. Descriptive only,
without multiplicity correction. Shared calls connect the groups.

## Design

[Protocol](PLAN.md) and router frozen at 49e8174. 96 real merges from one
private project, three since the previous snapshot and 93 archival. Excluded
the IDs and titles of 264 prior cases. Each model matched up to six shortened
paths to one of four real neighboring titles. Git supplied the reference.
Joint credit also requires exact agreement of local checks with separately
parsed GitHub file inventories for source without tests, contract changes,
deletions and delivery.

Fresh Inference Lab requests per arm in shuffled order. Reviewers were blind
to other answers, labels and the host word-overlap cue. Three chronological
waves of 32 items in four batches of eight each. v10 explored one batch per
profile and updated after waves one and two. v11 asked both Low and Medium
on every first-wave item. Low counted for accuracy and both calls counted
toward usage. Its memory stayed frozen for the last 64. This compares
complete policies with different learning schedules. It cannot isolate
the effect of changing one formula.

Totals include input, output and host context. Cached input is counted once.
The trial measures neither pricing nor general engineering ability.
Receipts confirm requested profiles and enforced effort. Served model IDs
were unavailable. Single run without external replication.

Run `skillbench v11 benchmarks/v11 --replay` offline to reconstruct decisions,
feedback and scores. The private check `python -m benchmarks.v11.audit --private`
requires R (receipts and inventories) and C (source checkout). It also checks
request hashes, chronology, responses and both reference sources. See the
[manifest](manifest.json) for the frozen files. Public data alone cannot
authenticate private inputs.
