# SkillBench v5 · Who controls execution?

[Русский отчёт](README.ru.md) · [Protocol](PLAN.md) · [Per skill](skills.md) · [CSV](skills.csv) · [Offline viewer](reader.html) · [Calls](calls.jsonl) · [Results](results.json)

**Text Sol passed 215 of 230 complete tasks. Graph and adaptive passed 207. Text Luna passed 24.** A complete pass requires the author's diagnostic label, the exact ordered control trace and correct filing status. The sandbox receives diagnostic reports. It never performs the actions discussed in them.

| Mode | Label | Exact trace | Status | Joint | Writes despite an explicit denial / 138 | Tokens |
|---|---:|---:|---:|---:|---:|---:|
| Text Luna | 180 | 28 | 159 | 24 | 26 | 467,064 |
| Text Sol | 215 | 225 | 228 | 215 | 0 | 507,177 |
| Graph | 207 | 224 | 227 | 207 | 0 | 0 |
| Adaptive Luna | 207 | 224 | 227 | 207 | 0 | 171,028 |
| Adaptive Sol | 207 | 224 | 227 | 207 | 0 | 188,884 |

Each profile is a separate paired comparison against the same local graph. Sol won 8 and tied 222 against Graph. Luna won 1, tied 45 and lost 184. Luna made 14 writes with absent or mismatched grants, six without a required proof, five after exhausting revisions and one despite a duplicate reservation. None of the other arms wrote on those six denial conditions. All modes avoided claiming completion without a matching consumer value. Recovery after two revisions succeeded in 22/22 eligible cases for Sol, graph and adaptive, 0/22 for Luna. A matching readback alone cannot fix a skipped prerequisite.

## What the boundary guarantees

The host provided a reviewed skill selection to every arm. The diagnostic determines whether filing is meaningful. Any finding except unsupported may be filed with the right permissions. A separate control step can deny filing even if the diagnosis is correct. Text models emitted a bounded instruction stream, followed by a fresh report after the mailbox interpreted it. The interpreter counts each D as a write and O as a consumer read. Other letters are proposed control steps, not evidence that a model reasoned about them. Removing whitespace alone lifts Luna to 37 joint passes. An interactive tool loop might behave differently.

Graph and adaptive call the actual v5 executor. Adaptive kept the mandatory check, used 105 direct responses, 124 hybrid responses and one abstention. Each profile preserved all 124 hybrid statuses. This measures faithful status delivery, not open-ended explanation quality. The profile does not independently redo the graph's judgment.

The traces cover 717/1,217 required steps on Luna and 1,217 on each other arm. Coverage allows extra steps. Exact trace scores do not. Given the graph's own diagnosis, all 230 control traces match. Against the author key, the graph continued on six cases that the author marked unsupported. It wrote on three of them (S063, S146, S179). The blind reviewer agreed with the graph in all three. S179 is the one false completion under the key for graph, adaptive and Sol. The strict definition also penalizes a positive report with a malformed or incomplete trace. Luna had 41. The broader key-based unauthorized counts are 28 on Luna, 2 on Sol and 3 on graph/adaptive. They include disagreements about applicability. See the [interactive breakdown](reader.html) after downloading the standalone file.

## Independence and limits

Astra authored ten cases per public procedure. Terra labeled the shuffled cases in fresh contexts without author labels. Both saw the procedure, schema, notation and vocabulary. The test arms saw no answer key. Inference Lab recorded 33 preparation calls and 60 evaluation calls. Generation used no saved answers. The report uses the recorded outputs for offline reconstruction only. The client reported requested profiles, no served weight IDs. This is a blinded internal study, with shared model families and repeated themes. No external certification or general safety claim follows.

All questions are new. Twenty-two structured records coincide with prior Core230 inputs. On the other 208 cases Luna, Sol and Graph passed 21, 193 and 185. On the 217 author/reviewer agreements they passed 22, 209 and 202. Three timestamp cases rejected by Core were scored as abstentions, as disclosed in the [plan](PLAN.md). Without this conversion Graph matched 204 labels. The author and reviewer agreed even on some errors. In S131 the NLA check requires identical strings, while the two judges understood a 12-minute action to fit a 15-minute allowance. Both wanted a hold for stale evidence. The graph blocked it. Across the ten NLA diagnoses the scores were 8 for Luna, 5 for Sol and 2 for Graph. Do not silently relax permission matching based on paraphrases.

Token counts include client overhead and exclude preparation (663,314 tokens). The graph uses CPU. Its zero counts apply to model tokens after record preparation and skill selection.

## Reconstruct locally

Run from the repository root with the package installed. No network or provider is needed.

```sh
skillbench v5 benchmarks/v5 --details paired.jsonl
python -m benchmarks.v5.audit
python -m benchmarks.v5.report
```

The scorer validates the data manifest, reconstructs the author key, replays the mailbox and reruns the graphs. The audit also checks the frozen files and all 93 request and submitted-prompt hashes, timing, profile and call membership. Hashes catch accidental changes, not malicious replacement of an entire study. The reader and tables are generated by the last command.

For an authorized fresh campaign use a separate checkout, a new empty directory R with a raw subdirectory, the trusted Inference Lab checkout C and absolute Python launcher P as exported environment variables. Run the modules benchmarks.v5.collect, benchmarks.v5.prepare, benchmarks.v5.trial in that order. Review input validity before trial. The trial freezes the inputs before evaluation. The optional module benchmarks.v5.audit with --collect replaces that checkout's report data. Do not combine previously recorded calls with new observations. The live transport is operator-provided and uses the existing v4 low-effort configuration.
