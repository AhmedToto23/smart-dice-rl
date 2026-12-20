"""GET-only API for historical research results."""
from enum import IntEnum
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.research_service import ResearchUnavailable, Snapshot, clean, records, snapshot
from app.schemas import research as s

router = APIRouter(prefix="/api/v1/research", tags=["historical research"],
                   responses={503: {"description": "Research data or dependencies unavailable"}})

DEFINITIONS = {
    "m1": "Share of eligible states where every greedy die is BFS-optimal. Denominator: eligible states.",
    "m2": "PRIMARY. Mean over eligible states of optimal greedy dice / greedy dice. Denominator: eligible states.",
    "m3": "Optimal greedy dice / all greedy dice, pooled. Denominator: greedy dice over eligible states.",
    "eligible_states": "Reachable, occupiable, non-goal squares that can still reach the goal. Ties within 1e-12.",
    "speed": "First checkpoint with success 1 and gap 0, as a fraction of the episode budget. Never = 1.0 (censored).",
    "stability": "Count of non-optimal checkpoints after the first optimal one; lower is better. Never optimal = 0.",
    "aggregation": "Replicates are averaged per board, then boards are summarized. Undefined values are skipped. "
                   "M2, speed and stability match exported tables; M1 and M3 use the same method with no export to compare.",
    "scope": "Historical notebook runs only. Not comparable with Arena runs or the Arena's 'converged at episode'.",
}
CURVE_NOTE = ("Greedy evaluation at checkpoints. Gap (moves above BFS) is undefined for a board if any replicate "
              "is; mean_gap covers n_valid_boards only.")
CELL = ["n", "algorithm", "alpha"]


class Size(IntEnum):
    N30 = 30
    N50 = 50
    N100 = 100



def load() -> Snapshot:
    try:
        return snapshot()
    except ResearchUnavailable as error:
        raise HTTPException(503, str(error)) from error


def narrow(frame, **filters):
    for column, value in filters.items():
        if value is None:
            continue
        keep = (frame[column] - value).abs() < 1e-9 if column == "alpha" else frame[column] == value
        frame = frame[keep]
    return frame


def run_row(data: Snapshot, run_id: int) -> dict:
    rows = data.table[data.table.run_id == run_id]
    if rows.empty:
        raise HTTPException(404, f"Historical run {run_id} was not found.")
    return records(rows)[0]


@router.get("/overview", response_model=s.Overview)
def overview():
    d = load()
    t, m = d.table, d.manifest
    cells = t.groupby([*CELL, "board_seed"]).optimal_at_final_checkpoint.all()
    return {
        "schema_version": m["schema_version"], "boards": len(d.boards), "runs": len(t),
        "algorithms": t.algorithm.nunique(), "learning_rates": t.alpha.nunique(),
        "checkpoints": len(d.checkpoints), "training_episodes": m["counts"]["training_episodes"],
        "final_success": {"runs_with_full_success": int((t.final_success_rate == 1).sum()),
                          "mean_success_rate": float(t.final_success_rate.mean())},
        "final_optimality": {"optimal_runs": int(t.optimal_at_final_checkpoint.sum()), "total_runs": len(t),
                             "board_configurations_all_replicates_optimal": int(cells.sum()),
                             "total_board_configurations": len(cells)},
        "m2_mean_over_runs": float(t.m2.mean()),
        "m2_by_board_size": {int(k): float(v) for k, v in t.groupby("n").m2.mean().items()},
        "convergence": {"never_optimal_runs": int(t.censored.sum()),
                        "runs_regressing_after_first_optimal": int((t.n_regressions > 0).sum()),
                        "mean_first_optimal_frac_censored": float(t.first_optimal_frac_censored.mean())},
        "provenance": {k: m["provenance"][k] for k in ("source_sha256", "notebook_sha256")} |
                      {"exported_at": m["exported_at"]},
    }


@router.get("/runs", response_model=s.RunPage)
def list_runs(
    n: Size | None = None, board_seed: int | None = None, algorithm: s.Algorithm | None = None,
    alpha: float | None = None, replicate: int | None = None, final_optimal: bool | None = None,
    censored: bool | None = None, regressed: bool | None = None,
    sort: Literal["run_id", "n", "board_seed", "algorithm", "alpha", "replicate", "m2",
                  "first_optimal_frac_censored", "n_regressions"] = "run_id",
    order: Literal["asc", "desc"] = "asc", page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
):
    frame = narrow(load().table, n=n, board_seed=board_seed, algorithm=algorithm, alpha=alpha, replicate=replicate,
                   optimal_at_final_checkpoint=final_optimal, censored=censored)
    if regressed is not None:
        frame = frame[(frame.n_regressions > 0) == regressed]
    keys = [sort] if sort == "run_id" else [sort, "run_id"]  # run_id breaks ties deterministically
    frame = frame.sort_values(keys, ascending=[order == "asc", True][: len(keys)])
    start = (page - 1) * page_size
    return {"total": len(frame), "page": page, "page_size": page_size,
            "items": records(frame.iloc[start:start + page_size])}


@router.get("/runs/{run_id}", response_model=s.RunDetail)
def get_run(run_id: int):
    d = load()
    row = run_row(d, run_id)
    full = records(d.runs[d.runs.run_id == run_id])[0]
    columns = d.manifest["columns"]
    return {"run": row, "configuration": {k: full[k] for k in columns["runs_source"]},
            "final_metrics": {k: full[k] for k in columns["final_source"]}}


@router.get("/runs/{run_id}/checkpoints", response_model=list[s.Checkpoint])
def get_checkpoints(run_id: int):
    d = load()
    run_row(d, run_id)
    return records(d.rm.run_curve(d.checkpoints, run_id))


@router.get("/runs/{run_id}/policy", response_model=s.Policy)
def get_policy(run_id: int):
    d = load()
    row = run_row(d, run_id)
    board = d.boards[row["board_id"]]
    n, q = board["n"], d.q_tables[run_id]
    digest = d.rm.r1.board_hash(board)
    if digest != d.manifest["board_sha256"][row["board_id"]] or q.shape != (n + 1, 6):
        raise HTTPException(503, "Historical research data failed its integrity or load check.")
    snakes, ladders = dict(board["snakes"]), dict(board["ladders"])
    optimal, dead = d.rm.eligible_states(n, snakes, ladders)
    states, greedy_total = [], 0
    for state in range(1, n):
        legal = d.rm.legal_actions(n, state)
        status = ("evaluated" if state in optimal else "dead_end" if state in dead
                  else "jump_start" if state in snakes or state in ladders else "unreachable")
        greedy = d.rm.greedy_actions(q[state], legal) if status in ("evaluated", "dead_end") else None
        greedy_total += len(greedy) if status == "evaluated" else 0
        states.append({"state": state, "status": status, "legal_actions": legal,
                       "greedy_actions": greedy, "optimal_actions": optimal.get(state)})
    return {"run": row, "board_id": row["board_id"], "board_sha256": digest,
            "q_table": [[clean(v) for v in line] for line in q], "states": states,
            "m1": row["m1"], "m2": row["m2"], "m3": row["m3"],
            "n_evaluated_states": len(optimal), "n_greedy_actions": greedy_total}


def board_meta(d: Snapshot, board: dict) -> dict:
    return {**board, "runs": int((d.table.board_id == board["board_id"]).sum())}


@router.get("/boards", response_model=list[s.BoardMeta])
def list_boards(n: Size | None = None):
    d = load()
    boards = sorted(d.boards.values(), key=lambda b: (b["n"], b["board_seed"]))
    return [board_meta(d, b) for b in boards if n is None or b["n"] == n]


@router.get("/boards/{board_id}", response_model=s.BoardDetail)
def get_board(board_id: str):
    d = load()
    if board_id not in d.boards:
        raise HTTPException(404, "Historical board was not found.")
    board = d.boards[board_id]
    if d.rm.r1.board_hash(board) != d.manifest["board_sha256"][board_id]:
        raise HTTPException(503, "Historical research data failed its integrity or load check.")
    return {**board_meta(d, board), "hash_verified": True}


@router.get("/metrics", response_model=s.MetricsResponse)
def metrics(n: Size | None = None, algorithm: s.Algorithm | None = None, alpha: float | None = None):
    d = load()
    table = narrow(d.table, n=n, algorithm=algorithm, alpha=alpha)
    if table.empty:
        return {"definitions": DEFINITIONS, "cells": []}
    values = {"m1": "m1", "m2": "m2", "m3": "m3", "speed": "first_optimal_frac_censored", "stability": "n_regressions"}
    stats = {name: {tuple(r[k] for k in CELL): r for r in records(d.rm.cell_summary(table, column))}
             for name, column in values.items()}
    counts = table.groupby(CELL).agg(
        runs=("run_id", "size"), censored_runs=("censored", "sum"),
        optimal_at_first_checkpoint=("optimal_at_first_checkpoint", "sum"),
        optimal_at_final_checkpoint=("optimal_at_final_checkpoint", "sum")).reset_index()
    cells = [{**row, **{name: by_cell[tuple(row[k] for k in CELL)] for name, by_cell in stats.items()}}
             for row in records(counts)]
    return {"definitions": DEFINITIONS, "cells": cells}


@router.get("/curves", response_model=s.SummaryCurves)
def summary_curves(n: Size | None = None, algorithm: s.Algorithm | None = None, alpha: float | None = None):
    return {"note": CURVE_NOTE + " Level: across boards (corrected strict summary).",
            "points": records(narrow(load().summary, n=n, algorithm=algorithm, alpha=alpha))}


@router.get("/curves/boards", response_model=s.BoardCurves)
def per_board_curves(n: Size, algorithm: s.Algorithm | None = None, alpha: float | None = None,
                     board_seed: int | None = None):
    frame = narrow(load().board_curves, n=n, algorithm=algorithm, alpha=alpha, board_seed=board_seed)
    return {"note": CURVE_NOTE + " Level: one board and configuration (replicates averaged).",
            "points": records(frame)}


@router.get("/curves/training", response_model=s.TrainingCurves)
def training_curves(n: Size, algorithm: s.Algorithm | None = None, alpha: float | None = None):
    return {"note": "Mean TRAINING return in 25 bins, including exploration; not greedy performance. "
                    "n_runs runs contribute. No exported reference table exists for these values.",
            "points": records(narrow(load().training, n=n, algorithm=algorithm, alpha=alpha))}
