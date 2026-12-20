# SMART DICE RL: Technical Architecture

This document describes the implementation as it exists in the repository. Nothing here is planned functionality.

## 1. Overview

```text
Browser ── HTTP/JSON ──> apps/web (Next.js 16, React 19, TypeScript, Tailwind, Recharts, Framer Motion)
                              │  fetch to NEXT_PUBLIC_API_URL (default http://127.0.0.1:8000)
                              v
                         apps/api (FastAPI, one process)
                           ├─ engine/      rules, BFS solver, game sessions, demo boards
                           ├─ agents/      Q-Learning, SARSA, Expected SARSA, policies, baselines, trainer
                           ├─ analytics/   evaluation, metrics, policy analysis
                           ├─ jobs.py      in-memory training jobs, one worker thread
                           └─ research_service.py + api/research.py  read-only historical data
                                     │
                                     v
                         research_metrics.py, export_results.py (repository root)  ->  data/v1/
```

The frontend never trains anything. It submits jobs, polls, and draws what the backend returns. The Interactive Lab (Playground, Arena, Policy Explorer) and the Historical Research dashboard use separate endpoints and separate TypeScript types so their results cannot be mixed.

## 2. Repository layout

| Path | Content |
|---|---|
| `apps/api/app/engine/` | `game.py` (BoardConfig, SmartDiceEnvironment), `solver.py` (BFS), `manager.py` (sessions), `boards.py` (demo-30/50/100) |
| `apps/api/app/agents/` | `base.py` (shared update), `q_learning.py`, `sarsa.py`, `expected_sarsa.py`, `policies.py`, `baselines.py`, `trainer.py` |
| `apps/api/app/analytics/` | `evaluation.py`, `metrics.py`, `policy.py`, `benchmark.py` (baseline evaluation, convergence assessment, rollout) |
| `apps/api/app/experiment.py`, `artifacts.py` | one train + evaluate + assess run; versioned save/load of experiments |
| `artifacts/experiments/v1/` | saved Lab experiments and the generated `SUMMARY.md` |
| `run_lab_experiments.py` | batch training, verification and summary of the saved set |
| `apps/api/app/api/` | routers `training.py`, `research.py`; game routes live in `main.py` |
| `apps/api/app/schemas/` | Pydantic request/response models |
| `apps/api/tests/` | 99 backend tests |
| `apps/web/src/app/` | pages: `/`, `/playground`, `/arena`, `/policy`, `/research`, `/about` |
| `apps/web/src/lib/api.ts` | typed client; research types are prefixed `R` |
| `apps/web/e2e/` | 27 Playwright tests |
| `data/v1/` | historical dataset (see `RESEARCH_METHODOLOGY.md`) |
| `research_metrics.py`, `export_results.py` | historical metrics engine and exporter/verifier |
| `tests/` | research tests (28 run without the source pickle, 6 more with it) |
| `reference/`, `R1_REPORT.md`, `R2_REPORT.md`, `research/` | original exported tables and reports |
| `model/final_results.pkl` | original source pickle, kept for provenance, git-ignored, not used at runtime |

## 3. Game engine

`SmartDiceEnvironment` implements: start at square 1; goal N; action = die value 1 to 6; an action is valid only if `position + die <= N` (invalid actions are masked, not penalised); after landing, at most one snake or ladder applies (no chaining); reward is −1 for every valid move including the last; the episode ends exactly on N. `BoardConfig` validates `1 < tail < head < N` for snakes, `1 < bottom < top < N` for ladders, and that no square is both a snake head and a ladder bottom.

`solve_board` runs a forward search from square 1 (reachable states), then a reverse BFS from the goal for the distance `d(s)`. An action is optimal when it leads to a state with distance `d(s) − 1`. `require_solvable` rejects boards whose goal is unreachable, and the training path calls it.

## 4. Training pipeline

`agents/trainer.py::train(board, algorithm, TrainingConfig, on_progress)`:

1. Validate the board with BFS; create a zero-initialised Q table of shape (N+1, 7).
2. Spawn three independent random streams from the seed (exploration, tie-breaking, evaluation).
3. For each episode, ε = max(ε_min, ε_start · decay^(episode−1)); act ε-greedily over valid dice; update after every move with `Q += α (r + γ · bootstrap − Q)`, bootstrap = 0 at a terminal state.
4. A step-limited episode is truncated, not terminal: the last update still bootstraps.
5. Every `checkpoint_every` episodes (default 50) and at the end, run a greedy evaluation (default 100 episodes, ties broken randomly).
6. Return history, checkpoints, Q-table snapshots, final evaluation, policy agreement and the Lab stable-optimal episode. `experiment.py` then evaluates the frozen Q-table on separate seeds against BFS, Random and Always-Roll-6 and assesses convergence.

Defaults: α 0.1, γ 1, ε 1 → 0.05, decay 0.995 per episode, 2,000 episodes, 500 max steps, 100 evaluation episodes, seed 0.

## 5. Training jobs

`jobs.py` keeps jobs in memory with one `ThreadPoolExecutor` worker, so jobs run one after another. Limits: 10 queued/running jobs (HTTP 429 beyond that), 50 finished jobs kept, 50,000 episodes per job. Cancellation sets an event that is checked every episode, and a cancel during the final evaluation is honoured. Unexpected errors are logged on the server and the client sees a generic message. **Jobs and games are lost when the backend restarts.** `GameManager` keeps at most 500 sessions (oldest evicted).

## 6. API (base path `/api/v1`)

| Method and path | Purpose |
|---|---|
| `GET /health`, `GET /boards` | status; demo boards with BFS minimum |
| `POST /games`, `GET`/`DELETE /games/{id}` | create (board size ≤ 100), read, remove |
| `POST /games/step`, `POST /games/{id}/reset`, `GET /games/{id}/hint` | move (action 1–6), restart, BFS hint |
| `POST /training/jobs` (202), `GET /training/jobs/{id}` | start (exactly one of `board_id` or `board`), progress |
| `GET /training/jobs/{id}/result`, `/policy` | result with Q table; square-by-square policy analysis (409 until complete) |
| `POST /training/jobs/{id}/cancel` | cancel |
| `GET /training/jobs/{id}/rollout` | one greedy episode with Q-values |
| `POST`/`GET /experiments`, `GET /experiments/{id}`, `POST /experiments/{id}/load`, `POST /experiments/{id}/evaluate`, `GET /experiments/{id}/rollout` | save, list, reload and re-evaluate saved Lab experiments (see `LAB_EXPERIMENTS.md`) |
| `GET /research/overview`, `/metrics`, `/curves`, `/curves/boards`, `/curves/training` | historical aggregates |
| `GET /research/runs`, `/runs/{id}`, `/runs/{id}/checkpoints`, `/runs/{id}/policy` | run explorer |
| `GET /research/boards`, `/boards/{id}` | historical boards with hash verification |

Errors: 404 unknown id, 409 no result yet, 422 invalid input, 429 queue full, 503 research data unavailable. Interactive docs: `/docs`. Research endpoint details: `research/API.md`.

## 7. Historical research service

`research_service.py` imports pandas and the metrics engine on first use, so the Lab still works if they or the dataset are missing. `load_dataset` refuses to load unless file hashes and per-board hashes match `data/v1/manifest.json`. The verified snapshot is built once and cached; a failed load is not cached. The first request takes about a second (measured 1.2 s on a single core); later ones take milliseconds. The service is GET-only.

## 8. Frontend

All pages are client components wrapped in `AppShell`, which shows a live "API connected / offline" indicator and respects reduced-motion settings. The Overview also queries `/health` and `/research/overview` and shows the real state of the backend and dataset. The API client uses an 8-second timeout and turns failures into readable messages. Accessibility is checked with axe in the Playwright suite (no serious or critical violations) and layouts are checked for horizontal overflow at 320 and 768 px.

## 9. Security and reliability notes

- Local-use design: no authentication, one process, CORS limited to `http://localhost:3000` and `http://127.0.0.1:3000` (a frontend on another port is blocked). Do not expose it publicly.
- Inputs are bounded (board size ≤ 100, episodes ≤ 50,000, steps ≤ 10,000, evaluation episodes ≤ 1,000).
- `export_results.py` loads the source pickle through an allow-listed `RestrictedUnpickler`. Never unpickle files you do not trust.
- Dependencies are pinned in `apps/api/app/requirements.txt` and `apps/web/package-lock.json`.

## 10. Known limitations

Single process; in-memory state; no visit counts (the Policy Explorer cannot separate rarely tried from well-learned actions); the Random and Always-Roll-6 baselines exist in `agents/baselines.py` and are unit-tested but are not exposed through the API or UI; frontend version 0.1.0 and API version 0.2.0 are numbered independently.
