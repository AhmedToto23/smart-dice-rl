# R1 validation report

## Source
| Input | SHA-256 |
|---|---|
| final_results.pkl (175,487,812 bytes) | 7d11f40fd6aeb8fe4c72ffae7cffd5206745b46a6191950ad65552c77b61b4aa |
| smart-dice-rl-development_.ipynb (3,000,710 bytes) | 00df39cf86c392699423994be2edf1d820c570456a8bef642f63e528b5a855b6 |

The notebook was read as a file (cells at JSON index 16, 23, 27, 31, 32, 47, 49 and an outline), never executed or modified.
**Algorithm implementation audit: pending.** Board generation, updates, seeds and training were not audited.

## Result
12 of 12 tests passed on Linux (Python 3.12, numpy 2.5.4, pandas 3.0.6). Without the pickle, 6 pass and 6 are skipped. Windows: not yet run.

| Requirement | Test | Result |
|---|---|---|
| 30 boards, 1,350 runs, 13,500 checkpoints | test_counts | pass |
| Run -> board, Q -> run, board hashes | test_references | pass |
| Q shapes and legal-action NaN mask | test_q_dimensions_and_legal_mask | pass |
| Q values identical to pickle | test_q_tables_equal_source | pass |
| Eight oracle metrics within 1e-12, BFS minima | test_eight_oracle_metrics | pass |
| Run, final and checkpoint values identical | test_runs_final_metrics_and_checkpoints_equal_source | pass |
| Boards identical | test_boards_equal_source | pass |
| All 4,050,000 episodes preserved | test_every_training_episode_is_preserved | pass |
| Manifest hashes, tamper detection | test_hashes_match_and_tampering_is_detected | pass |
| Source hash; unsafe pickle blocked; determinism | 3 tests | pass |

The oracle test uses its own BFS, written from the notebook's evaluate_policy_vs_oracle, not the app's code.
Frame comparisons ignore the dtype of column labels and values' storage dtype; values, names and order are exact.

## Missing values
Preserved, never filled: runs.max_steps (no training cap); checkpoint and final values that are undefined with no successful episode; Q-table NaN cells. Counts are in manifest.json.

## M2 versus the two agreement implementations
Notebook (cell index 23): over reachable, occupiable, non-dead-end states S, G = greedy actions within 1e-12, O = BFS-optimal.
- M1 = mean of [G subset of O]
- M2 = mean of |G & O| / |G|   (primary)
- M3 = sum |G & O| / sum |G|

**Backend** `policy_agreement`, apps/api/app/analytics/metrics.py lines 21-31: mean of |G & O| / |G|. Same equation as M2; equal to the stored M2 on 1,350/1,350 tables. Shown in the Arena.

**Policy Explorer** headline "Strict agreement", apps/web/src/app/policy/page.tsx lines 97-98, using statuses from apps/api/app/analytics/policy.py `analyze_policy`: count(agree) / |S|, where agree = no legal action with Q exactly 0, and G subset of O. A mixed tie or an untried action is "ambiguous" and counts 0.
So it is M1 minus states having an untried action. On the historical tables it equals M1 on 1,339, is lower on 11 (higher on none), and equals M2 on 1,324 (largest gap 0.0435). The same page also prints the backend value in its explanatory text.

There is no contradiction: backend = M2, Explorer headline = a stricter M1. Neither was changed. Historical pages should label M1, M2 and M3 explicitly.

## Decisions
- curves.npz keeps every episode instead of a downsample.
- Runs and final metrics share runs.csv; their shared columns were checked identical first.
- The exporter stops on any inconsistency; it does not repair data.

## Not covered
No API or UI. Historical contrasts, p-values and analysis tables are not in the dataset (R2 recomputes metrics). Byte-identical output across operating systems is not promised.
