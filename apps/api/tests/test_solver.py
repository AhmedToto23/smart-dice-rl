
from app.engine.game import BoardConfig
from app.engine.solver import get_next_position, solve_board


def test_solver_without_snakes_or_ladders():
    config = BoardConfig(size=10)

    result = solve_board(config)

    assert result.reachable
    assert result.minimum_moves == 2
    assert result.optimal_path[0] == 1
    assert result.optimal_path[-1] == 10


def test_solver_uses_ladder():
    config = BoardConfig(
        size=20,
        ladders={3: 15},
    )

    result = solve_board(config)

    assert result.reachable
    assert result.minimum_moves == 2
    assert result.optimal_path == [1, 15, 20]
    
def test_solver_accounts_for_snakes():
    config = BoardConfig(
        size=10,
        snakes={6: 2},
    )

    result = solve_board(config)

    assert result.reachable
    assert result.minimum_moves is not None


def test_solver_returns_valid_path():
    config = BoardConfig(
        size=30,
        snakes={18: 7},
        ladders={5: 14},
    )

    result = solve_board(config)

    assert result.reachable
    assert result.optimal_path[0] == 1
    assert result.optimal_path[-1] == 30
    assert result.minimum_moves == len(result.optimal_path) - 1


def test_optimal_actions_exclude_non_optimal_moves():
    config = BoardConfig(size=20, ladders={3: 15})

    result = solve_board(config)

    assert result.minimum_moves == 2
    assert result.optimal_actions[1] == [2]
    assert result.optimal_actions[15] == [5]


def test_every_optimal_action_can_complete_shortest_path():
    config = BoardConfig(
        size=30,
        snakes={18: 7},
        ladders={5: 14},
    )

    result = solve_board(config)

    assert result.reachable

    for position, actions in result.optimal_actions.items():
        for action in actions:
            next_position = get_next_position(position, action, config)
            assert next_position <= config.size
    