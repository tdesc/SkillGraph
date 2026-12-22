# SkillBench · When evidence is incomplete

[Русский отчёт](README.ru.md) · [Decision policy](../../ADAPTIVE.md#evidence-limits)

The adaptive mode recovered five missing decisions on 24 shared cases across four requested profiles. Every recovery was an explicit abstention on an empty prediction map. The experiment provides little evidence for choosing a model by historical accuracy.

### Same 24 inputs on both versions

| Adaptive with history | Luna | Terra | Astra | Sol | Decisions | Joint | Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| PR #8 | 21 | 22 | 22 | 22 | 87/96 | 87/96 | 224,983 |
| Current | 23 | 23 | 23 | 23 | 92/96 | 92/96 | 226,252 |

The five wins, 91 ties and zero losses come from two records. In §q20§ the old graph failed on Luna. In §q25§ the requested interpretation put every profile on the failed graph path. A separate set of eight explicit wiring records is outside the old schema. Excluding them keeps the version comparison paired.

### All 32 inputs on the current version

| Mode | Luna | Terra | Astra | Sol | Decisions | Interpretation | Joint | Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T · text | 30 | 31 | 31 | 31 | 123/128 | 60/64 | 123/128 | 305,273 |
| G · local graph | — | — | — | — | 31/32 | — | — | 0 |
| H · hybrid | 31 | 31 | 31 | 31 | 124/128 | 60/64 | 124/128 | 304,666 |
| U · adaptive without history | 31 | 31 | 31 | 31 | 124/128 | 60/64 | 124/128 | 297,995 |
| A · adaptive with history | 31 | 31 | 31 | 31 | 124/128 | 60/64 | 124/128 | 301,978 |

A won twice against T, tied 125 times and lost once. The single loss came from the disputed browser control §q35§. The author required evidence of actionability. The blind checker found a unique visible target. Keeping only the 31 agreed inputs gives 124/124 for A, U and H, 31/31 locally and 122/124 for T. This targeted sample cannot establish a general advantage. A and U agreed on every decision. U sent 92 items to generation versus 113 for A. Each still used 16 calls because of batching.

The 76 measured requests used 1,434,895 tokens. Nine preparation calls used another 174,820. Combined usage was 1,609,715 tokens. The requested profiles were §gpt-6-luna§, §gpt-6.1-terra§, §gpt-6.3-astra§ and §gpt-6.2-sol§.

## Method

The [freeze commit](https://github.com/tdesc/SkillGraph/commit/a3f31b480aa64a0f1e1651ae52a78f6ec607a639) precedes the measured calls. It contains the [plan](plan.json), [batch runner](batch.py), [inputs](tasks.json), [author key](key.json), [blind check](blind.json), [aggregate prior](prior.json) and [hashes](freeze.json). The baseline is [PR #8](https://github.com/tdesc/SkillGraph/commit/030c6e6bbcb6b4f135d0e8ea398ed593b7ee8b86).

Each group has four decision questions and four that also request an interpretation from three options. One group uses the original wiring contract, one explicitly marks contrast and observation availability, one tests hypotheses, and one checks browser controls. The eight explicit wiring records are ineligible on the baseline. Its score and paired comparison use only the other 24 tasks. The baseline uses the same profile aggregates as A. The local graph ran once per task. Paired comparisons replicate that deterministic decision across the four profiles.

Separate author calls saw the written contract, schema and vocabulary without implementation or example commands. One repeated input (empty predictions with no observation) was replaced before scoring by a new case with a distinct observation. A different requested profile checked each group blind. The primary key remains the author’s. The agreement subset requires matching labels, matching requested interpretations and a clear verdict from the second reader. These are isolated contexts within the same model pool. There was no external expert adjudication.

The host supplied a single eligible step and the explanation bit. The selector's ability to discover a skill is outside scope. T and H use isolated copies of the delivery function with a fixed policy. H requests the hybrid path even for label-only decisions. U uses no historical preference. A and B use v4 history. The host captures prompts at the generation boundary, deduplicates procedure text within the batch, and continues each item only with its own fresh response. One batch contains up to eight items from one profile, group and arm. Jobs were shuffled with seed 391 and ran two at a time through Inference Lab at low effort. The provider reported requested profiles only. No previous completions were used to predict answers.

The primary metric is exact decision agreement. A graph label takes precedence over prose. A missing result is incorrect, including on an unsupported item. Explicit §unsupported§ is correct only when called for by the key. Joint accuracy also requires the requested option. The graph alone does not choose interpretations. Token totals include the launch context and use input plus output, counting cached input once. Differences in call counts, batch density and warm caches matter. The tasks are clustered by procedure and repeated across profiles. Treat all comparisons as descriptive.

## Recount without a model

From the repository root with SkillGraph installed, run the following.

§§§sh
python -m benchmarks.applicability.report
skillbench tokens benchmarks/applicability/calls.jsonl
§§§

For an optional full reconstruction, run from this study's revision. Put the parent checkout in a directory called §base§ under a separate import root. These commands use the already fetched commit and create a disposable detached worktree.

§§§sh
root=$(mktemp -d)
git worktree add --detach "$root/base" 030c6e6bbcb6b4f135d0e8ea398ed593b7ee8b86
PYTHONPATH="$root" python -m benchmarks.applicability.report --reconstruct
git worktree remove "$root/base"
§§§

Reconstruction verifies prompt digests and reproduces all rows using stored outputs for audit only. [Author packets](authoring.json) · [Preparation receipts](preparation.jsonl) · [Measured receipts](calls.jsonl) · [Predictions](predictions.json) · [Totals](results.json)
