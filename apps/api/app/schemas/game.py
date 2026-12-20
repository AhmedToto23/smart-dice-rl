
from pydantic import BaseModel, Field


class BoardConfigRequest(BaseModel):
    """Configuration submitted by the frontend."""

    size: int = Field(ge=2, le=100)
    snakes: dict[int, int] = Field(default_factory=dict)
    ladders: dict[int, int] = Field(default_factory=dict)


class BoardConfigResponse(BaseModel):
    """Board configuration returned by the API."""

    size: int
    snakes: dict[int, int]
    ladders: dict[int, int]


class GameStartRequest(BaseModel):
    """Request to create a new game."""

    board: BoardConfigRequest


class GameStateResponse(BaseModel):
    """Current state of a game."""

    position: int
    done: bool
    valid_actions: list[int]
    action_mask: list[int]


class SolverResponse(BaseModel):
    """BFS optimal solution information."""

    reachable: bool
    minimum_moves: int | None
    optimal_path: list[int]
    optimal_actions: dict[int, list[int]]
    distance_to_goal: dict[int, int]


class PathStep(BaseModel):
    from_position: int
    dice_value: int
    landing_position: int
    final_position: int


class HintResponse(BaseModel):
    """Optimal play from the game's current position."""

    position: int
    distance_to_goal: int | None
    recommended_actions: list[int]
    path: list[PathStep]


class PresetBoardResponse(BaseModel):
    id: str
    source: str
    minimum_moves: int | None
    board: BoardConfigResponse


class GameStartResponse(BaseModel):
    """Response after successfully creating a game."""

    game_id: str
    board: BoardConfigResponse
    state: GameStateResponse
    solver: SolverResponse


class GameStepRequest(BaseModel):
    """Request to execute one dice action."""

    game_id: str
    action: int = Field(ge=1, le=6)


class GameStepResponse(BaseModel):
    """Result of one game action."""

    game_id: str
    previous_position: int
    dice_value: int
    landing_position: int
    final_position: int
    transition_type: str
    reward: float
    done: bool
    valid_actions: list[int]
    action_mask: list[int]
