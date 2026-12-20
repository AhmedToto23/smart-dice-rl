import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import research_metrics as rm  # noqa: E402

REF = ROOT / "reference"
TABLES = sorted(p.stem for p in REF.glob("*.csv") if p.stem != "export_manifest")


@pytest.fixture(scope="module")
def data():
    return rm.load_dataset()


@pytest.fixture(scope="module")
def tables(data):
    return rm.research_tables(data)


def q_for(n, choices):
    """Legal dice get -5, the chosen greedy dice -1, illegal dice and row 0 NaN."""
    q = np.full((n + 1, 6), np.nan)
    for s in range(1, n):
        for a in rm.legal_actions(n, s):
            q[s, a - 1] = -1.0 if a in choices.get(s, []) else -5.0
    q[n] = 0
    return q


# Board of 7 squares without jumps: the only optimal die in state s is 7 - s.
def test_m1_m2_m3_are_distinct():
    q = q_for(7, {1: [1, 6], 2: [1], 3: [4], 4: [3], 5: [2], 6: [1]})
    m = rm.policy_metrics(q, 7, {}, {})
    assert m["frac_states_all_greedy_optimal"] == pytest.approx(4 / 6)
    assert m["mean_optimal_choice_prob"] == pytest.approx(4.5 / 6)
    assert m["frac_greedy_actions_optimal"] == pytest.approx(5 / 7)
    assert (m["n_states_with_ties"], m["n_states_mixed_ties"], m["n_states_no_optimal_greedy"]) == (1, 1, 1)


def test_tie_tolerance():
    row = [-1.0, -1.0 - 5e-13, -1.0 - 5e-12, -9, -9, -9]
    assert rm.greedy_actions(row, [1, 2, 3]) == [1, 2]


def test_untried_actions_are_not_automatically_optimal():
    q = q_for(7, {s: [7 - s] for s in range(1, 7)})
    q[1, :5] = 0.0  # five never-updated, non-optimal dice are now the maximum
    m = rm.policy_metrics(q, 7, {}, {})
    assert m["frac_states_all_greedy_optimal"] == pytest.approx(5 / 6)
    assert m["n_states_no_optimal_greedy"] == 1
    q[1] = 0.0  # fully untrained row: chance-level credit only
    assert rm.policy_metrics(q, 7, {}, {})["mean_optimal_choice_prob"] == pytest.approx((5 + 1 / 6) / 6)


def test_invalid_actions():
    row = [-2.0, -1.0, 99.0, np.nan, np.nan, np.nan]
    assert rm.greedy_actions(row, [1, 2]) == [2]
    with pytest.raises(ValueError):
        rm.greedy_actions(row, [1, 4])
    with pytest.raises(ValueError):
        rm.greedy_actions(row, [])
    with pytest.raises(ValueError):
        rm.policy_metrics(np.zeros((5, 6)), 7, {}, {})


def test_dead_end_and_unreachable_states():
    # 2 -> 20 leads behind six snake heads (dead end); 3 -> 30 jumps over them; 27-29 are unreachable.
    snakes, ladders = {s: 14 for s in range(21, 27)}, {2: 20, 3: 30}
    optimal, dead = rm.eligible_states(32, snakes, ladders)
    assert dead == list(range(4, 21))  # nothing below the barrier can finish
    assert sorted(optimal) == [1, 30, 31]
    q = q_for(32, {s: a for s, a in optimal.items()})
    m = rm.policy_metrics(q, 32, snakes, ladders)
    assert (m["n_dead_end_states"], m["n_evaluated"], m["mean_optimal_choice_prob"]) == (17, len(optimal), 1.0)


def test_no_eligible_state_is_nan():
    m = rm.policy_metrics(q_for(10, {}), 10, {s: 2 for s in range(4, 10)}, {})
    assert m["n_evaluated"] == 0 and np.isnan(m["mean_optimal_choice_prob"])


def synthetic(patterns):
    """patterns: per run, a string of checkpoints: O optimal, x gap 1, f no success, p gap 0 but success .9."""
    values = {"O": (1.0, 0.0), "x": (1.0, 1.0), "f": (0.0, np.nan), "p": (0.9, 0.0)}
    cp = pd.DataFrame([{"run_id": i, "episode": 100 * (k + 1), "success_rate": values[c][0], "gap_moves": values[c][1],
                        "mean_moves": 3.0} for i, p in enumerate(patterns) for k, c in enumerate(p)])
    runs = pd.DataFrame([{"run_id": i, "n": 30, "board_seed": 1, "algorithm": "SARSA", "alpha": 0.1,
                          "replicate": i, "n_episodes": 100 * len(p)} for i, p in enumerate(patterns)])
    return cp, runs


def test_speed_censoring_and_stability():
    cp, runs = synthetic(["OOOO", "xOxO", "ffpx", "xxxO", "OOOx"])
    s = rm.run_speed(cp, runs).set_index("run_id")
    assert s.first_optimal_frac.tolist()[:2] == [0.25, 0.5] and np.isnan(s.first_optimal_frac[2])
    assert s.first_optimal_frac_censored.tolist() == [0.25, 0.5, 1.0, 1.0, 0.25]
    assert s.censored.tolist() == [False, False, True, False, False]  # run 3 is optimal at the end, not censored
    assert s.n_regressions.tolist() == [0, 1, 0, 0, 1]
    assert s.stable_from_episode.isna().tolist() == [False, False, True, False, True]
    assert rm.cell_summary(s.reset_index(), "n_regressions")["mean"].iloc[0] == pytest.approx(2 / 5)


def test_curve_aggregation_is_strict_on_gap_only():
    cp, runs = synthetic(["xx", "xf"])
    curves = rm.board_curves(cp, runs)
    assert curves.gap_moves.tolist()[0] == 1 and np.isnan(curves.gap_moves.iloc[1])
    assert curves.mean_moves.tolist() == [3, 3] and curves.success_rate.tolist() == [1, 0.5]
    summary = rm.curve_summary(curves)
    assert summary.n_valid_boards.tolist() == [1, 0] and summary.ci95.isna().all()


def test_t_quantiles_match_exact_closed_forms():
    assert rm.t_quantile_975(1) == pytest.approx(np.tan(0.475 * np.pi), rel=1e-13)
    assert rm.t_quantile_975(2) == pytest.approx(0.95 * np.sqrt(2 / (1 - 0.95**2)), rel=1e-13)


def test_all_stored_oracle_metrics_reproduce(data):
    got = rm.all_policy_metrics(data).set_index("run_id")
    stored = data["runs"].set_index("run_id")
    for name in got.columns.drop(["m1", "m2", "m3"]):
        assert np.abs(got[name] - stored.loc[got.index, f"oracle_{name}"]).max() <= 1e-12, name


def test_reference_files_are_the_original_exports():
    manifest = pd.read_csv(REF / "export_manifest.csv")
    hashes = {Path(f).stem: h for f, h in zip(manifest.file, manifest.sha256)}
    assert len(TABLES) == 7
    for name in TABLES:
        assert hashlib.sha256((REF / f"{name}.csv").read_bytes()).hexdigest() == hashes[name], name


@pytest.mark.parametrize("name", TABLES)
def test_reproduces_exported_table(tables, name):
    expected = pd.read_csv(REF / f"{name}.csv", float_precision="round_trip")
    keys = [k for k in ["n", "board_seed", "algorithm", "alpha", "episode"] if k in expected]
    a = tables[name].sort_values(keys).reset_index(drop=True)
    b = expected.sort_values(keys).reset_index(drop=True)
    assert len(a) == len(b) and set(a.columns) == set(b.columns)
    if "ci95" in b:
        # The exported t quantiles (SciPy, on Kaggle) are off by up to 2.5e-11 relative at df 1, 2 and 9.
        # Ours match the exact closed forms, so this one column gets a matching tolerance.
        np.testing.assert_allclose(a.ci95, b.ci95, rtol=3e-11, atol=0, equal_nan=True)
        a, b = a.drop(columns="ci95"), b.drop(columns="ci95")
    pd.testing.assert_frame_equal(a[b.columns], b, check_exact=False, atol=1e-12, rtol=0,
                                  check_dtype=False, check_column_type=False)


def test_training_curves_match_direct_computation(data):
    out = rm.training_curves(rm.DATA, data["runs"])
    assert len(out) == 27 * 25 and (out.n_runs == 50).all()
    with np.load(rm.DATA / "curves.npz", allow_pickle=False) as z:
        ids, steps = z["n30_run_id"], z["n30_steps"]
    runs = data["runs"].set_index("run_id").loc[ids]
    mask = ((runs.algorithm == "SARSA") & (runs.alpha == 0.3)).to_numpy()
    row = out[(out.n == 30) & (out.algorithm == "SARSA") & (out.alpha == 0.3) & (out.bin == 0)]
    assert row["mean"].iloc[0] == pytest.approx(-steps[mask, :40].mean(), abs=1e-12)


def test_comparisons_and_individual_runs(data, tables):
    summary = tables["learning_curve_summary_corrected"]
    assert rm.compare(summary, 30, "mean_success", by="alpha", algorithm="SARSA").shape == (10, 3)
    assert rm.compare(summary, 50, "mean_gap", by="algorithm", alpha=0.5).shape == (10, 3)
    with pytest.raises(ValueError):
        rm.compare(summary, 30, "mean_gap", by="alpha")
    assert len(rm.run_curve(data["checkpoints"], int(data["runs"].run_id.iloc[0]))) == 10


def test_deterministic_and_independent_of_row_order(data, tables):
    shuffled = {**data, "runs": data["runs"].sample(frac=1, random_state=1),
                "checkpoints": data["checkpoints"].sample(frac=1, random_state=2)}
    again = rm.research_tables(shuffled)
    for name, table in tables.items():
        pd.testing.assert_frame_equal(table, again[name], check_exact=False, atol=1e-12, rtol=0)


def test_tampered_dataset_is_refused(tmp_path):
    import shutil

    copy = tmp_path / "v1"
    shutil.copytree(rm.DATA, copy)
    with open(copy / "boards.json", "ab") as handle:
        handle.write(b" ")
    with pytest.raises(ValueError, match="integrity"):
        rm.load_dataset(copy)
