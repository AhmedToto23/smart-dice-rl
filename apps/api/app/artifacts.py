"""Versioned experiment artifacts.

Layout: <root>/<experiment_id>/experiment.json   metadata, hyperparameters, seeds, checkpoints, evaluation
                               arrays.npz        Q-table, Q-table per checkpoint, training curves
Arrays are stored without pickle and their SHA-256 is recorded in experiment.json and checked on load.
These are new Lab experiments; they are never part of the historical dataset in data/v1.
"""
import hashlib
import json
import os
import platform
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

SCHEMA_VERSION = 1
PROJECT_ROOT = Path(__file__).resolve().parents[3]
_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,100}$")


class ExperimentNotFound(KeyError):
    pass


class ExperimentCorrupt(ValueError):
    pass


def experiments_root() -> Path:
    override = os.environ.get("SMART_DICE_ARTIFACTS_DIR")
    return Path(override) if override else PROJECT_ROOT / "artifacts" / "experiments" / f"v{SCHEMA_VERSION}"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _directory(experiment_id: str, root: Path | None) -> Path:
    if not _ID.fullmatch(experiment_id or ""):
        raise ExperimentNotFound(f"Experiment '{experiment_id}' was not found.")
    return (root or experiments_root()) / experiment_id


def default_id(result: dict) -> str:
    board = result["board_id"] or "custom-" + hashlib.sha256(json.dumps(result["board"], sort_keys=True).encode()).hexdigest()[:8]
    return f"{board}-{result['algorithm'].replace('_', '-')}-seed{result['seed']}-ep{result['config']['episodes']}"


def save_experiment(result: dict, q: np.ndarray, snapshots: list, history: list[dict],
                    experiment_id: str | None = None, overwrite: bool = False, root: Path | None = None) -> dict:
    """result: the dict produced by app.experiment.run_experiment. Returns the stored metadata."""
    root = root or experiments_root()
    base = experiment_id or default_id(result)
    if not _ID.fullmatch(base):
        raise ValueError("Invalid experiment id.")
    chosen, counter = base, 1
    while (root / chosen).exists() and not overwrite:
        if experiment_id:
            raise FileExistsError(f"Experiment '{chosen}' already exists.")
        counter += 1
        chosen = f"{base}-{counter}"
    folder = root / chosen
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    arrays = folder / "arrays.npz"
    np.savez_compressed(
        arrays, q=q, snapshot_episodes=np.array([e for e, _ in snapshots], dtype=np.int64),
        snapshot_q=np.stack([m for _, m in snapshots]) if snapshots else np.zeros((0,) + q.shape),
        reward_history=np.array([e["reward"] for e in history], dtype=np.float64),
        moves_history=np.array([e["moves"] for e in history], dtype=np.int64),
        success_history=np.array([e["success"] for e in history], dtype=np.uint8),
    )
    meta = {k: v for k, v in result.items() if k not in ("q_table", "job_id")}
    meta["training"] = {k: v for k, v in result["training"].items() if k not in ("reward_history", "success_history")}
    meta.update({
        "schema_version": SCHEMA_VERSION, "experiment_id": chosen, "kind": "lab_experiment", "historical": False,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "training_seed": result["seed"], "eval_seeds": result["benchmark"]["eval_seeds"],
        "software": {"python": platform.python_version(), "numpy": np.__version__},
        "arrays_file": "arrays.npz", "arrays_sha256": _sha256(arrays),
    })
    (folder / "experiment.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def load_experiment(experiment_id: str, root: Path | None = None) -> tuple[dict, dict]:
    folder = _directory(experiment_id, root)
    manifest = folder / "experiment.json"
    if not manifest.is_file():
        raise ExperimentNotFound(f"Experiment '{experiment_id}' was not found.")
    try:
        meta = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ExperimentCorrupt("experiment.json is not valid JSON.") from error
    if meta.get("schema_version") != SCHEMA_VERSION:
        raise ExperimentCorrupt(f"Unsupported schema version {meta.get('schema_version')!r}.")
    try:  # JSON object keys are strings; board squares are integers
        meta["board"] = {"size": int(meta["board"]["size"]),
                         "snakes": {int(k): int(v) for k, v in meta["board"]["snakes"].items()},
                         "ladders": {int(k): int(v) for k, v in meta["board"]["ladders"].items()}}
    except (KeyError, TypeError, ValueError) as error:
        raise ExperimentCorrupt("The stored board is invalid.") from error
    arrays = folder / meta.get("arrays_file", "arrays.npz")
    if not arrays.is_file() or _sha256(arrays) != meta.get("arrays_sha256"):
        raise ExperimentCorrupt("arrays.npz is missing or does not match its recorded SHA-256.")
    with np.load(arrays, allow_pickle=False) as data:
        return meta, {k: data[k] for k in data.files}


def result_from_experiment(meta: dict, arrays: dict) -> dict:
    """Rebuild the same result structure that a finished training job returns."""
    from app.analytics.benchmark import q_table_from_array

    result = {k: v for k, v in meta.items() if k not in ("schema_version", "kind", "historical", "created_at", "training_seed",
                                                         "eval_seeds", "software", "arrays_file", "arrays_sha256")}
    result["training"] = {**meta["training"], "reward_history": arrays["reward_history"].tolist(),
                          "success_history": arrays["success_history"].astype(bool).tolist()}
    result["q_table"] = q_table_from_array(arrays["q"], meta["board"]["size"])
    result["experiment_id"] = meta["experiment_id"]
    return result


def summarize_meta(meta: dict) -> dict:
    agent = meta["benchmark"]["policies"]["agent"]
    return {
        "experiment_id": meta["experiment_id"], "created_at": meta["created_at"], "algorithm": meta["algorithm"],
        "board_id": meta["board_id"], "board_size": meta["board"]["size"], "episodes": meta["config"]["episodes"],
        "seed": meta["seed"], "alpha": meta["config"]["alpha"], "gamma": meta["config"]["gamma"],
        "success_rate": agent["success_rate"], "mean_moves": agent["mean_moves"], "optimality_gap": agent["optimality_gap"],
        "policy_agreement": meta["policy_agreement"], "verdict": meta["convergence"]["verdict"],
        "duration_seconds": meta.get("duration_seconds"),
    }


def list_experiments(root: Path | None = None) -> list[dict]:
    root = root or experiments_root()
    found = []
    if root.is_dir():
        for folder in sorted(root.iterdir()):
            try:
                found.append(summarize_meta(json.loads((folder / "experiment.json").read_text(encoding="utf-8"))))
            except (OSError, ValueError, KeyError):
                continue  # not an experiment folder, or unreadable: listed only when loadable
    return sorted(found, key=lambda e: e["created_at"], reverse=True)
