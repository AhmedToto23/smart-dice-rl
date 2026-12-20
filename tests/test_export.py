"""Dataset tests always run. Fidelity tests need SMART_DICE_PKL = path to the original pickle."""
import json
import math
import os
import pickle
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import export_results as ex  # noqa: E402

DATA = Path(os.environ.get("RESEARCH_DATA", ROOT / "data" / "v1"))
PKL = os.environ.get("SMART_DICE_PKL")
needs_source = pytest.mark.skipif(not PKL, reason="SMART_DICE_PKL not set")
ORACLE = ["n_evaluated", "n_dead_end_states", "frac_states_all_greedy_optimal", "frac_greedy_actions_optimal",
          "n_states_no_optimal_greedy", "mean_optimal_choice_prob", "n_states_with_ties", "n_states_mixed_ties"]


def read_csv(name):
    return pd.read_csv(DATA / name, float_precision="round_trip")


@pytest.fixture(scope="module")
def data():
    boards = json.loads((DATA / "boards.json").read_text(encoding="utf-8"))["boards"]
    with np.load(DATA / "q_tables.npz", allow_pickle=False) as z:
        q = {int(k[2:]): z[k] for k in z.files}
    return {
        "manifest": json.loads((DATA / "manifest.json").read_text(encoding="utf-8")),
        "boards": {b["board_id"]: b for b in boards}, "board_list": boards,
        "runs": read_csv("runs.csv"), "cp": read_csv("checkpoints.csv.gz"), "q": q,
    }


@pytest.fixture(scope="module")
def source():
    return ex.load_source(Path(PKL))


def test_counts(data):
    assert len(data["board_list"]) == len(data["boards"]) == 30
    assert len(data["runs"]) == data["runs"].run_id.nunique() == 1350
    assert len(data["cp"]) == 13500
    assert len(data["q"]) == 1350
    assert data["manifest"]["counts"] == {"boards": 30, "runs": 1350, "checkpoints": 13500,
                                          "q_tables": 1350, "training_episodes": 4050000}


def test_references(data):
    runs, m = data["runs"], data["manifest"]
    assert set(data["q"]) == set(runs.run_id) == set(data["cp"].run_id)
    assert (data["cp"].groupby("run_id").size() == 10).all()
    for r in runs.itertuples():
        board = data["boards"][r.board_id]
        assert (board["n"], board["board_seed"]) == (r.n, r.board_seed)
        assert m["run_to_board"][str(r.run_id)] == r.board_id
    for board_id, board in data["boards"].items():
        assert ex.board_hash(board) == board["sha256"] == m["board_sha256"][board_id]


def test_q_dimensions_and_legal_mask(data):
    for r in data["runs"].itertuples():
        q = data["q"][r.run_id]
        assert q.shape == (r.n + 1, 6)
        legal = np.array([[s >= 1 and s + a <= r.n for a in range(1, 7)] for s in range(r.n + 1)])
        legal[r.n] = q[r.n] != 0  # the terminal row is stored as zeros
        assert np.isfinite(q[:r.n][legal[:r.n]]).all() and np.isnan(q[:r.n][~legal[:r.n]]).all()
        assert (q[r.n] == 0).all()


def solve(board):
    """Independent BFS and state set, following the notebook's evaluate_policy_vs_oracle."""
    n = board["n"]
    jump = {**dict(board["ladders"]), **dict(board["snakes"])}
    moves = lambda s: [(a, jump.get(s + a, s + a)) for a in range(1, 7) if s + a <= n]
    seen, stack = {1}, [1]
    while stack:
        s = stack.pop()
        for _, t in moves(s) if s != n else []:
            if t not in seen:
                seen.add(t)
                stack.append(t)
    dist, changed = {n: 0}, True
    while changed:
        changed = False
        for s in range(1, n):
            best = min((dist.get(t, math.inf) for _, t in moves(s)), default=math.inf) + 1
            if best < dist.get(s, math.inf):
                dist[s], changed = best, True
    occupiable = [s for s in sorted(seen) if s != n and s not in jump]
    optimal = {s: {a for a, t in moves(s) if dist.get(t) == dist[s] - 1} for s in occupiable if s in dist}
    return dist, occupiable, optimal


def oracle(q, occupiable, optimal, n):
    pairs = []
    for s, good in optimal.items():
        legal = [a for a in range(1, 7) if s + a <= n]
        best = max(q[s][a - 1] for a in legal)
        greedy = [a for a in legal if q[s][a - 1] >= best - 1e-12]
        pairs.append((len(greedy), len(set(greedy) & good)))
    k = len(pairs)
    return [k, len(occupiable) - k, sum(g == h for g, h in pairs) / k, sum(h for _, h in pairs) / sum(g for g, _ in pairs),
            sum(h == 0 for _, h in pairs), sum(h / g for g, h in pairs) / k,
            sum(g > 1 for g, _ in pairs), sum(0 < h < g for g, h in pairs)]


def test_eight_oracle_metrics(data):
    solved = {b: solve(v) for b, v in data["boards"].items()}
    for b, board in data["boards"].items():
        assert solved[b][0][1] == board["optimal_moves"]
    worst = 0.0
    for _, r in data["runs"].iterrows():
        _, occupiable, optimal = solved[r.board_id]
        got = oracle(data["q"][r.run_id], occupiable, optimal, r.n)
        worst = max(worst, *(abs(v - r[f"oracle_{name}"]) for name, v in zip(ORACLE, got)))
    assert worst <= 1e-12


def test_hashes_match_and_tampering_is_detected(tmp_path):
    assert ex.verify(DATA) == []
    copy = tmp_path / "copy"
    shutil.copytree(DATA, copy)
    with open(copy / "runs.csv", "ab") as handle:
        handle.write(b" ")
    assert ex.verify(copy) == ["hash mismatch: runs.csv"]


def test_loader_blocks_other_globals(tmp_path):
    bad = tmp_path / "bad.pkl"
    bad.write_bytes(pickle.dumps(os.getcwd))
    with pytest.raises(pickle.UnpicklingError, match="Blocked"):
        ex.load_source(bad)


@needs_source
def test_source_hash(data):
    assert ex.sha256_file(Path(PKL)) == data["manifest"]["provenance"]["source_sha256"] == ex.SOURCE_SHA256


@needs_source
def test_q_tables_equal_source(data, source):
    assert set(data["q"]) == set(source["q_tables"])
    for run_id, original in source["q_tables"].items():
        assert data["q"][run_id].dtype == original.dtype
        np.testing.assert_array_equal(data["q"][run_id], original)


def same(exported, original):
    pd.testing.assert_frame_equal(exported[list(original.columns)].reset_index(drop=True),
                                  original.reset_index(drop=True), check_exact=True, check_dtype=False, check_column_type=False)


@needs_source
def test_runs_final_metrics_and_checkpoints_equal_source(data, source):
    same(data["runs"], source["runs"])
    by_run = data["runs"].set_index("run_id").loc[source["final"].run_id].reset_index()
    same(by_run, source["final"])
    same(data["cp"], source["evaluation"])


@needs_source
def test_boards_equal_source(data, source):
    assert data["board_list"] == ex.board_records(source["boards"])
    for b, original in zip(data["board_list"], source["boards"].itertuples()):
        assert dict(b["snakes"]) == original.snakes and dict(b["ladders"]) == original.ladders


@needs_source
def test_every_training_episode_is_preserved(source):
    original = source["train"].set_index(["run_id", "episode"]).sort_index()
    frames = []
    with np.load(DATA / "curves.npz", allow_pickle=False) as z:
        for n in (30, 50, 100):
            ids, steps = z[f"n{n}_run_id"], z[f"n{n}_steps"]
            runs, episodes = steps.shape
            frames.append(pd.DataFrame({
                "run_id": np.repeat(ids, episodes), "episode": np.tile(np.arange(1, episodes + 1), runs),
                "epsilon": np.tile(z[f"n{n}_epsilon"], runs), "return": -steps.ravel().astype(float),
                "steps": steps.ravel(), "terminated": z[f"n{n}_terminated"].ravel(),
                "truncated": z[f"n{n}_truncated"].ravel()}))
    rebuilt = pd.concat(frames).set_index(["run_id", "episode"]).sort_index()
    pd.testing.assert_frame_equal(rebuilt, original, check_exact=True, check_dtype=False, check_index_type=False, check_column_type=False)


@needs_source
def test_two_exports_on_this_machine_are_byte_identical(tmp_path):
    for name in ("a", "b"):
        ex.export(Path(PKL), tmp_path / name)
    for name in ex.DATA_FILES:
        assert ex.sha256_file(tmp_path / "a" / name) == ex.sha256_file(tmp_path / "b" / name), name
