"""One experiment = train, evaluate on separate seeds, assess convergence. Used by the API jobs and the batch script."""
import time
from typing import Callable

from app.agents.trainer import TrainingConfig, train
from app.analytics.benchmark import assess_convergence, benchmark, default_eval_seeds, q_table_from_array
from app.engine.game import BoardConfig


def format_result(board: BoardConfig, board_id: str | None, raw: dict, bench: dict, convergence: dict) -> dict:
    history, training = raw["history"], raw["training"]
    successful = sum(e["success"] for e in history)
    return {
        "algorithm": raw["algorithm"],
        "board_id": board_id,
        "board_source": "demo" if board_id else "custom",
        "board": {"size": board.size, "snakes": board.snakes, "ladders": board.ladders},
        "config": raw["config"],
        "seed": raw["config"]["seed"],
        "exploratory": raw["exploratory"],
        "minimum_moves": raw["minimum_moves"],
        "training": {
            **training,
            "successful_episodes": successful,
            # An episode can only fail here by reaching the step limit.
            "failed_episodes": len(history) - successful,
            "truncated_episodes": len(history) - successful,
            "reward_history": [e["reward"] for e in history],
            "success_history": [e["success"] for e in history],
        },
        "checkpoints": raw["checkpoints"],
        "evaluation": raw["evaluation"],  # in-training greedy evaluation at the end of training
        "benchmark": bench,  # separate-seed evaluation against BFS and baselines
        "convergence": convergence,
        "policy_agreement": raw["policy_agreement"],
        "convergence_episode": raw["convergence_episode"],
        "experiment_id": None,
        "q_table": q_table_from_array(raw["q"], board.size),
    }


def run_experiment(board: BoardConfig, board_id: str | None, algorithm: str, config: TrainingConfig,
                   on_progress: Callable[[dict], None] | None = None, trainer=train) -> dict:
    started = time.perf_counter()
    raw = trainer(board, algorithm, config, on_progress)
    trained = time.perf_counter()
    bench = benchmark(board, raw["q"], default_eval_seeds(config.benchmark_seeds), config.eval_episodes, config.max_steps)
    convergence = assess_convergence(raw["checkpoints"], config.stable_checkpoints)
    result = format_result(board, board_id, raw, bench, convergence)
    result["duration_seconds"] = time.perf_counter() - started
    result["training_seconds"] = trained - started
    return {"result": result, "q": raw["q"], "snapshots": raw["q_snapshots"], "history": raw["history"]}
