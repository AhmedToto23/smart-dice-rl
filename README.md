# Smart Dice Board Game: Learning to Win Using Reinforcement Learning

A local web lab for a deterministic snakes-and-ladders game in which the player **chooses** the die value. Play it, train tabular RL agents, and compare what they learn with the exact optimum.

This is an educational research project, not a published paper.

## Documentation
| File | Content |
|---|---|
| `docs/PROJECT_PRESENTATION.md` | Problem, MDP, equations, BFS, results and discussion questions |
| `docs/DEMO_GUIDE.md` | Timed live-demonstration script and exact claims |
| `docs/TECHNICAL_ARCHITECTURE.md` | Implementation, training pipeline, API, limits |
| `docs/RL_AUDIT.md` | Audit of the RL implementation and what was changed |
| `docs/LAB_EXPERIMENTS.md` | Real Lab training, evaluation, saved models and their results |
| `docs/RESEARCH_METHODOLOGY.md` | Historical study, M1/M2/M3, results, limitations, hard questions |
| `docs/RELEASE_CHECKLIST.md` | Verification and release procedure |
| `research/API.md` | Historical research endpoints |

## Features
Two parts, kept separate:

**Interactive Lab** (new demo runs on demo boards)
- **Playground:** single-player game with move history and optional BFS hints.
- **Algorithm Arena:** background training jobs, live progress, charts and run comparison.
- **Policy Explorer:** square-by-square comparison of a trained policy with BFS.
- **About:** problem formulation, methods and limitations.

**Historical Research dashboard** (`/research`, stored notebook results, read-only)
- 1,350 runs on 30 original boards: overview, design, M1/M2/M3 comparison, learning curves, run explorer and Q-table inspection. The dataset lives in `data/v1/` and the read-only endpoints are documented in `research/API.md`. The backend installs `pandas` through `requirements-dev.txt`.

## Screenshots
None are included yet. To add your own, run the app, save PNGs in `docs/screenshots/`, and link them here, for example `![Playground](docs/screenshots/playground.png)`.

## Architecture and stack
```
apps/web   Next.js, React, TypeScript, Tailwind, Recharts, Framer Motion
   |  HTTP (JSON)
apps/api   FastAPI: game API, training jobs (one background thread), policy analysis
             engine/ (rules, BFS), agents/ and analytics/ (NumPy)
```

## Rules and reward
Start at square 1 and reach square N exactly. Choose 1 to 6; values that overshoot are not allowed. At most one snake or ladder applies per move (no chaining). Every valid move, including the last, gives reward −1. With γ = 1, maximizing return means minimizing moves.

## Algorithms and benchmark
- **Q-Learning** bootstraps from the best valid next action.
- **SARSA** bootstraps from the next action actually chosen.
- **Expected SARSA** averages over the ε-greedy probabilities.

**BFS** computes the fewest moves from each reachable square and every optimal action. It is an oracle benchmark, not a learning method. Random and Always-Roll-6 baselines exist in the code.

## Metrics
Success rate; mean moves (successful episodes only); mean reward (all episodes); BFS gap (mean moves minus the minimum); policy agreement; truncated rate; and a convergence episode (start of the final run of at least 3 checkpoints, 50 episodes apart, with full success and zero gap). The Arena gives partial credit for tied actions; the Explorer counts strictly.

## Setup (Windows PowerShell)
Prerequisites: Git, Python 3.12 (the pinned NumPy requires 3.12 or newer), and Node.js 20.9 or newer (the minimum for Next.js 16).

```powershell
git clone <your-repository-url>
cd <repository-folder>

# Terminal 1: backend, in its own Python 3.12 virtual environment
cd apps\api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version   # confirm 3.12.x
(Get-Command python).Source   # must end with apps\api\.venv\Scripts\python.exe
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --port 8000
```
If the `py` launcher is unavailable, use `python -m venv .venv` after confirming that `python` is version 3.12. If activation is blocked, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` first. If `.venv` already exists, skip the creation step and activate it.

```powershell
# Terminal 2: frontend
cd apps\web
npm ci
npm run dev
```
Open http://localhost:3000. On macOS or Linux, activate with `source .venv/bin/activate` and use `/` in paths. The frontend uses `NEXT_PUBLIC_API_URL` if set; otherwise it defaults to `http://127.0.0.1:8000`, so `.env.local` is optional for local runs.

To verify the historical dataset from the repository root without rerunning experiments:

```powershell
apps\api\.venv\Scripts\python.exe export_results.py --verify data/v1
```

## Environment variables
| Variable | Where | Default |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `apps/web/.env.local` (see `.env.example`) | `http://127.0.0.1:8000` |
| `PYTHON` | shell, for browser tests only | `apps\api\.venv\Scripts\python.exe` (used by the Playwright config; set only to override) |

The backend accepts browser requests only from port 3000 on `localhost` or `127.0.0.1`.

## Tests
```powershell
# in apps\api, with the virtual environment active (99 tests)
python -m pytest

# in the repository root (historical dataset and metrics; 28 tests, 6 more with the source pickle)
apps\api\.venv\Scripts\python.exe -m pytest tests

# in apps\web
npm run typecheck
npm run lint
npm run build
npx playwright install chromium   # once
npm run test:e2e
```
The Playwright configuration starts the backend with `apps\api\.venv\Scripts\python.exe` by default and builds/starts the frontend itself. Set `PYTHON` only to use a different interpreter, and stop your own servers first because ports 3000 and 8000 must be free. `e2e/real.spec.ts` and `e2e/research.spec.ts` use the real backend; `e2e/mocked.spec.ts` intercepts requests to produce failure states.

## API
| Method and path (under `/api/v1`) | Purpose |
|---|---|
| `GET /health`, `GET /boards` | Status, demo boards |
| `POST /games`, `GET`/`DELETE /games/{id}` | Create, read, remove a game |
| `POST /games/step`, `POST /games/{id}/reset` | Move, restart |
| `GET /games/{id}/hint` | BFS hint |
| `POST /training/jobs` | Start training |
| `GET /training/jobs/{id}` | Progress |
| `GET /training/jobs/{id}/result`, `/policy` | Results, policy analysis |
| `POST /training/jobs/{id}/cancel` | Cancel |

Interactive documentation is at http://127.0.0.1:8000/docs. The read-only historical research endpoints under `/api/v1/research` are listed in `research/API.md`.

## Real training workflow (Lab)
Train in **Algorithm Arena**: it evaluates the frozen agent against BFS, Random and Always-Roll-6 on separate seeds, shows a convergence
assessment, and lets you **Save experiment** (to `artifacts/experiments/v1/`) and later **Load** it without retraining. **Policy Explorer** shows
the Q-values and decisions; **Game Playground** replays the agent. 27 saved experiments (3 algorithms x demo-30/50/100 x 3 seeds) ship with the project:
see `artifacts/experiments/v1/SUMMARY.md` and `docs/LAB_EXPERIMENTS.md`. To regenerate them:
```powershell
apps\api\.venv\Scripts\python.exe run_lab_experiments.py --boards demo-30 demo-50 demo-100 --verify --summary
```
These are new Lab results, separate from the historical dataset in `data/v1`.

## Troubleshooting
| Problem | Fix |
|---|---|
| `python --version` is not 3.12 | Create the environment with `py -3.12 -m venv .venv`, activate it, and check `(Get-Command python).Source` |
| Activation is blocked | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` |
| Header shows "API offline" | Start the backend; check http://127.0.0.1:8000/api/v1/health |
| Browser shows CORS errors | The frontend must run on port 3000. Stop whatever else uses it (`Get-NetTCPConnection -LocalPort 3000`) |
| Historical Research shows an error (503) | Use the backend venv (pandas is required) and confirm `data/v1/` exists; restart the backend |
| Training job "lost" | The backend restarted; jobs live in memory. Start a new run |
| Playwright cannot start | Stop your own servers (ports 3000 and 8000 must be free); set `$env:PYTHON` to override the interpreter |
| `git push` rejected for a large file | `model/final_results.pkl` (167 MB) exceeds GitHub's limit and is git-ignored; do not force-add it. Use Git LFS or a release asset if you want to publish it |

## Limitations
- For local use: one server process, no authentication. Do not expose it publicly.
- Games and jobs live in memory and are lost on restart. Limits: 500 games, 10 active jobs, 50 kept jobs, 50,000 episodes.
- Random and Always-Roll-6 baselines are implemented and unit-tested in `apps/api/app/agents/baselines.py` but are not shown in the UI.
- Visit counts are not recorded, so the Explorer cannot tell a rarely tried action from a well-learned one.

## Research reproducibility status
- **Historical results:** exported from the original Kaggle results, checked by hash, and reproduced by the metrics engine. The reports are `R1_REPORT.md`, `R2_REPORT.md` and `research/R3_REPORT.md`; the dataset is `data/v1/`. The dashboard shows the stored results without recomputation in the browser.
- `model/final_results.pkl` is the original source (kept for provenance, git-ignored, not needed to run the app).
- **Not yet done:** the notebook’s algorithm implementations have **not** been independently audited, and the original 1,350 experiments were not rerun.
- **Lab results are demo results.** The Arena uses different boards, schedules and budgets and is never comparable with the historical runs. Its “converged at episode” is not the notebook’s measure.
- One seed cannot show that an algorithm is superior, policy agreement does not prove convergence, and no literature review supports any novelty claim.
- Current Windows verification status is recorded in `docs/RELEASE_CHECKLIST.md`; the Linux-only figures in the R1 and R2 reports are snapshots of those research test runs.

## Documentation
- `docs/PROJECT_PRESENTATION.md`: problem, MDP, algorithms, metrics, results and limitations for a university discussion.
- `docs/DEMO_GUIDE.md`: a 5–7 minute live demonstration sequence.
- `docs/RELEASE_CHECKLIST.md`: environment, startup, test, manual UI and git checks.

## Roadmap
Audit the notebook’s algorithm implementations; compare the Lab against the historical protocol; add statistical analysis and further replicates; add real screenshots.
