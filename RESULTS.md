# Local evaluation

These fixed examples check regressions on this computer. They do not estimate accuracy on unseen projects or courses.

| Collection | Recall@5 | Top citation | Answer check | Median ms | p95 ms | Index s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GitContext · workshop | 12/12 | 12/12 | 12/12 | 154.8 | 208.1 | 0.62 |
| LectureLens · sample course | 12/12 | 12/12 | 12/12 | 84.6 | 113.8 | 4.34 |
| GitContext · SeatQueue | 5/5 | 5/5 | 5/5 | 1021.4 | 1154.0 | 3.33 |

LectureLens declined **8/8** out-of-scope questions. See results.json for every question and miss.

GitContext uses the first five distinct ranked paths, even on an abstention. The top citation requires a returned path and commit. History questions also require a commit message. LectureLens uses PDF page numbers and 15-second chapter labels for retrieval. A top video citation must land within one second of the scripted start. A refusal on a covered question counts as a miss for citation and answer checks.

An answer passes when the default excerpt has the expected citation and all required facts or code fragments listed in benchmark.py. This is a rule-based check of excerpts. Optional model drafts get a separate smoke test and are excluded from the scores. Some prompts were used during development.

Elapsed times are one warm, sequential CPU pass, including hybrid retrieval, reranking and excerpt selection. The p95 uses nearest rank. Web rendering, network time and optional generation are excluded. Index time includes model initialization when first needed, and transcription for LectureLens. The synthetic examples have 10 files and three commits, four PDF pages and a one-minute narrated recording.
