# R2 report: historical metrics engine

## Sources (JSON cell indexes)
23 policy metrics; 16 tie rule; 37 `learning_speed` and binned training curve; 44 censoring, `cell_summary`, stability; 53 strict curves.

## Tests
34 passed with the pickle (12 R1 + 22 R2); 28 passed and 6 skipped without it. Linux only; Windows not run.

## Agreement with original exports
| Table | Rows | Max absolute difference |
|---|---|---|
| primary, speed, stability by cell; speed censoring | 27 each | 0 |
| strict board-level curves | 2,700 | 0 |
| corrected curve summary (all columns except ci95) | 270 | 0 |
| board coverage | 270 | 0 |
| corrected curve summary, ci95 | 270 | 1.3e-10 (relative 2.5e-11) |

The eight stored oracle metrics reproduce within 1e-12 for all 1,350 runs.

## Discrepancies and caveats
1. **ci95** (not exact). Dividing exported ci95 by se_gap shows quantiles off by -2.6e-10 (df 1), +5e-11 (df 2) and -6e-11 (df 9) against this module. This module matches the exact df 1 and 2 closed forms to 2e-14. The cause is inferred to be the SciPy version used on Kaggle. The test allows relative 3e-11 for this column only.
2. **Never-optimal runs look perfectly stable** (research definition, kept). One run (1127: N100, SARSA, alpha 0.5) is counted as 0 regressions; excluding it moves that cell's stability mean from 1.8 to 1.875.
3. **Censored speed equals "first optimal at the last checkpoint"** (both 1.0). Use the `censored` flag to tell them apart.
4. **Stability and final optimality differ.** 119 runs regress at some point; 1,331 are optimal at the final checkpoint.
5. **Training-curve bins** have no exported reference. The function ports cell 37 (25 bins) and is checked against a direct computation only.

## Not reproduced
Stratum tables, contrasts and p-values, length trend and task checks. The algorithm implementation audit is still pending.

## Unchanged
The application, the R1 exporter, the R1 dataset and the R1 tests. No new dependency. The module imports the exporter only to call `verify` and `board_hash`.
