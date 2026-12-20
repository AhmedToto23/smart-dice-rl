"""Read-only access to the historical research dataset through the R2 engine.

pandas and the research package are imported on first use, so the Interactive Lab
starts and works even if they or the dataset are unavailable.
"""
import importlib
import json
import logging
import sys
import threading
from functools import cached_property
from pathlib import Path

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[3]
RESEARCH_DIR = PROJECT_ROOT
RESEARCH_DATA = PROJECT_ROOT / "data" / "v1"


class ResearchUnavailable(Exception):
    """The message is safe to show to clients: no paths, no internals."""


def clean(value):
    """NumPy scalars to Python, NaN to None."""
    if value is None:
        return None
    value = value.item() if hasattr(value, "item") else value
    return None if isinstance(value, float) and value != value else value


def records(frame) -> list[dict]:
    return [{k: clean(v) for k, v in row.items()} for row in frame.to_dict("records")]


class Snapshot:
    """Immutable after loading. Hashes are verified once, when it is built."""

    def __init__(self, data: Path):
        if str(RESEARCH_DIR) not in sys.path:
            sys.path.append(str(RESEARCH_DIR))
        self.rm = rm = importlib.import_module("research_metrics")
        self.data = data
        dataset = rm.load_dataset(data)
        self.boards, self.q_tables = dataset["boards"], dataset["q_tables"]
        self.runs, self.checkpoints = dataset["runs"], dataset["checkpoints"]
        self.manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
        self.policy = rm.all_policy_metrics(dataset)
        self.speed = rm.run_speed(self.checkpoints, self.runs)
        self.board_curves = rm.board_curves(self.checkpoints, self.runs)
        self.summary = rm.curve_summary(self.board_curves)
        keep = ["run_id", "first_optimal_frac", "first_optimal_frac_censored", "censored", "n_regressions",
                "optimal_at_first_checkpoint", "optimal_at_final_checkpoint"]
        self.table = (self.runs[["run_id", "board_id", "n", "board_seed", "algorithm", "alpha", "replicate",
                                 "final_success_rate", "final_gap_moves"]]
                      .merge(self.policy[["run_id", "m1", "m2", "m3"]], on="run_id", validate="1:1")
                      .merge(self.speed[keep], on="run_id", validate="1:1"))

    @cached_property
    def training(self):
        """Binned training return. Reads the per-episode step arrays once, then keeps only the bins."""
        return self.rm.training_curves(self.data, self.runs)


_lock = threading.Lock()
_snapshot: Snapshot | None = None


def snapshot() -> Snapshot:
    """Load once. A failed load is not cached, so fixing the problem needs no restart."""
    global _snapshot
    with _lock:
        if _snapshot is None:
            try:
                _snapshot = Snapshot(RESEARCH_DATA)
            except ImportError as error:
                logger.exception("Research dependencies are missing")
                raise ResearchUnavailable("Research dependencies are not installed on the server.") from error
            except FileNotFoundError as error:
                logger.exception("Research data is missing")
                raise ResearchUnavailable("Historical research data is not available on the server.") from error
            except Exception as error:
                logger.exception("Research data failed to load")
                raise ResearchUnavailable("Historical research data failed its integrity or load check.") from error
        return _snapshot


def reset_cache() -> None:
    global _snapshot
    with _lock:
        _snapshot = None
