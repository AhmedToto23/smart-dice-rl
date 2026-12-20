# R3 report: historical research API

## Test results (Linux, Python 3.12; Windows not run)
- Backend: 84 passed (64 existing + 20 new).
- Frontend browser suite against this backend: 14 passed. No frontend file changed.
- Research (R1 + R2): 34 passed.
- Existing engine, agent, analytics, job, training-router and test files, and all R1/R2 files: unchanged (file hashes).
  Changed: app/main.py (router registration), app/requirements.txt (pandas==3.0.6).

## Example responses (live server, shortened)
GET /api/v1/research/overview
```json
{"boards":30,"runs":1350,"checkpoints":13500,"final_optimality":{"optimal_runs":1331,"board_configurations_all_replicates_optimal":259},"m2_mean_over_runs":0.8172978563579228}
```
GET /api/v1/research/metrics?n=100&algorithm=SARSA&alpha=0.5
```json
{"primary_metric":"m2","cells":[{"n":100,"algorithm":"SARSA","alpha":0.5,"censored_runs":1,"m2":{"mean":0.7414056224899598,"sd_boards":0.07370190993007548,"min":0.5975903614457831,"max":0.8602409638554217,"n_boards":10}}]}
```
GET /api/v1/research/boards/n30_s100
```json
{"board_id":"n30_s100","n":30,"board_seed":100,"optimal_moves":3,"snakes":[[6,2],[7,3],[24,18]],"ladders":[[4,20],[11,21],[26,29]],"hash_verified":true}
```

## Performance
| Measure | Observed |
|---|---|
| First research request (load, verify, compute) | about 1.5 s |
| Later requests | 2-50 ms |
| Process memory, before / after research use | 61 MB / 114 MB |
| Largest response measured | /curves/boards?n=100, 133 KB |

## Concerns
- /curves/training reads all per-episode step counts once (not the full episode table), then keeps only 25 bins per run.
- Hashes are checked at first load only; restart after replacing data.
- Unfiltered /curves/boards is not offered (n is required); it is not paginated.
- The first request is slow; concurrent first requests wait on one lock.
- At the time of R3, the root README and About page still said the research results were pending. R4 and the release pass updated the README, About and Overview pages.

## Release note (2026-12-15)
The Linux figures above are the original R3 snapshot. The current Windows release verification is recorded in `PROGRESS.md` and `docs/RELEASE_CHECKLIST.md`; it includes backend `pytest` 84/84, Playwright 24/24 and a Windows smoke test of the historical research API. The R1 and R2 fidelity suites themselves were not rerun on Windows.
