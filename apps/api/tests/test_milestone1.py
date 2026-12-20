import pytest
from fastapi.testclient import TestClient

from app.agents.baselines import always_roll_six
from app.engine.boards import DEMO_BOARDS
from app.engine.game import BoardConfig
from app.engine.solver import get_next_position, require_solvable, shortest_path_from, solve_board
from app.main import app

client = TestClient(app)
UNSOLVABLE = {"size": 10, "snakes": {n: 2 for n in range(4, 10)}}


def brute_distance(config, position):
    frontier, seen, moves = {position}, {position}, 0
    while frontier:
        if config.size in frontier:
            return moves
        frontier = {
            get_next_position(s, a, config)
            for s in frontier for a in range(1, 7) if s + a <= config.size
        } - seen
        seen |= frontier
        moves += 1
    return None


@pytest.mark.parametrize("board_id", DEMO_BOARDS)
def test_every_reachable_state_is_solved_correctly(board_id):
    config = DEMO_BOARDS[board_id]
    result = solve_board(config)
    reachable, stack = {1}, [1]
    while stack:
        s = stack.pop()
        for a in range(1, 7):
            if s < config.size and s + a <= config.size:
                n = get_next_position(s, a, config)
                if n not in reachable:
                    reachable.add(n)
                    stack.append(n)
    assert set(result.distance_to_goal) == reachable
    for s in reachable - {config.size}:
        distance = brute_distance(config, s)
        assert result.distance_to_goal[s] == distance
        assert result.optimal_actions[s] == [
            a for a in range(1, 7)
            if s + a <= config.size
            and brute_distance(config, get_next_position(s, a, config)) == distance - 1
        ]
        assert len(shortest_path_from(s, config, result)) == distance


@pytest.mark.parametrize("size,count", [(30, 3), (50, 5), (100, 8)])
def test_demo_boards_match_specification(size, count):
    config = DEMO_BOARDS[f"demo-{size}"]
    assert len(config.snakes) == len(config.ladders) == count
    sources = set(config.snakes) | set(config.ladders)
    assert not sources & (set(config.snakes.values()) | set(config.ladders.values()))


def test_unsolvable_board_is_rejected_for_training():
    with pytest.raises(ValueError, match="unsolvable"):
        require_solvable(BoardConfig(**UNSOLVABLE))


def test_always_roll_six_fallback():
    assert always_roll_six([1, 2, 3, 4, 5, 6]) == 6
    assert always_roll_six([1, 2, 3]) == 3
    with pytest.raises(ValueError):
        always_roll_six([])


def test_api_game_flow_and_hint_off_the_original_path():
    board = client.get("/api/v1/boards").json()[0]
    assert board["source"] == "demo"
    assert board["minimum_moves"] == 3
    created = client.post("/api/v1/games", json={"board": board["board"]})
    assert created.status_code == 200
    url = f"/api/v1/games/{created.json()['game_id']}"
    step = {"game_id": created.json()["game_id"], "action": 1}
    assert client.post("/api/v1/games/step", json=step).json()["final_position"] == 2
    hint = client.get(f"{url}/hint").json()
    assert hint["position"] == 2
    assert hint["recommended_actions"]
    assert len(hint["path"]) == hint["distance_to_goal"]
    assert client.post(f"{url}/reset").json()["position"] == 1
    assert client.delete(url).status_code == 200
    assert client.get(f"{url}/hint").status_code == 404


def test_api_errors():
    bad = {"board": {"size": 30, "snakes": {"5": 9}}}
    assert client.post("/api/v1/games", json=bad).status_code == 422
    assert client.post("/api/v1/games/step", json={"game_id": "x", "action": 1}).status_code == 404
