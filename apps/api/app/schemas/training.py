from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.game import BoardConfigRequest


class TrainingJobRequest(BaseModel):
    """Give exactly one of board_id (a demo board) or board. Upper limits protect the local server."""

    model_config = ConfigDict(extra="forbid")

    board_id: str | None = None
    board: BoardConfigRequest | None = None
    algorithm: Literal["q_learning", "sarsa", "expected_sarsa"]
    alpha: float = Field(0.1, gt=0, le=1)
    gamma: float = Field(1.0, gt=0, le=1)
    epsilon_start: float = Field(1.0, ge=0, le=1)
    epsilon_min: float = Field(0.05, ge=0, le=1)
    epsilon_decay: float = Field(0.995, gt=0, le=1)
    episodes: int = Field(2000, ge=1, le=50_000)
    max_steps: int = Field(500, ge=1, le=10_000)
    eval_episodes: int = Field(100, ge=1, le=1000)
    seed: int = Field(0, ge=0, le=2**32 - 1)
    benchmark_seeds: int = Field(10, ge=1, le=50)

    @model_validator(mode="after")
    def check(self):
        if (self.board_id is None) == (self.board is None):
            raise ValueError("Provide exactly one of board_id or board.")
        if self.epsilon_min > self.epsilon_start:
            raise ValueError("epsilon_min cannot exceed epsilon_start.")
        return self
