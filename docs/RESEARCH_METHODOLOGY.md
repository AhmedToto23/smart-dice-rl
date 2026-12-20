# SMART DICE RL: Research Methodology

**Status:** educational project. Not a published paper and not publication-ready. The notebook's algorithm implementations have **not** been independently audited, the 1,350 historical experiments were **not** rerun, and no literature review supports any novelty claim. The MDP, equations and the Lab are described in `PROJECT_PRESENTATION.md` (sections 2 to 8, 11); this document covers the historical study and how to discuss it.

## 1. Provenance

The historical results were exported from `final_results.pkl` (175,487,812 bytes, SHA-256 `7d11f40f…b61b4aa`, fully recorded in `data/v1/manifest.json`) into `data/v1/` by `export_results.py` (restricted unpickler, hash manifest). The generating notebook (`smart-dice-rl-development_.ipynb`, SHA-256 `00df39cf…a855b6`) is recorded for provenance only: it is not in this repository and was not executed. `research_metrics.py` recomputes the metrics from the stored Q tables and checkpoints, and `reference/` holds the original exported tables used to check them (R1/R2/R3 reports). `export_results.py --verify data/v1` checks every file hash; `tests/` checks the dataset and, with `SMART_DICE_PKL` set, fidelity to the pickle.

## 2. Design

| Element | Value (read from `runs.csv`) |
|---|---|
| Boards | 30 (10 each for N = 30, 50, 100) |
| Algorithms / learning rates | Q-Learning, SARSA, Expected SARSA / α = 0.1, 0.3, 0.5 |
| Replicates | 5 per board × algorithm × α (270 configurations, 1,350 runs) |
| Training episodes | 1,000 (N=30), 3,000 (N=50), 5,000 (N=100); 4,050,000 in total |
| Checkpoints | 10 per run (every 100 / 300 / 500 episodes), 100 greedy evaluation episodes each; 13,500 in total |
| γ, ε range | 1; ε from 1.0 to 0.05 |
| Stored decay rate | 0.006 (N=30), 0.002 (N=50), 0.0012 (N=100) |
| Step cap | the `max_steps` column is empty: no value is recorded |

The functional form that turns the stored decay rate into ε is defined in the notebook, which has not been audited, so it cannot be stated or verified here.

## 3. Metrics

Eligible states S: reachable from square 1, not the goal, not a snake head or ladder bottom, and able to reach the goal. G(s) = greedy dice (tolerance 1e-12), O(s) = BFS-optimal dice.

- **M1** = share of S where G(s) ⊆ O(s) (all-or-nothing per state).
- **M2 (primary)** = mean over S of |G ∩ O| / |G| (partial credit for ties).
- **M3** = Σ|G ∩ O| / Σ|G|, pooled over greedy dice (not a mean over states).
- **Speed**: first checkpoint with success 1 and gap 0, as a fraction of the budget; never optimal = 1.0 (censored, flagged).
- **Stability**: number of non-optimal checkpoints after the first optimal one; never optimal = 0 by convention.
- Aggregation: replicates are averaged per board, then boards are summarised; undefined values are skipped.

M1 ≤ M2 always. In this dataset the three are numerically very close because greedy ties are rare: run-level means are 0.8171 (M1), 0.8173 (M2), 0.8209 (M3); M1 and M2 differ in only 21 of 1,350 runs (max 0.026), M2 and M3 in 332 (max 0.089). They are different definitions but give nearly the same picture here.

"Optimal at the final checkpoint" means the last 100-episode greedy evaluation had success 1 and gap 0. That tests one trajectory from square 1. M2 scores every eligible square, which is why 98.6% of runs can be final-checkpoint optimal while mean M2 is only 0.817: many squares off the optimal path are not yet learned correctly.

## 4. Results (descriptive; recomputed from `data/v1/`, nothing rerun)

| Result | Value |
|---|---|
| Runs optimal at final checkpoint | 1,331 / 1,350 (98.6%) |
| Configurations with all 5 replicates optimal at final checkpoint | 259 / 270 |
| Runs with full final success (success rate 1) | 1,350 / 1,350 |
| Mean M2 over runs | 0.8173 (N=30: 0.8392, N=50: 0.8650, N=100: 0.7477) |
| Runs that regressed after first becoming optimal | 119 (SARSA 102, Q-Learning 11, Expected SARSA 6) |
| Never optimal (censored) | 1: run 1127, N=100, SARSA, α=0.5, replicate 2 (final success 1.0, gap 1.0) |

| Algorithm | Runs | Optimal at final | Mean M2 |
|---|---:|---:|---:|
| Q-Learning | 450 | 450 | 0.8165 |
| SARSA | 450 | 431 | 0.8057 |
| Expected SARSA | 450 | 450 | 0.8297 |

Mean M2 by α: 0.1 → 0.7381, 0.3 → 0.8469, 0.5 → 0.8669. All 19 non-optimal final checkpoints are SARSA runs (N=50 α=0.5: 5; N=100 α=0.3: 3; N=100 α=0.5: 11). These are descriptive differences: there is no significance test, board sizes differ in budget and layout, and the study was not designed to rank algorithms.

## 5. Limitations

1. Notebook implementations unaudited; training not rerun.
2. Ten checkpoints per run: final optimality is a snapshot, not sustained convergence.
3. Five replicates and 30 boards, descriptive statistics only.
4. Ties are judged on stored Q values with a fixed tolerance; untried actions look like Q = 0 and visit counts were not recorded.
5. Censored runs carry conventional speed and stability values.
6. Lab runs (Arena) use other boards, budgets and a different convergence definition, so they are never comparable to the historical runs.
7. Random and Always-Roll-6 baselines are not part of the historical study.

## 6. Future work

Audit the notebook code; rerun a controlled subset of the protocol and compare with the stored results; more seeds and boards with proper statistics; denser checkpoints and a sustained-convergence measure; visit counts; matched Lab/historical protocols; expose the baselines in the Arena.

## 7. Hard questions and accurate answers

**Is 259/270 evidence of convergence?** No. It counts configurations whose five replicates were all optimal at one final checkpoint. 119 runs regressed after first becoming optimal.

**Why is mean M2 only 0.82 if 98.6% of runs are optimal?** Final optimality follows one greedy path from the start; M2 checks every eligible square, including ones off that path.

**Which algorithm is best?** The data do not establish that. Descriptively, SARSA has all 19 non-optimal finals and 102 of 119 regressions, but no test was run and the design is not controlled for ranking.

**Did you reproduce the experiments?** No. The stored results were exported and their metrics recomputed and matched against the original tables; training was not repeated.

**Could the notebook be wrong?** Yes. That is why the audit is listed as pending. The Lab implementation in `apps/api` is independent code written against the equations, and it is tested.

**Why do the metrics M1, M2, M3 barely differ?** Greedy ties are rare once Q values diverge, and M1/M2/M3 differ only through ties.

**What is the ε schedule?** Start 1.0, floor 0.05, stored decay rate 0.006/0.002/0.0012 by board size; the exact formula is in the unaudited notebook and not recorded in the dataset.

**Why γ = 1?** With a −1 cost per move the return is −(number of moves), so maximising return is exactly shortest path. For γ < 1 on a deterministic board the optimal moves are the same, and the app labels such runs exploratory.

**Why can BFS not be called an RL competitor?** It is given the rules and solves the board exactly; it is the yardstick.

**What happens at truncation?** The episode ends without being terminal, and the last update still bootstraps.

**Why is the Policy Explorer's agreement lower than the Arena's?** The Explorer counts ambiguous squares as zero; the Arena gives partial credit for ties.
