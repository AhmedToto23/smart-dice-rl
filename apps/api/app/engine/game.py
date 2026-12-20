
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BoardConfig:
    """Configuration for a deterministic Snakes and Ladders board."""

    size: int
    snakes: dict[int, int] = field(default_factory=dict)
    ladders: dict[int, int] = field(default_factory=dict)

    def __post_init__(self):
        if self.size < 2:
            raise ValueError("Board size must be at least 2.")

        if set(self.snakes) & set(self.ladders):
            raise ValueError(
                "A square cannot be both a snake head and a ladder bottom."
            )

        for head, tail in self.snakes.items():
            if not (1 < tail < head < self.size):
                raise ValueError(
                    f"Invalid snake: {head} -> {tail}"
                )

        for bottom, top in self.ladders.items():
            if not (1 < bottom < top < self.size):
                raise ValueError(
                    f"Invalid ladder: {bottom} -> {top}"
                )


@dataclass
class GameState:
    position: int
    done: bool = False


@dataclass
class StepResult:
    previous_position: int
    dice_value: int
    landing_position: int
    final_position: int
    transition_type: str
    reward: float
    done: bool
    valid_actions: list[int]


class SmartDiceEnvironment:
    """
    Deterministic SMART DICE board game environment.

    Actions:
        Choose a dice value from 1 to 6.

    Rules:
        - Start at square 1.
        - Reach square N exactly.
        - Overshooting is invalid.
        - Snakes and ladders activate immediately once.
        - No chained transitions.
        - Reward is -1 for every valid move, including the final move.
    """

    def __init__(self, config: BoardConfig):
        self.config = config
        self.position = 1
        self.done = False

    def reset(self) -> GameState:
        """Reset the game to its initial state."""

        self.position = 1
        self.done = False

        return self.get_state()

    def get_valid_actions(self) -> list[int]:
        """Return all legal dice values."""

        if self.done:
            return []

        return [
            dice
            for dice in range(1, 7)
            if self.position + dice <= self.config.size
        ]

    def get_action_mask(self) -> list[int]:
        """
        Return a six-element binary mask.

        Index 0 represents dice value 1.
        Index 5 represents dice value 6.
        """

        valid_actions = set(self.get_valid_actions())

        return [
            int(dice in valid_actions)
            for dice in range(1, 7)
        ]

    def get_state(self) -> GameState:
        return GameState(
            position=self.position,
            done=self.done,
        )

    def step(self, action: int) -> StepResult:
        """Execute one valid dice action."""

        if self.done:
            raise RuntimeError("Game has already finished. Call reset().")

        if not isinstance(action, int) or isinstance(action, bool):
            raise TypeError("Action must be an integer.")

        if action not in self.get_valid_actions():
            raise ValueError(
                f"Invalid action {action} at position {self.position}. "
                f"Valid actions: {self.get_valid_actions()}"
            )

        previous_position = self.position
        landing_position = previous_position + action

        final_position = landing_position
        transition_type = "normal"

        # Apply exactly one snake or ladder transition.
        if landing_position in self.config.snakes:
            final_position = self.config.snakes[landing_position]
            transition_type = "snake"

        elif landing_position in self.config.ladders:
            final_position = self.config.ladders[landing_position]
            transition_type = "ladder"

        self.position = final_position
        self.done = self.position == self.config.size

        return StepResult(
            previous_position=previous_position,
            dice_value=action,
            landing_position=landing_position,
            final_position=self.position,
            transition_type=transition_type,
            reward=-1.0,
            done=self.done,
            valid_actions=self.get_valid_actions(),
        )
