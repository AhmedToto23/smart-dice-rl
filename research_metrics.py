"""Historical research metrics, ported from smart-dice-rl-development.ipynb.

Reads only the R1 dataset. Independent of the web application. Cell numbers are JSON cell indexes.
"""
import json
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

import export_results as r1  # used only for its hash verification and board hash

DATA = Path(__file__).parent / "data" / "v1"
TIE_TOL = 1e-12      # greedy ties (cell 16)
OPTIMAL_TOL = 1e-9   # "optimal checkpoint" (cell 37)
CELL = ["n", "algorithm", "alpha"]
BOARD = ["n", "board_seed", "algorithm", "alpha"]


def load_dataset(data: Path = DATA) -> dict:
    """Refuse to load a dataset whose files or boards do not match the manifest."""
    problems = r1.verify(data)
    if problems:
        raise ValueError(f"Dataset integrity check failed: {problems}")
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    boards = {b["board_id"]: b for b in json.loads((data / "boards.json").read_text(encoding="utf-8"))["boards"]}
    for board_id, board in boards.items():
        if r1.board_hash(board) != manifest["board_sha256"][board_id]:
            raise ValueError(f"Board hash mismatch: {board_id}")
    runs = pd.read_csv(data / "runs.csv", float_precision="round_trip")
    if {str(i): b for i, b in zip(runs.run_id, runs.board_id)} != manifest["run_to_board"]:
        raise ValueError("Run-to-board mapping differs from the manifest.")
    with np.load(data / "q_tables.npz", allow_pickle=False) as z:
        q_tables = {int(k[2:]): z[k] for k in z.files}
    checkpoints = pd.read_csv(data / "checkpoints.csv.gz", float_precision="round_trip")
    return {"boards": boards, "runs": runs, "checkpoints": checkpoints, "q_tables": q_tables}


# ---------------------------------------------------------------- policy metrics (cell 23)

def legal_actions(n: int, state: int) -> list[int]:
    return [a for a in range(1, 7) if state + a <= n]


def greedy_actions(q_row, legal: list[int]) -> list[int]:
    if not legal:
        raise ValueError("A state without legal actions has no greedy action.")
    values = [float(q_row[a - 1]) for a in legal]
    if not np.isfinite(values).all():
        raise ValueError("Non-finite Q-value for a legal action.")
    best = max(values)
    return [a for a, v in zip(legal, values) if v >= best - TIE_TOL]


def eligible_states(n: int, snakes: dict, ladders: dict) -> tuple[dict, list[int]]:
    """Return ({state in S: BFS-optimal actions}, dead-end states).

    S = squares reachable from 1, except N and snake heads / ladder bottoms, that can still reach N.
    """
    jump = {**ladders, **snakes}

    def moves(s):
        return [(a, jump.get(s + a, s + a)) for a in legal_actions(n, s)]

    reachable, stack = {1}, [1]
    while stack:
        s = stack.pop()
        for _, t in moves(s) if s != n else []:
            if t not in reachable:
                reachable.add(t)
                stack.append(t)

    parents: dict[int, list[int]] = {}
    for s in range(1, n):
        for _, t in moves(s):
            parents.setdefault(t, []).append(s)
    distance, queue = {n: 0}, deque([n])
    while queue:
        t = queue.popleft()
        for s in parents.get(t, []):
            if s not in distance:
                distance[s] = distance[t] + 1
                queue.append(s)

    occupiable = [s for s in sorted(reachable) if s != n and s not in jump]
    optimal = {s: [a for a, t in moves(s) if distance.get(t) == distance[s] - 1]
               for s in occupiable if s in distance}
    return optimal, [s for s in occupiable if s not in distance]


def policy_metrics(q, n: int, snakes: dict, ladders: dict) -> dict:
    """M1, M2, M3 and the stored oracle bookkeeping. Undefined values are NaN."""
    q = np.asarray(q, dtype=float)
    if q.shape != (n + 1, 6):
        raise ValueError(f"Q-table shape {q.shape} does not match a board of size {n}.")
    optimal, dead = eligible_states(n, snakes, ladders)
    sizes, hits = [], []
    for state, good in optimal.items():
        greedy = greedy_actions(q[state], legal_actions(n, state))
        sizes.append(len(greedy))
        hits.append(len(set(greedy) & set(good)))
    k, nan = len(sizes), float("nan")
    return {
        "n_evaluated": k,
        "n_dead_end_states": len(dead),
        "frac_states_all_greedy_optimal": sum(h == g for g, h in zip(sizes, hits)) / k if k else nan,   # M1
        "mean_optimal_choice_prob": float(np.mean([h / g for g, h in zip(sizes, hits)])) if k else nan,  # M2
        "frac_greedy_actions_optimal": sum(hits) / sum(sizes) if k else nan,                             # M3
        "n_states_no_optimal_greedy": sum(h == 0 for h in hits),
        "n_states_with_ties": sum(g > 1 for g in sizes),
        "n_states_mixed_ties": sum(0 < h < g for g, h in zip(sizes, hits)),
    }


def all_policy_metrics(dataset: dict) -> pd.DataFrame:
    rows = []
    for run in dataset["runs"].itertuples():
        board = dataset["boards"][run.board_id]
        metrics = policy_metrics(dataset["q_tables"][run.run_id], board["n"],
                                 dict(board["snakes"]), dict(board["ladders"]))
        rows.append({"run_id": run.run_id, "m1": metrics["frac_states_all_greedy_optimal"],
                     "m2": metrics["mean_optimal_choice_prob"], "m3": metrics["frac_greedy_actions_optimal"],
                     **metrics})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- speed and stability (cells 37, 44)

def run_speed(checkpoints: pd.DataFrame, runs: pd.DataFrame) -> pd.DataFrame:
    """One row per run. A checkpoint is optimal if success is 1 and the gap is 0 (NaN gap is not optimal)."""
    rows = []
    for run_id, g in checkpoints.sort_values(["run_id", "episode"]).groupby("run_id"):
        episodes = g.episode.to_numpy()
        opt = ((g.success_rate >= 1 - OPTIMAL_TOL) & (g.gap_moves.abs() <= OPTIMAL_TOL)).to_numpy()
        first = int(opt.argmax()) if opt.any() else None
        bad = np.where(~opt)[0]
        stable = np.nan if len(bad) and bad[-1] == len(opt) - 1 else episodes[bad[-1] + 1 if len(bad) else 0]
        rows.append({
            "run_id": run_id,
            "never_optimal": first is None,
            "optimal_at_first_checkpoint": bool(opt[0]),
            "optimal_at_final_checkpoint": bool(opt[-1]),
            "first_optimal_episode": np.nan if first is None else episodes[first],
            "stable_from_episode": stable,
            # Research definition: a never-optimal run has 0 regressions.
            "n_regressions": 0 if first is None else int((~opt[first:]).sum()),
        })
    meta = runs[["run_id", *BOARD, "replicate", "n_episodes"]]
    out = pd.DataFrame(rows).merge(meta, on="run_id", validate="1:1")
    out["first_optimal_frac"] = out.first_optimal_episode / out.n_episodes  # NaN if censored
    out["censored"] = out.never_optimal
    out["first_optimal_frac_censored"] = out.first_optimal_frac.fillna(1.0)  # right-censored at the budget
    return out


def censoring_counts(speed: pd.DataFrame) -> pd.DataFrame:
    return speed.groupby(CELL).agg(runs=("run_id", "size"), never_optimal=("never_optimal", "sum"),
                                   optimal_at_first_checkpoint=("optimal_at_first_checkpoint", "sum")).reset_index()


# ---------------------------------------------------------------- cells and curves (cells 37, 44, 53)

def board_means(run_frame: pd.DataFrame, value: str) -> pd.DataFrame:
    """Level 2: one value per board and configuration (mean over replicates, undefined values skipped)."""
    return run_frame.groupby(BOARD)[value].agg(value="mean", n_replicates="size", n_valid="count").reset_index()


def cell_summary(run_frame: pd.DataFrame, value: str) -> pd.DataFrame:
    """Level 3: across boards. sd_boards is the sample SD (ddof=1) of board means."""
    return board_means(run_frame, value).groupby(CELL).value.agg(
        mean="mean", sd_boards="std", min="min", max="max", n_boards="count").reset_index()


def _strict_mean(values: pd.Series) -> float:
    array = values.to_numpy(dtype=float)
    return np.nan if np.isnan(array).any() else float(array.mean())


def board_curves(checkpoints: pd.DataFrame, runs: pd.DataFrame) -> pd.DataFrame:
    data = checkpoints.merge(runs[["run_id", *BOARD]], on="run_id", how="left", validate="many_to_one")
    return data.groupby([*BOARD, "episode"], as_index=False).agg(
        gap_moves=("gap_moves", _strict_mean),  # undefined if ANY replicate is undefined
        mean_moves=("mean_moves", "mean"), success_rate=("success_rate", "mean"), n_replicates=("run_id", "size"))


def t_quantile_975(df: int) -> float:
    """Student t 97.5% quantile for integer df (closed-form CDF, Abramowitz & Stegun 26.7.3-4)."""
    def two_sided(t):
        theta = np.arctan(t / np.sqrt(df))
        c2 = np.cos(theta) ** 2
        term = np.cos(theta) if df % 2 else 1.0
        total = 0.0
        for k in range(1 if df % 2 else 0, df - 1, 2):
            total += term
            term *= c2 * (k + 1) / (k + 2)
        if df % 2:
            return 2 / np.pi * (theta + np.sin(theta) * total)
        return np.sin(theta) * total

    low, high = 0.0, 1000.0
    for _ in range(200):
        mid = (low + high) / 2
        low, high = (mid, high) if two_sided(mid) < 0.95 else (low, mid)
    return (low + high) / 2


def curve_summary(curves: pd.DataFrame) -> pd.DataFrame:
    out = curves.groupby([*CELL, "episode"]).agg(
        mean_gap=("gap_moves", "mean"), sd_gap=("gap_moves", "std"), n_valid_boards=("gap_moves", "count"),
        total_boards=("board_seed", "nunique"), mean_success=("success_rate", "mean"),
        mean_moves=("mean_moves", "mean")).reset_index()
    enough = out.n_valid_boards >= 2
    out["se_gap"] = (out.sd_gap / np.sqrt(out.n_valid_boards)).where(enough)
    out["ci95"] = [t_quantile_975(int(k) - 1) * se if k >= 2 else np.nan
                   for k, se in zip(out.n_valid_boards, out.se_gap)]
    return out


def run_curve(checkpoints: pd.DataFrame, run_id: int) -> pd.DataFrame:
    """Level 1: one training run's greedy-evaluation history."""
    out = checkpoints[checkpoints.run_id == run_id].sort_values("episode")
    if out.empty:
        raise KeyError(f"Unknown run_id {run_id}")
    return out.reset_index(drop=True)


def compare(summary: pd.DataFrame, n: int, value: str, by: str, **fixed) -> pd.DataFrame:
    """Episode x alpha (or x algorithm) table, holding the other factor fixed. Nothing is pooled."""
    other = {"alpha": "algorithm", "algorithm": "alpha"}[by]
    if set(fixed) != {other}:
        raise ValueError(f"Fix exactly '{other}' when comparing by {by}.")
    rows = summary[(summary.n == n) & (summary[other] == fixed[other])]
    return rows.pivot(index="episode", columns=by, values=value)


def training_curves(data: Path, runs: pd.DataFrame, n_bins: int = 25) -> pd.DataFrame:
    """Binned TRAINING return (includes exploration; not greedy performance), per cell (cell 37)."""
    frames = []
    with np.load(data / "curves.npz", allow_pickle=False) as z:
        for n in (30, 50, 100):
            ids, steps = z[f"n{n}_run_id"], z[f"n{n}_steps"]
            episodes = steps.shape[1]
            bins = (np.arange(episodes) * n_bins) // episodes
            values = np.stack([-steps[:, bins == b].mean(axis=1) for b in range(n_bins)], axis=1)
            middle = [np.arange(1, episodes + 1)[bins == b].mean() for b in range(n_bins)]
            frames.append(pd.DataFrame({"run_id": np.repeat(ids, n_bins), "bin": np.tile(np.arange(n_bins), len(ids)),
                                        "episode": np.tile(middle, len(ids)), "value": values.ravel()}))
    per_run = pd.concat(frames).merge(runs[["run_id", *CELL]], on="run_id", validate="many_to_one")
    return per_run.groupby([*CELL, "bin"]).agg(episode=("episode", "mean"), mean=("value", "mean"),
                                               std=("value", "std"), n_runs=("run_id", "nunique")).reset_index()


def research_tables(dataset: dict) -> dict:
    runs, cp = dataset["runs"], dataset["checkpoints"]
    primary = all_policy_metrics(dataset).merge(runs[["run_id", *BOARD]], on="run_id", validate="1:1")
    speed = run_speed(cp, runs)
    curves = board_curves(cp, runs)
    summary = curve_summary(curves)
    coverage = summary[[*CELL, "episode", "n_valid_boards", "total_boards"]].copy()
    coverage["n_undefined_boards"] = coverage.total_boards - coverage.n_valid_boards
    return {
        "final_analysis_primary_by_cell": cell_summary(primary, "m2"),
        "final_analysis_speed_by_cell": cell_summary(speed, "first_optimal_frac_censored"),
        "final_analysis_stability_by_cell": cell_summary(speed, "n_regressions"),
        "final_analysis_speed_censoring": censoring_counts(speed),
        "learning_curve_board_level_strict": curves,
        "learning_curve_summary_corrected": summary,
        "learning_curve_board_coverage": coverage,
    }


if __name__ == "__main__":
    for name, table in research_tables(load_dataset()).items():
        print(f"{name}: {len(table)} rows")
