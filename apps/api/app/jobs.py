"""In-memory background training jobs for one local process (not a distributed queue)."""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from app.agents.trainer import TrainingConfig, train
from app.experiment import run_experiment
from app.engine.game import BoardConfig
from app.engine.solver import require_solvable

logger = logging.getLogger(__name__)
ACTIVE = ("queued", "running")
MAX_ACTIVE, MAX_KEPT, WINDOW = 10, 50, 100


class QueueFull(Exception):
    pass


class _Cancelled(Exception):
    pass


class JobManager:
    def __init__(self):
        # One worker: jobs run in order, so their durations are not inflated by each other.
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="training")
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}

    def submit(self, board: BoardConfig, board_id: str | None, algorithm: str, config: TrainingConfig) -> dict:
        require_solvable(board)
        job_id = str(uuid4())
        job = {
            "job_id": job_id, "status": "queued", "algorithm": algorithm, "board_id": board_id,
            "episode": 0, "total_episodes": config.episodes, "elapsed_seconds": 0.0,
            "metrics": None, "error": None,
            "_cancel": threading.Event(), "_started": None, "_result": None, "_run": None,
        }
        with self._lock:
            if sum(j["status"] in ACTIVE for j in self._jobs.values()) >= MAX_ACTIVE:
                raise QueueFull(f"At most {MAX_ACTIVE} jobs can be queued or running.")
            finished = [k for k, j in self._jobs.items() if j["status"] not in ACTIVE]
            for old in finished[: max(0, len(finished) - MAX_KEPT + 1)]:
                del self._jobs[old]
            self._jobs[job_id] = job
        self._pool.submit(self._run, job, board, config)
        return self.status(job_id)

    def _run(self, job: dict, board: BoardConfig, config: TrainingConfig) -> None:
        with self._lock:
            if job["_cancel"].is_set():
                return
            job["status"], job["_started"] = "running", time.perf_counter()
        recent: list[dict] = []
        totals = {"successful": 0, "truncated": 0}
        latest_checkpoint = None

        def on_progress(info: dict) -> None:
            nonlocal latest_checkpoint
            if job["_cancel"].is_set():
                raise _Cancelled
            recent.append(info)
            del recent[:-WINDOW]
            totals["successful" if info["success"] else "truncated"] += 1
            latest_checkpoint = info["checkpoint"] or latest_checkpoint
            metrics = {
                **totals,
                "window": len(recent),
                "recent_mean_reward": sum(e["reward"] for e in recent) / len(recent),
                "recent_success_rate": sum(e["success"] for e in recent) / len(recent),
                "latest_checkpoint": latest_checkpoint,
            }
            with self._lock:
                job["episode"], job["metrics"] = info["episode"], metrics

        try:
            run = run_experiment(board, job["board_id"], job["algorithm"], config, on_progress, trainer=train)
            result = {"job_id": job["job_id"], **run["result"]}
            outcome = {"status": "completed", "_result": result, "_run": run}
        except _Cancelled:
            outcome = {"status": "cancelled"}
        except Exception:
            logger.exception("Training job %s failed", job["job_id"])
            outcome = {"status": "failed", "error": "Training failed because of an internal error. See the server log."}
        with self._lock:
            job["elapsed_seconds"] = time.perf_counter() - job["_started"]
            if job["_cancel"].is_set():  # cancelled during the final evaluation
                outcome = {"status": "cancelled"}
            if outcome["status"] == "completed":
                outcome["_result"]["duration_seconds"] = job["elapsed_seconds"]
            job.update(outcome)

    def restore(self, result: dict) -> dict:
        """Register a finished result (loaded from a saved experiment) as a completed job."""
        job_id = str(uuid4())
        total = result["config"]["episodes"]
        job = {
            "job_id": job_id, "status": "completed", "algorithm": result["algorithm"], "board_id": result["board_id"],
            "episode": total, "total_episodes": total, "elapsed_seconds": result.get("duration_seconds", 0.0),
            "metrics": None, "error": None, "_cancel": threading.Event(), "_started": None,
            "_result": {**result, "job_id": job_id}, "_run": None,
        }
        with self._lock:
            finished = [k for k, j in self._jobs.items() if j["status"] not in ACTIVE]
            for old in finished[: max(0, len(finished) - MAX_KEPT + 1)]:
                del self._jobs[old]
            self._jobs[job_id] = job
        return self.status(job_id)

    def run_for_saving(self, job_id: str) -> tuple[dict, dict | None]:
        with self._lock:
            job = self._find(job_id)
            return job["_result"], job.get("_run")

    def mark_saved(self, job_id: str, experiment_id: str) -> None:
        with self._lock:
            self._find(job_id)["_result"]["experiment_id"] = experiment_id

    def _find(self, job_id: str) -> dict:
        if job_id not in self._jobs:
            raise KeyError(f"Training job '{job_id}' was not found.")
        return self._jobs[job_id]

    def status(self, job_id: str) -> dict:
        with self._lock:
            job = self._find(job_id)
            view = {k: v for k, v in job.items() if not k.startswith("_")}
            if job["status"] == "running":
                view["elapsed_seconds"] = time.perf_counter() - job["_started"]
            return view

    def result(self, job_id: str) -> dict | None:
        with self._lock:
            return self._find(job_id)["_result"]

    def cancel(self, job_id: str) -> dict:
        with self._lock:
            job = self._find(job_id)
            if job["status"] in ACTIVE:
                job["_cancel"].set()
                if job["status"] == "queued":
                    job["status"] = "cancelled"
        return self.status(job_id)

    def cancel_all(self) -> None:
        with self._lock:
            ids = list(self._jobs)
        for job_id in ids:
            self.cancel(job_id)


job_manager = JobManager()
