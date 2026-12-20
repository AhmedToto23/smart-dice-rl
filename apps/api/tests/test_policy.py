import time

from fastapi.testclient import TestClient

from app.agents.trainer import TrainingConfig, train
from app.analytics.policy import analyze_policy
from app.engine.game import BoardConfig
from app.main import app

client = TestClient(app)


def test_statuses_on_a_known_board():
    # Size 7, no snakes: legal dice in s are 1..7-s and only 7-s is optimal.
    q = [[None] * 6 for _ in range(8)]
    for s in range(1, 7):
        for die in range(1, 8 - s):
            q[s][die - 1] = -5.0
    q[1][5] = -1.0
    q[2][0] = -1.0
    q[3][0] = q[3][3] = -1.0
    q[4] = [0.0, 0.0, -1.0, None, None, None]
    q[5] = [0.0, 0.0, None, None, None, None]
    states = analyze_policy(BoardConfig(size=7), q)
    assert [(s["status"], s["reason"]) for s in states] == [
        ("agree", None), ("disagree", None), ("ambiguous", "mixed_tie"),
        ("ambiguous", "untried"), ("ambiguous", "unvisited"), ("agree", None),
    ]
    assert states[2]["greedy"] == [1, 4] and states[3]["greedy"] == [1, 2]
    assert [a["die"] for a in states[4]["actions"]] == [1, 2]


def test_transitions_come_from_the_game_engine():
    board = BoardConfig(size=10, snakes={5: 2}, ladders={3: 8})
    states = analyze_policy(board, [[0.0] * 6 for _ in range(11)])
    moves = {a["die"]: (a["landing"], a["final"], a["transition"]) for a in states[0]["actions"]}
    assert moves[2] == (3, 8, "ladder") and moves[4] == (5, 2, "snake") and moves[1] == (2, 2, "normal")
    assert {3, 5}.isdisjoint(s["state"] for s in states)


def test_updated_q_values_are_always_negative():
    q = train(BoardConfig(size=30, snakes={14: 4}), "expected_sarsa", TrainingConfig(episodes=3, alpha=0.01))["q"]
    assert (q <= 0).all() and (q < 0).any()


def test_policy_endpoint_and_errors():
    url = "/api/v1/training/jobs"
    assert client.get(f"{url}/missing/policy").status_code == 404
    long = client.post(url, json={"board_id": "demo-100", "algorithm": "sarsa", "episodes": 50000}).json()["job_id"]
    assert client.get(f"{url}/{long}/policy").status_code == 409
    client.post(f"{url}/{long}/cancel")
    job = client.post(url, json={"board_id": "demo-30", "algorithm": "sarsa", "episodes": 100}).json()["job_id"]
    deadline = time.time() + 30
    while client.get(f"{url}/{job}").json()["status"] != "completed":
        assert time.time() < deadline
        time.sleep(0.02)
    body = client.get(f"{url}/{job}/policy").json()
    assert body["minimum_moves"] == 3 and body["episodes"] == 100 and len(body["states"]) == 23
