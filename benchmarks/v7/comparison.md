# 360 tickets across 12 installations

Exact diagnoses on inspected records. Reads and first hits cover the 240 post-warmup tickets. The three switches represent drift response (D), discounting (F) and strategy selection (S).

| Policy | Warm /120 | Shift /80 | Stable /80 | Persistent /40 | Return /40 | Post /240 | First /240 | Reads |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Sol text | 100 | 61 | 67 | 32 | 34 | 194 | 143 | 337 |
| Graph without memory | 101 | 60 | 65 | 32 | 34 | 191 | 143 | 337 |
| v6 frozen | 113 | 61 | 75 | 31 | 37 | 204 | 165 | 315 |
| v6 online | 113 | 65 | 75 | 39 | 36 | 215 | 188 | 292 |
| v7 frozen | 111 | 61 | 66 | 31 | 36 | 194 | 146 | 334 |
| v7 000 off | 113 | 65 | 75 | 39 | 36 | 215 | 188 | 292 |
| v7 001 S | 112 | 71 | 75 | 39 | 34 | 219 | 190 | 290 |
| v7 010 F | 113 | 69 | 75 | 39 | 35 | 218 | 192 | 288 |
| v7 011 FS | 111 | 72 | 73 | 39 | 34 | 218 | 188 | 292 |
| v7 100 D | 113 | 62 | 75 | 36 | 37 | 210 | 180 | 300 |
| v7 101 DS | 112 | 70 | 75 | 39 | 34 | 218 | 189 | 291 |
| v7 110 DF | 113 | 66 | 75 | 39 | 32 | 212 | 188 | 292 |
| v7 111 DFS | 111 | 71 | 73 | 39 | 33 | 216 | 189 | 291 |

## Alert and recovery windows

Each shift and each return starts one ten-round window. Delay is the one-based index of the first alert. Recovery is the second of two consecutive first-probe hits. Medians use observed events only.

| Policy | Detected /12 | Median delay | Warm alerts | Stable alerts | Recovered /12 | Median recovery |
|---|---:|---:|---:|---:|---:|---:|
| Sol text | 0 | — | 0 | 0 | 11 | 3 |
| Graph without memory | 0 | — | 0 | 0 | 11 | 3 |
| v6 frozen | 0 | — | 0 | 0 | 11 | 3 |
| v6 online | 0 | — | 0 | 0 | 10 | 3.5 |
| v7 frozen | 0 | — | 1 | 0 | 11 | 4 |
| v7 000 off | 0 | — | 0 | 0 | 10 | 3.5 |
| v7 001 S | 0 | — | 0 | 0 | 11 | 4 |
| v7 010 F | 0 | — | 0 | 0 | 12 | 5.5 |
| v7 011 FS | 0 | — | 0 | 0 | 11 | 4 |
| v7 100 D | 9 | 3 | 0 | 1 | 10 | 3.5 |
| v7 101 DS | 9 | 3 | 1 | 1 | 11 | 4 |
| v7 110 DF | 12 | 3.0 | 0 | 1 | 12 | 5.0 |
| v7 111 DFS | 12 | 3.0 | 1 | 1 | 12 | 5.0 |

## Matched contrasts

v7 full compared with online v6. The last three columns are the mean change in correct counts when each switch is enabled, averaging over the four combinations of the other switches. These contrasts include subsequent changes to each policy's feedback.

| Phase | Wins | Losses | Ties | Site sign flip p | D | F | S |
|---|---:|---:|---:|---:|---:|---:|---:|
| warm | 1 | 3 | 116 | 0.75 | 0.0 | -0.5 | -1.5 |
| shift | 8 | 2 | 70 | 0.3125 | -2.0 | 2.5 | 5.5 |
| stable | 0 | 2 | 78 | 1.0 | 0.0 | -1.0 | -1.0 |
| persist | 0 | 0 | 40 | 1.0 | -0.75 | 0.75 | 0.75 |
| return | 0 | 3 | 37 | 0.5 | -0.75 | -1.75 | -1.25 |
| post | 8 | 7 | 225 | 1.0 | -3.5 | 0.5 | 4.0 |

The first shift comparison was specified as primary. All other contrasts are descriptive. [Protocol](PLAN.md) · [Raw paired rows](rows.jsonl) · [Study](README.md)
