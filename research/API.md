# Historical research API (R3)

GET only, under `/api/v1/research`. Interactive documentation: `/docs`, tag “historical research”.

Dataset: `data/v1/` at the repository root (`manifest.json`, `boards.json`, `runs.csv`, `checkpoints.csv.gz`, `curves.npz`, `q_tables.npz`). The service verifies file and board hashes when the dataset is first loaded. Missing data, a missing dependency or a failed integrity check returns 503.

Install (the backend needs pandas): in `apps\api`, with the Python 3.12 virtual environment active, run `.\.venv\Scripts\Activate.ps1` and `pip install -r requirements-dev.txt`. The app dependency file already includes pandas.

Verify the stored dataset offline from the repository root, without rerunning experiments:

```powershell
apps\api\.venv\Scripts\python.exe export_results.py --verify data/v1
```

| Path | Query | Returns |
|---|---|---|
| `/overview` | | Counts, final success and optimality, M2 summary, speed/regression summary, provenance |
| `/runs` | `n, board_seed, algorithm, alpha, replicate, final_optimal, censored, regressed, sort, order, page, page_size≤200` | Page of runs; ties sorted by `run_id` |
| `/runs/{run_id}` | | All source configuration and final-metric columns, plus M1–M3 and speed |
| `/runs/{run_id}/checkpoints` | | The 10 original greedy evaluations |
| `/runs/{run_id}/policy` | | Q-table, per-square status and actions, M1–M3 with denominators, board hash |
| `/boards` | `n` | 30 boards with hashes |
| `/boards/{board_id}` | | Exact layout, hash verified |
| `/metrics` | `n, algorithm, alpha` | Cell statistics for M1–M3, speed, stability, censoring counts, definitions |
| `/curves` | `n, algorithm, alpha` | Corrected across-board summary |
| `/curves/boards` | `n` (required), `algorithm, alpha, board_seed` | Strict board-level curves |
| `/curves/training` | `n` (required), `algorithm, alpha` | Binned training return (exploration included) |

`algorithm` is `Q-Learning`, `SARSA` or `Expected SARSA` (historical names, not the Arena’s ids).

**Errors:** 404 unknown run or board; 422 invalid parameter; 405 any write method; 503 missing dependency, missing data or failed integrity check.

**Units and definitions:** `/metrics` returns a `definitions` object; the same terms are summarized in the root `README.md` and `docs/PROJECT_PRESENTATION.md`. Gaps are moves above the BFS minimum; speed is a fraction of the episode budget; returns are −moves.

**Null** means undefined or not applicable: no successful evaluation episode, never optimal, no training step cap, or an illegal action in a Q-table.

**Censoring:** never-optimal runs have `censored=true`, null `first_optimal_frac`, censored value 1.0 and 0 regressions.

**Provenance:** `/overview` returns source and notebook hashes. The notebook’s algorithm implementations are not yet audited.

**Not the Interactive Lab:** these are stored notebook runs. The Arena’s “converged at episode” is a different measure and is never used here.

**Caching:** data is loaded and verified on the first research request and kept until restart. Restart after replacing files. File verification does not imply that the notebook’s algorithm implementations have been audited; that audit is still pending.
