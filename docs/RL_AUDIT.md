# RL implementation audit (Phase 1)

Scope: game environment, the three learners, masking, reward, terminal and truncation handling, training loop,
evaluation, BFS solver, persistence and the frontend/backend training integration. Code was read before it was changed;
this report was written before the fixes below were implemented. Verification was done in a Linux sandbox
(Python 3.12.3); the baseline test suite (84 backend tests) passed before any change.

## 1. Verified correct (no change needed)

| Requirement | Finding | Evidence |
|---|---|---|
| Start 1, goal N, dice 1 to 6, exact finish | Correct (`engine/game.py`) | `test_game.py` |
| Invalid actions masked, never selected | Correct. Greedy, epsilon-greedy and expected-value computations only see `valid` dice | `agents/policies.py`; new spy test `test_invalid_actions_are_never_executed` fails if any invalid die reaches `env.step` |
| One snake/ladder per move, no chaining | Correct | `test_game.py` |
| Reward -1 per valid move, including the last | Correct | `test_game.py`, rollout test (`total_reward == -moves`) |
| Q-Learning bootstraps with the maximum over **valid** next actions | Correct | hand-computed test (`Q = 5.5`; an invalid die with Q = 100 is ignored) |
| SARSA uses the next action actually selected by the behaviour policy | Correct: the action is chosen before the update and then executed | hand-computed test (`Q = 2.5`); `trainer.py` |
| Expected SARSA uses the expectation under the epsilon-greedy behaviour policy | Correct; tie handling matches the tie-breaking used for acting | hand-computed test (`Q = 5.2`) |
| Terminal states do not bootstrap | Correct (`future = 0.0 if terminal`) | `test_terminal_does_not_bootstrap`, `test_terminal_transition_ignores_next_state_values` |
| Truncation differs from success and still bootstraps | Correct: a step-limited episode is flagged unsuccessful and the last update bootstraps from a non-terminal state | `test_truncation_is_tracked_and_bootstraps` |
| Reproducible seeds | Correct: three independent streams (exploration, tie-breaking, evaluation) from `SeedSequence(seed)` | `test_learns_known_optimal_policy_reproducibly`, new `test_same_seed_reproduces_everything_but_the_clock` |
| BFS optimal solver | Correct (reverse BFS; optimal die = reaches distance d-1) | `test_solver.py` |
| Greedy evaluation does not learn | Correct: `evaluate` only reads Q | new test `test_evaluation_never_changes_the_q_table` |

I found **no mathematical or rule defect** in the three algorithms, the environment or the solver. Nothing in them was changed.

## 2. Gaps against this task (documented before fixing)

| # | Finding | Severity | Resolution |
|---|---|---|---|
| G1 | A trained agent was never evaluated against the Random and Always-Roll-6 baselines (both existed only as unit-tested functions) | High | `analytics/benchmark.py` evaluates the frozen agent, Random, Always-Roll-6 and the BFS oracle on identical terms |
| G2 | The evaluation seed was derived from the training seed (`SeedSequence(seed).spawn(3)[2]`), so there was no separate evaluation seed set | High | Final evaluation uses a fixed seed set (1,000,003 + i, ten by default) that does not depend on the training seed. The in-training checkpoint evaluation is unchanged and still seed-derived; it is a training diagnostic, not the reported evaluation |
| G3 | Nothing was persisted. Q-tables, seeds and curves lived in memory and disappeared on backend restart | High | Versioned artifacts (`artifacts.py`), hash-checked and loadable without retraining |
| G4 | No Q-table snapshot at checkpoints | Medium | The trainer returns a copy of Q at every checkpoint; stored in `arrays.npz` |
| G5 | The Arena labelled the stability criterion "Converged at episode". Its definition (greedy play optimal at the last 3 checkpoints in a row) shows sustained optimal play from square 1 on one evaluation, not convergence of the Q-table | Medium (wording) | Definition unchanged; labelled "Stable optimal from episode" and accompanied by a convergence assessment that separates four statements |
| G6 | The learned policy could not be watched playing | Medium | `rollout` endpoint and a replay panel in the Playground |
| G7 | Policy Explorer and Arena could not reopen a previous experiment after restart | Medium | `POST /experiments/{id}/load` registers a saved experiment as a completed job |

## 3. Observations (not defects)

* The game is deterministic once the die is chosen, so an evaluation seed only affects tie-breaking of the greedy agent and the Random baseline. Always-Roll-6 and the BFS oracle give identical results for every seed. This is why optimal greedy play is a statement about one trajectory.
* Policy agreement counts every action whose Q is exactly 0 as untried, which is valid because all rewards are -1 and Q starts at 0.
* `history` stores `success`; an unsuccessful episode is by construction a truncated one.
* Jobs and game sessions remain in memory. Persistence is now explicit (Save experiment).

## 4. Changes to rules or definitions

None. The game rules, rewards, algorithms, convergence criterion (>= 3 consecutive optimal checkpoints) and the historical metrics are unchanged. New: the `benchmark_seeds` setting (default 10), the convergence assessment fields and the artifact format.

## 5. Defect introduced and fixed during this work

My first persistence version failed to reload boards: JSON turns the integer snake/ladder squares into strings, which `BoardConfig` rejects. The round-trip API test caught it; boards are now normalised when an experiment is loaded.
