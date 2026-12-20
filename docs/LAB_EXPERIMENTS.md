# Lab experiments: real training, evaluation and persistence

These are **new** training runs made by the Lab code in `apps/api`. They are not the historical study in `data/v1`
and are never mixed with it (separate endpoints, folders and UI). All numbers below are copied by script from
`artifacts/experiments/v1/SUMMARY.md`, which `run_lab_experiments.py` generates from the saved artifacts.

## 1. Workflow

1. **Train**: pick board, algorithm and settings in the Algorithm Arena (or run `run_lab_experiments.py`). Progress is polled from the job.
2. **Evaluate**: after training, the frozen Q-table is played greedily against ten fixed evaluation seeds (1000003 to 1000012) x 100 episodes, next to Random, Always-Roll-6 and the BFS oracle. Evaluation copies Q read-only and never updates it.
3. **Assess**: first optimal checkpoint, optimal at the final checkpoint, regressions after first optimal, stable optimal run (3 checkpoints in a row) and policy agreement with BFS are reported separately.
4. **Save**: *Save experiment* writes `artifacts/experiments/v1/<id>/` (`experiment.json` + `arrays.npz`, no pickle, SHA-256 checked on load).
5. **Reload**: *Load* in the Arena re-registers the saved experiment as a completed job without retraining, so the Arena results, the Policy Explorer (Q-values and decisions) and the Playground replay all work on it.
6. **Watch**: the Playground replays one greedy episode and shows the Q-values behind each move.

## 2. What is stored

`experiment.json`: schema version, experiment id, creation time, algorithm, board (size, snakes, ladders) and board id, all hyper-parameters, training seed, evaluation seeds, episode count, training summary, checkpoint metadata and evaluations, final evaluation, benchmark against baselines, convergence assessment, policy agreement, runtime, Python/NumPy versions, and the hash of `arrays.npz`.
`arrays.npz`: final Q-table, Q-table at every checkpoint, per-episode reward, moves and success.
Reloading and re-evaluating with the stored seeds reproduces the stored benchmark exactly (checked for all 27 saved experiments by `--verify` and by tests).

## 3. Training protocol of the saved set

| Board | Episodes | Epsilon decay | Checkpoint every | BFS minimum |
|---|---:|---:|---:|---:|
| demo-30 | 2000 | 0.995 | 50 | 3 |
| demo-50 | 4000 | 0.998 | 100 | 4 |
| demo-100 | 8000 | 0.999 | 200 | 7 |

Common settings: alpha 0.1, gamma 1, epsilon 1.0 to 0.05, 500 max steps, training seeds as listed below.

Three training seeds (0, 1, 2) for every board and algorithm: 27 experiments in total.

## 4. Results (read from the saved artifacts)

| Board | Algorithm | Seeds | Greedy success | Mean moves (BFS min) | Mean gap | Policy agreement | Stable optimal (3 checkpoints) | Optimal at final checkpoint | Mean runtime (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| demo-30 | q_learning | 3 | 100.0% | 3.00 (3) | 0.00 | 81.2% | 3/3 | 3/3 | 0.5 |
| demo-30 | sarsa | 3 | 100.0% | 3.00 (3) | 0.00 | 81.2% | 3/3 | 3/3 | 0.5 |
| demo-30 | expected_sarsa | 3 | 100.0% | 3.00 (3) | 0.00 | 82.6% | 3/3 | 3/3 | 1.1 |
| demo-50 | q_learning | 3 | 100.0% | 4.00 (4) | 0.00 | 90.6% | 3/3 | 3/3 | 1.0 |
| demo-50 | sarsa | 3 | 100.0% | 4.00 (4) | 0.00 | 96.6% | 3/3 | 3/3 | 1.1 |
| demo-50 | expected_sarsa | 3 | 100.0% | 4.00 (4) | 0.00 | 96.6% | 3/3 | 3/3 | 0.9 |
| demo-100 | q_learning | 3 | 100.0% | 7.00 (7) | 0.00 | 86.7% | 3/3 | 3/3 | 2.1 |
| demo-100 | sarsa | 3 | 100.0% | 7.00 (7) | 0.00 | 92.0% | 3/3 | 3/3 | 2.3 |
| demo-100 | expected_sarsa | 3 | 100.0% | 7.00 (7) | 0.00 | 90.4% | 3/3 | 3/3 | 2.7 |

| Board | BFS oracle moves | Random: success / mean moves | Always-Roll-6: success / mean moves |
|---|---:|---|---|
| demo-30 | 3.00 | 100% / 10.57 | 100% / 7.00 |
| demo-50 | 4.00 | 100% / 16.66 | 100% / 7.00 |
| demo-100 | 7.00 | 100% / 36.07 | 100% / 17.00 |

### How to read these results

* All 27 runs play the BFS-optimal number of moves under greedy evaluation and show stable optimal play at the end. The demo boards are short (BFS minimum 3, 4 and 7 moves), so this is an easy task, and the training budgets were chosen generously.
* Several runs became optimal very early and then regressed before settling (for example first optimal at episode 50 on demo-30 with later non-optimal checkpoints). First-optimal alone would overstate learning speed; the assessment reports both.
* Policy agreement with BFS stays at roughly 74% to 97%. Greedy play from square 1 is optimal while many other squares have not been learned or never tried. **None of these runs shows that the Q-tables have converged.**
* Three seeds per cell do not support ranking Q-Learning, SARSA and Expected SARSA. Differences in agreement are descriptive only.
* The comparison with Random and Always-Roll-6 shows that learning matters on these boards: Random needs 3.5x (demo-30), 4.2x (demo-50) and 5.2x (demo-100) the optimal number of moves; Always-Roll-6 needs 2.3x, 1.75x and 2.4x (ratios of the mean moves above).
* Runtime is wall-clock time in a single-core Linux sandbox and will differ on other machines.

## 5. Reproduce

```powershell
apps\api\.venv\Scripts\python.exe run_lab_experiments.py --pilot                 # small controlled run (temporary folder)
apps\api\.venv\Scripts\python.exe run_lab_experiments.py --boards demo-30 demo-50 demo-100 --verify --summary
```

Runs are deterministic for a given Python/NumPy version: the same seeds reproduce the same Q-tables. Set `SMART_DICE_ARTIFACTS_DIR` to write somewhere else.

## 6. API

`POST /api/v1/experiments` (save a completed job), `GET /api/v1/experiments`, `GET /api/v1/experiments/{id}`, `POST /api/v1/experiments/{id}/load`, `POST /api/v1/experiments/{id}/evaluate` (re-evaluate without retraining, nothing written), `GET /api/v1/experiments/{id}/rollout?seed=`, `GET /api/v1/training/jobs/{id}/rollout?seed=`.

## 7. Limitations

* Demo boards only; custom boards can be trained but are not part of the saved set.
* One hyper-parameter setting (alpha 0.1, gamma 1, epsilon 1 to 0.05) and three seeds; no hyper-parameter search or statistical testing.
* Convergence of the Q-table is not established; only optimal greedy play and agreement with BFS are measured. No visit counts are recorded.
* First-optimal is resolved only to the checkpoint spacing (50, 100 and 200 episodes).
* Jobs live in memory; only saved experiments survive a restart.
