"""Saved Lab experiments. Separate from the read-only historical research API."""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app import artifacts
from app.analytics.benchmark import array_from_q_table, benchmark, default_eval_seeds, rollout
from app.engine.game import BoardConfig
from app.jobs import job_manager

router = APIRouter(prefix="/api/v1/experiments", tags=["experiments"])


class SaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: str


class EvaluateRequest(BaseModel):
    """Re-evaluate a saved Q-table without any training. Nothing is written."""
    model_config = ConfigDict(extra="forbid")
    eval_seeds: list[int] | None = Field(None, min_length=1, max_length=50)
    eval_episodes: int = Field(100, ge=1, le=1000)
    max_steps: int = Field(500, ge=1, le=10_000)


def _load(experiment_id: str):
    try:
        return artifacts.load_experiment(experiment_id)
    except artifacts.ExperimentNotFound as error:
        raise HTTPException(404, str(error.args[0])) from error
    except artifacts.ExperimentCorrupt as error:
        raise HTTPException(409, f"Experiment files failed validation: {error}") from error


@router.get("")
def list_saved():
    return {"experiments": artifacts.list_experiments()}


@router.post("", status_code=201)
def save(request: SaveRequest):
    try:
        result, run = job_manager.run_for_saving(request.job_id)
    except KeyError as error:
        raise HTTPException(404, str(error.args[0])) from error
    if result is None:
        raise HTTPException(409, "Only a completed training job can be saved.")
    if result.get("experiment_id"):  # already saved or loaded from disk: idempotent
        return _load(result["experiment_id"])[0]
    if run is None:
        raise HTTPException(409, "This job has no training data to save.")
    meta = artifacts.save_experiment(run["result"], run["q"], run["snapshots"], run["history"])
    job_manager.mark_saved(request.job_id, meta["experiment_id"])
    return meta


@router.get("/{experiment_id}")
def get_saved(experiment_id: str):
    return _load(experiment_id)[0]


@router.post("/{experiment_id}/load")
def load_into_lab(experiment_id: str):
    """Register the saved experiment as a completed job so Arena, Policy Explorer and replay can use it."""
    meta, arrays = _load(experiment_id)
    return {"experiment_id": experiment_id, "job": job_manager.restore(artifacts.result_from_experiment(meta, arrays))}


@router.post("/{experiment_id}/evaluate")
def evaluate_saved(experiment_id: str, request: EvaluateRequest):
    meta, arrays = _load(experiment_id)
    seeds = request.eval_seeds or default_eval_seeds(len(meta["eval_seeds"]))
    board = BoardConfig(**meta["board"])
    return benchmark(board, arrays["q"], seeds, request.eval_episodes, request.max_steps)


@router.get("/{experiment_id}/rollout")
def play_saved(experiment_id: str, seed: int = Query(0, ge=0, le=2**32 - 1), max_steps: int = Query(500, ge=1, le=10_000)):
    meta, arrays = _load(experiment_id)
    return {"experiment_id": experiment_id, "algorithm": meta["algorithm"], "board_id": meta["board_id"],
            **rollout(BoardConfig(**meta["board"]), arrays["q"], seed, max_steps)}
