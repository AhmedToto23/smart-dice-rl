# Progress

## Current release status (2026-12-15)
- Windows verification completed: backend `pytest` 84/84, Playwright 24/24, frontend TypeScript, ESLint and production build passed. The historical research API was smoke-tested on Windows.
- Release documentation: `README.md`, `PROGRESS.md` and `research/API.md` audited; `docs/PROJECT_PRESENTATION.md`, `docs/DEMO_GUIDE.md` and `docs/RELEASE_CHECKLIST.md` added.
- Dataset: `data/v1/` contains 30 boards, 1,350 runs, 13,500 checkpoints and 4,050,000 training episodes. `export_results.py --verify data/v1` passes.
- Still pending: independent audit of the notebook’s algorithm implementations, first git commit, licence choice and screenshots.

## Finalization pass (2026-12-15, Linux)
- Overview research-integrity panel now reflects live API and dataset state (was hard-coded).
- Added docs/TECHNICAL_ARCHITECTURE.md and docs/RESEARCH_METHODOLOGY.md; README gained a docs index and troubleshooting.
- model/*.pkl is git-ignored (167 MB exceeds GitHub's limit). playwright.config.ts is cross-platform. Removed unused boilerplate SVGs.

## Real RL training pass (Linux)
- Audit in docs/RL_AUDIT.md: no algorithm defects; gaps (baselines, separate evaluation seeds, persistence, replay) fixed.
- New: analytics/benchmark.py, experiment.py, artifacts.py, api/experiments.py, run_lab_experiments.py, AgentReplay, Arena baseline/convergence/save/load.
- 27 saved experiments in artifacts/experiments/v1 (docs/LAB_EXPERIMENTS.md). Backend 99 tests, Playwright 27.

## Milestone 1: done
- BFS: optimal actions and distance to goal for every reachable state.
- New: GET /api/v1/boards (demo boards), GET /api/v1/games/{id}/hint.
- require_solvable() in engine/solver.py: the training API (M4) must call it.
- Always-Roll-6 (agents/baselines.py): 6 if legal, else largest legal die.
- Build no longer fetches Google Fonts. Dependencies pinned. 27 backend tests pass.

## Milestone 2: done
- /playground (single player), shared AppShell, Board, typed client in src/lib/api.ts.
- Backend URL: NEXT_PUBLIC_API_URL (default http://127.0.0.1:8000).
- Verified: tsc, lint, build, 27 backend tests, Playwright browser run against the live API.
- At the time of M2, automated frontend tests were not yet in the repo; they were added in M8.

## Milestone 3: done
- agents/: base, q_learning, sarsa, expected_sarsa, policies, baselines, trainer.
- analytics/: evaluation, metrics. Entry point: train(board, algorithm, TrainingConfig()).
- 43 backend tests pass (Python 3.12.3; numpy 2.5.5 needs Python 3.12+). Example: apps/api/example_train.py.

## Milestone 4A (backend jobs): done. 58 backend tests pass.
- app/jobs.py (one worker thread, in memory: jobs are LOST on restart; single process only).
- POST /api/v1/training/jobs, GET /{id}, GET /{id}/result, POST /{id}/cancel.
- Limits: 10 active jobs, 50 kept, 50,000 episodes. Result includes q_table (used by M5).

## Milestone 4B (Algorithm Arena): done
- /arena (app/arena/page.tsx, components/ArenaCharts.tsx): settings, live progress, cancel, results, charts, comparison.
- GET /api/v1/boards now also returns minimum_moves. Runs are kept until the browser page is reloaded.
- Verified: tsc, lint, build, 58 backend tests, Playwright runs of Arena and Playground.

## Milestone 5 (Policy Explorer): done
- /policy?job_id=...; new GET /api/v1/training/jobs/{id}/policy (analytics/policy.py).
- Ambiguous = a legal die never tried (Q exactly 0) or a greedy tie mixing optimal and non-optimal dice.
- Verified: 62 backend tests, tsc, lint, build, Playwright runs (Policy, Arena, Playground).

## Milestone 7 (About page): done
- /about added with AppShell link. Claims follow the source code; historical figures are not shown.
- Training defaults are written as text there: update the page if TrainingConfig changes.

## Milestone 6 (research export + dashboard): completed through R1–R4
- Originally blocked on the original research files; the R1–R4 work exported and served the stored results. See `data/v1/` and `research/API.md`.

## Milestone 8 (release readiness): done; Windows verified
- 84 pytest, 24 Playwright, tsc, ESLint and production build pass on Windows.
- Added root README.md, apps/web/.env.example, e2e/, playwright.config.ts.
- Fixed: unbounded game sessions, late cancel, contrast, unfocusable scroll areas, reduced motion, unused dependency.

## Remaining
- First git commit; choose a licence; add real screenshots.
- Independent audit of the notebook’s algorithm implementations.
- R1 and R2 reports remain Linux-only snapshots; current Windows verification covers the backend and research API, not a rerun of those research test files.

## R4 (Historical Research dashboard): done; Windows verified
- /research (apps/web/src/app/research/page.tsx) reads only /api/v1/research. 24 Playwright tests pass.
- Lab and historical data stay separate. The notebook's algorithm implementations are still not audited.
