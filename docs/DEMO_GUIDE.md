# SMART DICE — Live Demonstration Guide

**Target length:** 5–7 minutes.

**Goal:** demonstrate the game, train a new agent, compare two algorithms, inspect a learned policy, and explain one historical result honestly.

**Before the demo:** start the backend and frontend using the Windows commands in `README.md`. Open `/research` once beforehand so the dataset is loaded. Confirm that the header shows **API connected**. Do not restart the backend after training a run: jobs are held in memory and will be lost.

---

## Demonstration sequence

| Time | Page | What to show | What to say |
|---|---|---|---|
| 0:00–0:40 | **Overview** (`/`) | Hero, board sizes, algorithm count, historical-data card, research-integrity section | “This is a deterministic snakes-and-ladders game where the player chooses the die value. The app has an Interactive Lab and a separate, read-only Historical Research dashboard.” |
| 0:40–1:50 | **Game Playground** (`/playground`) | N=30 demo board, legal dice, a move, the BFS hint, move history, finish | “The game starts at square 1 and must be reached exactly. Dice that would overshoot are disabled. Every legal move gives −1, so fewer moves means a better return. The hint is BFS, an exact oracle, not a learned policy.” |
| 1:50–3:20 | **Algorithm Arena** (`/arena`) | Default demo-30, Q-Learning, 2,000 episodes; start; progress; results; then SARSA with the same settings; comparison | “This trains a new demo agent in the background. The greedy evaluation is separate from training. After Q-Learning, I’ll run SARSA with the same board, seed and evaluation settings. The comparison warning reminds us that one seed is not enough to rank algorithms.” |
| 3:20–4:30 | **Policy Explorer** (`/policy?job_id=…`) | Open from Arena “Explore policy”; select squares; Agent policy vs BFS policy; strict agreement; an ambiguous/disagreeing square | “The Explorer compares the learned greedy action with BFS square by square. A square can be ambiguous when a die was never tried or when a tie mixes optimal and non-optimal actions. This is not a convergence proof.” |
| 4:30–6:20 | **Historical Research** (`/research`) | Overview cards; Performance comparison; Learning curves; Run explorer; open run 1127; policy inspection | “This is separate stored notebook data, not the Arena. There are 1,350 runs, 13,500 checkpoints and 4.05 million training episodes. 1,331 runs were optimal at the final checkpoint, and 259 of 270 configurations had all five replicates optimal at the final checkpoint. But this is a snapshot: 119 runs regressed after first becoming optimal, and one run was never optimal.” |
| 6:20–6:45 | **Overview / About** (`/about` optional) | Summary and limitations | “The notebook implementations have not been audited, the 1,350 experiments were not rerun, and the historical analysis is descriptive. This is an educational project, not a publication-ready result.” |

The sequence fits comfortably in about six and a half minutes if the second training run is already finished or is started immediately after the first. Keep the Arena defaults; do not use 50,000 episodes during the live demo.

---

## Detailed script

### 0:00–0:40 — Introduction on **Overview**

Open `/`.

Say:

> “This project studies a simple board game where the player chooses the die value instead of rolling it. Because the game is deterministic and fully known, we can compute the exact best move with breadth-first search and compare it with what a reinforcement-learning agent learned. The app has an Interactive Lab for new demo runs and a Historical Research dashboard for stored notebook results. The two are deliberately kept separate.”

Point out:

- the board sizes 30 / 50 / 100;
- the three tabular algorithms;
- the historical dataset status (the Overview reads it live from the API);
- the project is educational, not a published paper.

Do not spend time on the hero animation. Move on.

### 0:40–1:50 — **Game Playground**

Open `/playground` from the sidebar.

1. Keep the default N=30 demo board.
2. Point out that the six die buttons are disabled when they would overshoot the goal. Choose a small value to show movement.
3. Click **Show BFS hint**.
4. Point to **Recommended**, **All optimal values**, **Shortest remaining moves** and the path.
5. Make one or two more moves, then finish the game.
6. Point to the move history and the **BFS verdict** column (“Optimal” / “Not optimal”).
7. Point to the final status: “Finished in X moves (optimal: 3).”

Say:

> “The player controls the die, so this is an action-selection problem. Invalid actions are masked because the piece must finish exactly. The BFS hint is an oracle: it knows the rules and computes the shortest path; the agents have to learn from reward.”

If asked why the BFS minimum is 3 on the demo board, mention that the demo board has ladders placed to make a short route possible.

### 1:50–3:20 — **Algorithm Arena**

Open `/arena`.

1. Keep board **Demo 30**, algorithm **Q-Learning**, and the default 2,000 episodes.
2. Click **Start training**.
3. While it runs, point to the queued/running status, progress bar and “Training, last …” line.
4. When it completes, point to the result cards:
   - Success rate
   - Mean moves
   - BFS minimum
   - BFS optimality gap
   - Mean reward
   - Policy agreement
   - Converged at episode
5. Scroll to the charts and explain that training includes exploration, while the greedy evaluation does not.
6. Start a second run with **SARSA**, same board and same settings.
7. When both are complete, scroll to **Comparison**.
8. Read the comparison note aloud: “Same board and settings. One seed per run is not enough to rank algorithms.”

Say:

> “Q-Learning updates toward the best legal next action, even while the behaviour policy is exploring. SARSA updates toward the action the behaviour policy actually chose. Expected SARSA averages over the ε-greedy probabilities. These are different update targets; one seed here is a demonstration, not a ranking.”

If training is slow, keep talking about the update equations and the fact that the job runs in a single background worker. Do not start many heavy runs at once.

### 3:20–4:30 — **Policy Explorer**

From a completed Arena run, click **Explore policy**. This opens `/policy?job_id=...`.

1. Point to the run summary: algorithm, board, episodes, seed, and “Demo training run, not research data.”
2. Click a square on the board, for example square 1.
3. Show:
   - **Agent greedy**
   - **BFS optimal**
   - **Moves to goal (BFS)**
   - the die table with Q-values and “★ BFS optimal”
4. Toggle between **Agent policy** and **BFS policy**.
5. If a square is **ambiguous**, explain:
   - a legal die was never tried (Q is still zero), or
   - a greedy tie contains both optimal and non-optimal dice.
6. Point to **Strict agreement** and the explanatory paragraph.

Say:

> “The Explorer is stricter than the historical M2 metric. It counts ambiguous squares as zero. The Arena’s policy agreement is a partial-credit measure; the historical dashboard’s M2 is another definition again. Agreement is not convergence, especially when some actions were rarely visited.”

Optionally use **Show only disagreements and ambiguous squares** to find a teaching example.

### 4:30–6:20 — **Historical Research**

Open `/research`. This page reads only `/api/v1/research`; it does not call the Arena or training endpoints.

1. **Research overview:** point to the cards for 1,350 runs, 13,500 checkpoints, 4,050,000 training episodes, 1,331 / 1,350 optimal at the final checkpoint, 259 / 270 configurations with all five replicates optimal, and M2 0.8173.
2. Read the note under the cards: final-checkpoint optimality is a snapshot, not convergence; 119 runs regressed after first becoming optimal and one never reached an optimal checkpoint.
3. **Experimental configuration:** point out the sizes, algorithms, learning rates and five replicates. Note that these are the notebook’s own settings, not the Arena defaults.
4. **Performance comparison:** show the table with M2 (primary), M1 and M3, speed, stability and censored runs. Explain M1/M2/M3 briefly:
   - M1: every greedy action optimal, per eligible state;
   - M2: average share of greedy actions that are optimal, per eligible state;
   - M3: pooled share over all greedy actions.
5. **Learning curves:** show the gap curve and note that lower is better. Optionally switch to **training** to show that training return includes exploration and is not greedy performance.
6. **Run explorer:** filter **Censored (never optimal)** to **Yes**, open run **1127**.
   - It is N=100, SARSA, α=0.5, replicate 2.
   - Final success rate is 1.0, but final gap is 1.0 move.
   - It never reached an optimal checkpoint, so speed is stored as 1.0 and regressions as 0 by definition.
7. **Policy inspection:** point to M1/M2/M3, the eligible-state count, the board hash verification and the per-square Q-values.

Say the meaningful result:

> “The headline number is 1,331 of 1,350 runs optimal at the final checkpoint, and 259 of 270 configurations had all five replicates optimal at that final snapshot. That sounds strong, but 119 runs regressed after first becoming optimal, and run 1127 was never optimal. So the correct claim is about the final checkpoint, not sustained convergence. The notebook itself has not been independently audited, and the experiments were not rerun.”

### 6:20–6:45 — Closing

Return to **Overview** or stay on **Historical Research**.

Say:

> “The project shows the full pipeline: a deterministic game, exact BFS benchmark, three tabular learners, a live training lab, a policy inspector, and a read-only historical dashboard. The main lesson is methodological: exact final-checkpoint counts are not convergence, and lab demo runs are not the historical experiment. The remaining work is an independent audit of the notebook implementations, more replicates and statistical analysis, and a clearer sustained-convergence measure.”

---

## Key numbers and exact wording

Use these numbers only as stated:

| Claim | Correct wording |
|---|---|
| Dataset size | “30 boards, 1,350 runs, 13,500 checkpoints and 4,050,000 training episodes.” |
| Final-checkpoint optimality | “1,331 of 1,350 runs were optimal at the final checkpoint.” |
| All replicates optimal | “259 of 270 board × algorithm × learning-rate configurations had all five replicates optimal at the final checkpoint.” |
| Primary metric | “M2 is the primary historical metric; its mean over all runs is 0.8173.” |
| Instability | “119 runs regressed after first becoming optimal.” |
| Censoring | “One run was never optimal; its speed is stored as 1.0 and its regressions as 0 by definition.” |
| Audit status | “The notebook’s algorithm implementations have not yet been independently audited.” |
| Reproducibility | “The stored results were exported and their metrics were reproduced; the original 1,350 experiments were not rerun.” |
| Lab vs history | “Arena results are demo results and are never comparable with the historical runs.” |

Avoid:

- “The results prove that Q-Learning/SARSA/Expected SARSA is best.”
- “259/270 proves convergence.”
- “The agent converged” without saying which Lab definition or which checkpoint.
- “The historical experiments were reproduced” without distinguishing metrics from training.
- “Publication-ready”, “state of the art”, “novel”, or any invented citation.
- “Policy agreement proves the policy is correct.”

---

## Pre-demo checklist

- [ ] Backend running at `http://127.0.0.1:8000`; header shows **API connected**.
- [ ] Frontend running at `http://localhost:3000`.
- [ ] `/research` loads without a 503 and shows the overview cards.
- [ ] `/playground` creates an N=30 game and the BFS hint appears.
- [ ] A short Q-Learning run completes in the Arena.
- [ ] A second run can be started for SARSA.
- [ ] Policy Explorer opens from a completed run.
- [ ] Browser zoom is readable for the audience; close unrelated tabs.
- [ ] Do not restart the backend after pre-running a training job.
- [ ] Keep the default 2,000-episode Arena run; do not use a 50,000-episode run live.

## Fallbacks

- **Training is slower than expected:** keep the first run, discuss the update equations while it finishes, and skip the second run or use a 500-episode run for the comparison. Do not claim a ranking from one run.
- **Backend restarted / job lost:** the Arena shows a “Job lost” message. Start a new short run; the Policy Explorer will show the same in-memory warning for old IDs.
- **Research page returns 503:** confirm the backend virtual environment is active and `pandas` is installed, then check that `data/v1/` exists. Restart the backend and reload the page. Do not fabricate numbers.
- **Playground API error:** confirm the backend health endpoint and that the frontend points to `http://127.0.0.1:8000`; start a new game.
- **A chart is slow to render:** wait for the loading state to clear; the first research request loads and verifies the dataset and can take a couple of seconds.

## Optional 30-second closing question

If the audience asks “What did you learn?”:

> “The most important lesson was to separate three things: whether an agent can finish, whether it is optimal at a checkpoint, and whether it stays optimal. The historical data supports the first two as snapshot measurements; it does not establish sustained convergence.”
