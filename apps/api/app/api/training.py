from fastapi import APIRouter, HTTPException, Query

from app.agents.trainer import TrainingConfig
from app.analytics.benchmark import array_from_q_table, rollout
from app.analytics.policy import analyze_policy
from app.engine.boards import DEMO_BOARDS
from app.engine.game import BoardConfig
from app.jobs import QueueFull, job_manager
from app.schemas.training import TrainingJobRequest

router = APIRouter(prefix="/api/v1/training/jobs", tags=["training"])


def _lookup(method, job_id: str):
    try:
        return method(job_id)
    except KeyError as error:
        raise HTTPException(404, str(error.args[0])) from error


@router.post("", status_code=202)
def create_job(request: TrainingJobRequest):
    try:
        if request.board_id is None:
            board = BoardConfig(**request.board.model_dump())
        elif request.board_id in DEMO_BOARDS:
            board = DEMO_BOARDS[request.board_id]
        else:
            raise HTTPException(404, f"Unknown board_id '{request.board_id}'.")
        config = TrainingConfig(**request.model_dump(exclude={"board_id", "board", "algorithm"}))
        return job_manager.submit(board, request.board_id, request.algorithm, config)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except QueueFull as error:
        raise HTTPException(429, str(error)) from error


@router.get("/{job_id}")
def get_job(job_id: str):
    return _lookup(job_manager.status, job_id)


@router.get("/{job_id}/result")
def get_result(job_id: str):
    result = _lookup(job_manager.result, job_id)
    if result is None:
        status = job_manager.status(job_id)["status"]
        raise HTTPException(409, f"No result: the job is {status}.")
    return result


@router.get("/{job_id}/policy")
def get_policy(job_id: str):
    result = get_result(job_id)  # same 404 and 409 errors
    board = BoardConfig(**result["board"])
    keys = ("algorithm", "board_id", "board", "minimum_moves", "policy_agreement", "exploratory")
    return {
        "job_id": job_id, **{k: result[k] for k in keys},
        "episodes": result["config"]["episodes"], "seed": result["seed"],
        "states": analyze_policy(board, result["q_table"]),
    }


@router.get("/{job_id}/rollout")
def get_rollout(job_id: str, seed: int = Query(0, ge=0, le=2**32 - 1), max_steps: int = Query(500, ge=1, le=10_000)):
    """One greedy episode of the trained agent, with the Q-values behind every decision."""
    result = get_result(job_id)  # same 404 and 409 errors
    board = BoardConfig(**result["board"])
    return {"job_id": job_id, "algorithm": result["algorithm"], "board_id": result["board_id"],
            **rollout(board, array_from_q_table(result["q_table"]), seed, max_steps)}


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str):
    return _lookup(job_manager.cancel, job_id)
