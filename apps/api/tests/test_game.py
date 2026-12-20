
import pytest

from app.engine.game import (
    BoardConfig,
    SmartDiceEnvironment,
)


@pytest.fixture
def environment():
    config = BoardConfig(
        size=30,
        snakes={18: 7},
        ladders={5: 14},
    )
    return SmartDiceEnvironment(config)


def test_reset(environment):
    state = environment.reset()

    assert state.position == 1
    assert state.done is False


def test_normal_movement(environment):
    environment.reset()

    result = environment.step(2)

    assert result.previous_position == 1
    assert result.landing_position == 3
    assert result.final_position == 3
    assert result.transition_type == "normal"
    assert result.reward == -1
    assert result.done is False


def test_ladder_transition(environment):
    environment.reset()

    result = environment.step(4)

    assert result.landing_position == 5
    assert result.final_position == 14
    assert result.transition_type == "ladder"


def test_snake_transition(environment):
    environment.reset()
    environment.position = 16

    result = environment.step(2)

    assert result.landing_position == 18
    assert result.final_position == 7
    assert result.transition_type == "snake"


def test_exact_finishing(environment):
    environment.reset()
    environment.position = 24

    result = environment.step(6)

    assert result.final_position == 30
    assert result.done is True
    assert result.reward == -1


def test_overshooting_is_invalid(environment):
    environment.reset()
    environment.position = 26

    with pytest.raises(ValueError):
        environment.step(5)


def test_action_mask(environment):
    environment.reset()
    environment.position = 27

    assert environment.get_action_mask() == [
        1, 1, 1, 0, 0, 0
    ]


def test_no_chained_transitions():
    config = BoardConfig(
        size=30,
        snakes={18: 7},
        ladders={5: 18},
    )

    env = SmartDiceEnvironment(config)
    env.reset()

    result = env.step(4)

    # Landing on ladder square 5 moves the player to 18.
    # The snake at 18 must NOT activate again.
    assert result.landing_position == 5
    assert result.final_position == 18
    assert result.transition_type == "ladder"


def test_invalid_action_does_not_change_position(environment):
    environment.reset()
    original_position = environment.position

    with pytest.raises(ValueError):
        environment.step(0)

    assert environment.position == original_position


def test_terminal_state_rejects_more_actions(environment):
    environment.reset()
    environment.position = 24
    environment.step(6)

    with pytest.raises(RuntimeError):
        environment.step(1)


def test_invalid_board_configuration():
    with pytest.raises(ValueError):
        BoardConfig(
            size=30,
            snakes={18: 20},
        )
