# SMART DICE — Final Release Checklist

Use this checklist before the university discussion and live demonstration. It covers the Windows environment, startup, automated checks, manual UI verification, data integrity, git state and presentation readiness.

**Release rule:** do not change working algorithms, the research dataset or the historical metrics while preparing the demonstration. The dataset is `data/v1/`; the research scripts `research_metrics.py` and `export_results.py` are at the repository root.

---

## 1. Environment requirements

| Requirement | Expected |
|---|---|
| Operating system | Windows 10 or 11 with PowerShell 5.1 or newer |
| Python | 3.12.x for the backend virtual environment (verified here with Python 3.12.10) |
| Node.js | 20.9 or newer (required by Next.js 16) |
| npm | Bundled with Node.js |
| Git | Any current version |
| Browser | Current Chromium-based browser; Playwright installs its own Chromium |
| Free ports | 3000 (frontend) and 8000 (backend) |
| Python packages | Installed from `apps\api\requirements-dev.txt` into `apps\api\.venv` |
| Frontend packages | Installed from `apps\web` with `npm ci` |

Do not use the root `requirements.txt` to create the backend environment. It is a small research-tooling requirements file (NumPy, pandas, pytest); the backend uses `apps\api\requirements-dev.txt`, which includes the FastAPI stack and pandas.

Quick version checks:

```powershell
py -3.12 --version
node --version
npm --version
git --version
```

---

## 2. Windows startup commands

### 2.1 First-time backend setup

```powershell
cd <project folder>\apps\api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

If activation is blocked:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

If the `py` launcher is unavailable, confirm that `python --version` reports 3.12.x and run `python -m venv .venv`.

### 2.2 Routine startup

Terminal 1, backend:

```powershell
cd <project folder>\apps\api
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --port 8000
```

Terminal 2, frontend:

```powershell
cd <project folder>\apps\web
npm run dev
```

Open `http://localhost:3000`. The header should show **API connected**.

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Expected status: `ok`. Interactive API documentation: `http://127.0.0.1:8000/docs`.

### 2.3 Optional production frontend check

```powershell
cd <project folder>\apps\web
npm run build
npm run start
```

For the demonstration, `npm run dev` is sufficient. The Playwright suite builds and starts its own frontend.

### 2.4 Environment variables

| Variable | Where | Default |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `apps\web\.env.local` (optional) | `http://127.0.0.1:8000` |
| `PYTHON` | Shell, for Playwright only | `apps\api\.venv\Scripts\python.exe` |

The backend allows browser requests only from port 3000 on `localhost` or `127.0.0.1`.

---

## 3. Frontend checks

Run from `<project folder>\apps\web`:

```powershell
npm run typecheck
npm run lint
npm run build
```

Expected: all three succeed with no TypeScript errors and no ESLint errors. The production build should list the routes `/`, `/about`, `/arena`, `/playground`, `/policy` and `/research`.

Do not run `npm install` if `package-lock.json` is present and the environment is unchanged; use `npm ci`.

---

## 4. Backend checks

Run from `<project folder>\apps\api` with the virtual environment active:

```powershell
python -m pytest
```

Expected: 99 passed. The tests cover the game engine, BFS, agents, training jobs, policy analysis and the historical research API.

Optional historical research fidelity tests, from the repository root:

```powershell
apps\api\.venv\Scripts\python.exe -m pytest tests
```

Without the original `final_results.pkl` (`SMART_DICE_PKL` unset), the dataset tests run and the six source-fidelity tests are skipped. The R1/R2 reports describe the full Linux runs with the pickle. Do not download or reconstruct the pickle just for the demonstration.

Do not rerun the 1,350 historical experiments. Verify the stored dataset instead:

```powershell
cd <project folder>
apps\api\.venv\Scripts\python.exe export_results.py --verify data/v1
```

Expected: `OK: all file hashes match the manifest.`

Optional metrics smoke test (reads the stored dataset, does not train):

```powershell
cd <project folder>
apps\api\.venv\Scripts\python.exe research_metrics.py
```

The research API smoke test, if the backend is running:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/research/overview
```

Expected counts include 30 boards, 1,350 runs, 13,500 checkpoints and 4,050,000 training episodes.

---

## 5. Playwright checks

From `<project folder>\apps\web`:

```powershell
npx playwright install chromium   # once per machine
npm run test:e2e
```

Expected: 24 passed. The suite starts a fresh backend and a production frontend, so stop your own servers first; ports 3000 and 8000 must be free. The Playwright configuration uses `apps\api\.venv\Scripts\python.exe` by default. Set `PYTHON` only to override that interpreter.

The suite includes:

- page loads, accessibility checks and small-screen checks;
- Playground keyboard move, hint, reset and invalid action;
- Arena training, comparison, validation, progress and cancel;
- Policy Explorer navigation and Q-value inspection;
- Historical Research overview, metrics, curves, run explorer and policy inspection;
- intercepted failure states for an unreachable backend, failed jobs and unavailable research data.

---

## 6. Manual UI verification

Run the app and check each item. Mark pass/fail and note any issue.

### 6.1 Global

- [ ] Header shows **API connected** on every page.
- [ ] Sidebar links open **Overview**, **Game Playground**, **Algorithm Arena**, **Policy Explorer**, **Historical Research** and **About**.
- [ ] No browser console errors on page load.
- [ ] Pages fit a small screen without horizontal overflow.
- [ ] Keyboard focus is visible on buttons, selects and tables.

### 6.2 Overview (`/`)

- [ ] The historical card shows **1,350** stored runs, not “Pending”.
- [ ] The research-integrity section shows live Backend API and Historical dataset states (OK when the backend runs) and "Notebook algorithm audit: pending".
- [ ] The Policy Explorer and Research Dashboard cards link to their pages.
- [ ] The “Explore the laboratory” and “Research status” controls work.

### 6.3 Game Playground (`/playground`)

- [ ] The default N=30 demo board loads and starts at square 1.
- [ ] Dice values that would overshoot the goal are dimmed and disabled.
- [ ] A legal move updates the position, total reward and move history.
- [ ] **Show BFS hint** displays recommended actions, shortest remaining moves and a path.
- [ ] A snake or ladder transition is shown in the move line and history.
- [ ] The game finishes exactly on square N; all dice are then disabled.
- [ ] **Reset** and **New game** work.
- [ ] The status reports the number of moves and the BFS minimum.

### 6.4 Algorithm Arena (`/arena`)

- [ ] The board, algorithm and hyperparameter controls are usable.
- [ ] An invalid setting such as `epsilon_min > epsilon_start` shows a validation error.
- [ ] **Start training** creates a run and progress updates.
- [ ] A completed run shows success rate, mean moves, BFS minimum, gap, mean reward, truncated rate, policy agreement and convergence episode.
- [ ] The training and evaluation charts render.
- [ ] Running a second algorithm with the same settings shows the comparison warning: “Same board and settings. One seed per run is not enough to rank algorithms.”
- [ ] **Cancel** works on a long run.
- [ ] The demo/lab warning is visible: results are not historical research results.
- [ ] **Explore policy** is available only for completed runs.

### 6.5 Policy Explorer (`/policy`)

- [ ] Opening `/policy` without a job shows the “No training run selected” message and a link to the Arena.
- [ ] Opening a completed run shows the algorithm, board, episodes and seed.
- [ ] Clicking a square updates the selected square and the Q-value table.
- [ ] **Agent policy** and **BFS policy** toggles work.
- [ ] The page distinguishes agree, disagree and ambiguous squares.
- [ ] “Strict agreement” and its denominator are explained.
- [ ] An unknown or expired job shows the in-memory job warning and a retry option.

### 6.6 Historical Research (`/research`)

- [ ] Overview cards show 30 boards, 1,350 runs, 13,500 checkpoints, 4,050,000 training episodes, 1,331 / 1,350 optimal at the final checkpoint, 259 / 270 configurations and M2 0.8173.
- [ ] The page states that final-checkpoint optimality is not convergence and that 119 runs regressed.
- [ ] The page states that the notebook’s algorithm implementations have not been independently audited.
- [ ] Performance filters return the expected cell rows and show M1, M2, M3, speed, stability and censored runs.
- [ ] Learning curves render for gap, success, board-level and training views; undefined points are left as gaps, not zeros.
- [ ] Run explorer filtering and pagination work.
- [ ] Opening run 1127 shows a censored run: success 1.0, final gap 1.0 move, never optimal.
- [ ] Policy inspection shows M1/M2/M3, the eligible-state count, Q-values and “Board hash verified”.
- [ ] No Arena or game endpoints are required for this page.

### 6.7 About (`/about`)

- [ ] All seven sections render: Overview, Problem formulation, Algorithms, BFS benchmark, Methodology, Limitations and integrity, Architecture.
- [ ] The equations for Q-Learning, SARSA and Expected SARSA are readable.
- [ ] The demo-board table loads from the backend.
- [ ] The limitations state the audit and comparability caveats.

---

## 7. Data integrity and research checks

| Check | Command or action | Expected |
|---|---|---|
| Dataset files exist | `Get-ChildItem data\v1` | `boards.json`, `runs.csv`, `checkpoints.csv.gz`, `curves.npz`, `q_tables.npz`, `manifest.json` |
| Hash verification | `apps\api\.venv\Scripts\python.exe export_results.py --verify data/v1` | OK message |
| Counts | `Invoke-RestMethod http://127.0.0.1:8000/api/v1/research/overview` | 30 boards, 1,350 runs, 13,500 checkpoints, 4,050,000 episodes |
| Historical API | Open `/research` | Overview, metrics and run explorer load |
| No dataset edits | `git status --short data` | No unintended changes |

Do not replace or regenerate `data/v1/` during release preparation. If the dataset is replaced, restart the backend so the cached snapshot is rebuilt.

---

## 8. Git status and commit checklist

The repository has **no commits yet**. All project files are currently untracked. That is expected for this release-preparation pass; do not commit unless the project owner explicitly asks.

Before committing:

- [ ] `git status --short` shows only intended project files.
- [ ] `.venv/`, `__pycache__/`, `.pytest_cache/`, `.vscode/`, `node_modules/`, `.next/`, `test-results/`, `playwright-report/` and `.env.local` are ignored.
- [ ] `data/v1/` is included; the historical dashboard depends on it.
- [ ] `reference/` and the R1/R2/R3 reports are included.
- [ ] `docs/` contains the presentation, demo and release guides.
- [ ] No secrets, tokens or local `.env.local` files are staged.
- [ ] No generated screenshots or test artifacts are staged unless intentionally added.
- [ ] A licence has been chosen (currently still pending).
- [ ] The commit message describes documentation/release preparation, not new features.

Useful inspection commands:

```powershell
git status --short
git diff --stat
git check-ignore -v apps/api/.venv apps/web/node_modules apps/web/.next apps/web/.env.local apps/web/test-results
```

If and only if the owner approves a first commit:

```powershell
cd <project folder>
git add .gitattributes .gitignore README.md PROGRESS.md R1_REPORT.md R2_REPORT.md requirements.txt research_metrics.py export_results.py apps data docs reference research tests
git diff --cached --stat
git commit -m "Prepare SMART DICE RL for project discussion and demonstration"
```

Do not amend, force-push or rewrite history as part of release preparation.

---

## 9. Final presentation readiness

### 9.1 Before the session

- [ ] Start the backend and frontend; confirm **API connected**.
- [ ] Open `/`, `/playground`, `/arena`, `/research` and `/about` in separate tabs.
- [ ] Run one short Arena training job to confirm training and charts work; do not restart the backend afterwards.
- [ ] Confirm `/research` loads and the overview cards are populated.
- [ ] Keep the demo at the default 2,000 Arena episodes; do not launch a 50,000-episode run live.
- [ ] Close unrelated browser tabs and set a readable zoom level.
- [ ] Have `docs/DEMO_GUIDE.md` open for timings and exact claims.
- [ ] Have the key numbers available: 1,350 runs, 13,500 checkpoints, 4,050,000 episodes, 1,331/1,350 final-checkpoint optimal, 259/270 configurations, M2 0.8173, 119 regressions, 1 censored run.
- [ ] Keep the fallback plan ready if training is slow or the research page returns 503.

### 9.2 Claims checklist

- [ ] Say “final checkpoint”, not “converged”, when quoting 1,331 or 259/270.
- [ ] Explain that 259/270 is a configuration-level count, not 259 runs.
- [ ] State that the notebook implementations have not been audited.
- [ ] State that the 1,350 experiments were not rerun.
- [ ] Keep Arena demo results separate from historical results.
- [ ] Do not rank algorithms as significantly better.
- [ ] Do not describe the project as publication-ready.
- [ ] Do not invent citations, p-values, confidence intervals or metrics.

### 9.3 Sign-off

| Item | Ready? | Notes |
|---|---|---|
| Windows backend starts | | |
| Frontend starts and connects | | |
| Playground works | | |
| Arena training works | | |
| Policy Explorer works | | |
| Historical Research works | | |
| Documentation matches the repository | | |
| Git state reviewed | | |
| Presentation claims reviewed | | |

---

## 10. Verification log for this release pass

### 10.1 Previously verified before this documentation pass

These results were supplied as the current verified status and were not rerun during this pass:

- Frontend TypeScript check: passed.
- Frontend ESLint: passed.
- Next.js production build: passed.
- Playwright: 24/24 passed on Windows.
- Backend pytest: 84/84 passed in the previous Windows verification.
- Historical research API: smoke-tested on Windows.

### 10.2 Verified during this documentation pass

- Repository structure and paths checked against the actual tree.
- `data/v1/` contents and manifest counts checked (30 boards, 1,350 runs, 13,500 checkpoints, 4,050,000 episodes).
- `export_results.py --verify data/v1`: passed with all file hashes matching the manifest.
- Historical overview figures recomputed from the stored dataset without retraining: 1,331/1,350 final-checkpoint optimal, 259/270 configurations with all five replicates optimal, M2 0.8173, 119 regressions, 1 censored run.
- Frontend `npm run typecheck`: passed after the Overview text/link correction.
- Frontend `npm run lint`: passed after the Overview text/link correction.
- Frontend `npm run build`: passed after the Overview text/link correction.
- Live smoke test against the already-running local servers: `/api/v1/health` returned `ok`; `/api/v1/research/overview` returned the expected 30 boards, 1,350 runs, 13,500 checkpoints and 4,050,000 episodes; `/` served the corrected Overview (historical data connected, no “Pending” text); `/playground`, `/arena`, `/policy`, `/research` and `/about` all returned HTTP 200.

### 10.3 Not rerun during this pass

- Backend `pytest` (84 tests): no backend code was changed.
- Full Playwright suite (24 tests): no functional flow was changed; only stale Overview text and links were corrected. A targeted Playwright overview test was attempted, but it could not start because ports 3000 and 8000 were already occupied by the running local servers. The configuration does not reuse existing servers on purpose; the live smoke test above was used instead.
- Final documentation link/path audit: README, PROGRESS, research API notes and the three new guides consistently reference `data/v1/`, the root research scripts and the existing report files. Local editor settings under `.vscode/` are ignored so they cannot be staged accidentally.
- The 1,350 historical experiments: never rerun by design.
- The R1/R2 fidelity suites with the original pickle: not rerun on Windows.

---

## 11. Troubleshooting

| Problem | Check |
|---|---|
| `python` is not 3.12 | Use `py -3.12 -m venv .venv`; activate and run `python --version` |
| PowerShell blocks activation | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned` |
| Backend import error | Activate `apps\api\.venv`; reinstall with `pip install -r requirements-dev.txt` |
| Research page returns 503 | Confirm pandas is installed, `data/v1/` exists, and hashes pass; restart the backend |
| Frontend cannot reach API | Confirm the backend is running and `NEXT_PUBLIC_API_URL` is `http://127.0.0.1:8000` |
| Port already in use | Stop the old server or find the process with `Get-NetTCPConnection -LocalPort 8000` / `3000` |
| Playwright uses the wrong Python | Set `$env:PYTHON` to the backend interpreter before `npm run test:e2e` |
| Playwright fails because ports are busy | Stop the dev servers; the suite starts its own backend and production frontend |
| Training job disappears | The backend restarted; jobs are in memory. Start a new run |
| Historical run ID not found | Confirm the dataset is intact and the backend was restarted after any data change |
