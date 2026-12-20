"""Schemas for HISTORICAL results. Null means undefined or not applicable, never zero."""
from typing import Literal

from pydantic import BaseModel, Field

Algorithm = Literal["Q-Learning", "SARSA", "Expected SARSA"]


class Stat(BaseModel):
    """Across boards: each board value is the mean of its replicates."""

    mean: float | None
    sd_boards: float | None = Field(description="Sample SD (ddof=1) of board values")
    min: float | None
    max: float | None
    n_boards: int


class Provenance(BaseModel):
    source_sha256: str
    notebook_sha256: str | None
    exported_at: str
    algorithm_audit: str = "pending"


class Overview(BaseModel):
    schema_version: str
    boards: int
    runs: int
    algorithms: int
    learning_rates: int
    checkpoints: int
    training_episodes: int
    final_success: dict[str, int | float] = Field(description="runs_with_full_success, mean_success_rate")
    final_optimality: dict[str, int] = Field(description="Runs and board-configurations optimal at the last checkpoint")
    primary_metric: str = "m2"
    m2_mean_over_runs: float
    m2_by_board_size: dict[int, float]
    convergence: dict[str, int | float]
    provenance: Provenance


class RunRow(BaseModel):
    run_id: int
    board_id: str
    n: int
    board_seed: int
    algorithm: Algorithm
    alpha: float
    replicate: int
    final_success_rate: float
    final_gap_moves: float | None
    m1: float
    m2: float = Field(description="Primary research metric")
    m3: float
    first_optimal_frac: float | None = Field(description="Fraction of episode budget; null if never optimal")
    first_optimal_frac_censored: float = Field(description="Never-optimal runs set to 1.0")
    censored: bool
    n_regressions: int = Field(description="Non-optimal checkpoints after the first optimal one; 0 if never optimal")
    optimal_at_first_checkpoint: bool
    optimal_at_final_checkpoint: bool


class RunPage(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[RunRow]


class RunDetail(BaseModel):
    run: RunRow
    configuration: dict[str, int | float | str | bool | None]
    final_metrics: dict[str, int | float | str | bool | None]


class Checkpoint(BaseModel):
    episode: int
    success_rate: float
    mean_moves: float | None
    mean_return: float | None
    gap_moves: float | None
    gap_pct: float | None
    n_eval_episodes: int


class BoardMeta(BaseModel):
    board_id: str
    n: int
    board_seed: int
    n_snakes: int
    n_ladders: int
    optimal_moves: int
    sha256: str
    runs: int


class BoardDetail(BoardMeta):
    snakes: list[tuple[int, int]]
    ladders: list[tuple[int, int]]
    hash_verified: bool


class CellMetrics(BaseModel):
    n: int
    algorithm: Algorithm
    alpha: float
    m1: Stat
    m2: Stat
    m3: Stat
    speed: Stat
    stability: Stat
    runs: int
    censored_runs: int
    optimal_at_first_checkpoint: int
    optimal_at_final_checkpoint: int


class MetricsResponse(BaseModel):
    primary_metric: str = "m2"
    definitions: dict[str, str]
    cells: list[CellMetrics]


class SummaryPoint(BaseModel):
    n: int
    algorithm: Algorithm
    alpha: float
    episode: int
    mean_gap: float | None
    sd_gap: float | None
    n_valid_boards: int
    total_boards: int
    mean_success: float
    mean_moves: float | None
    se_gap: float | None
    ci95: float | None


class BoardPoint(BaseModel):
    n: int
    board_seed: int
    algorithm: Algorithm
    alpha: float
    episode: int
    gap_moves: float | None
    mean_moves: float | None
    success_rate: float
    n_replicates: int


class TrainingPoint(BaseModel):
    n: int
    algorithm: Algorithm
    alpha: float
    bin: int
    episode: float
    mean: float
    std: float | None
    n_runs: int


class SummaryCurves(BaseModel):
    note: str
    points: list[SummaryPoint]


class BoardCurves(BaseModel):
    note: str
    points: list[BoardPoint]


class TrainingCurves(BaseModel):
    note: str
    points: list[TrainingPoint]


class PolicyState(BaseModel):
    state: int
    status: Literal["evaluated", "jump_start", "unreachable", "dead_end"]
    legal_actions: list[int]
    greedy_actions: list[int] | None
    optimal_actions: list[int] | None


class Policy(BaseModel):
    run: RunRow
    board_id: str
    board_sha256: str
    q_table: list[list[float | None]] = Field(description="[square][die-1]; null = illegal action or row 0")
    states: list[PolicyState]
    m1: float
    m2: float
    m3: float
    n_evaluated_states: int = Field(description="Denominator of M1 and M2")
    n_greedy_actions: int = Field(description="Denominator of M3")
