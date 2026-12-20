import json
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.jobs
from app.agents.trainer import TrainingConfig, train
from app.engine.boards import DEMO_BOARDS
from app.main import app as api

client = TestClient(api)
URL = "/api/v1/training/jobs"
SMALL = {"board_id": "demo-30", "algorithm": "q_learning", "episodes": 200, "seed": 1}
LONG = {**SMALL, "board_id": "demo-100", "episodes": 50_000}


@pytest.fixture(autouse=True)
def no_leftover_jobs():
    yield
    app.jobs.job_manager.cancel_all()


def create(**overrides):
    response = client.post(URL, json={**SMALL, **overrides})
    assert response.status_code == 202, response.text
    return response.json()["job_id"]


def wait(job_id, until=lambda j: j["status"] not in ("queued", "running")):
    deadline = time.time() + 30
    while time.time() < deadline:
        job = client.get(f"{URL}/{job_id}").json()
        if until(job):
            return job
        time.sleep(0.01)
    raise AssertionError("timed out")


def test_completion_and_serializable_result():
    job_id = create()
    job = wait(job_id)
    assert (job["status"], job["episode"], job["total_episodes"]) == ("completed", 200, 200)
    assert job["metrics"]["successful"] + job["metrics"]["truncated"] == 200
    assert "q_table" not in json.dumps(job)
    result = client.get(f"{URL}/{job_id}/result").json()
    training = result["training"]
    assert len(training["reward_history"]) == training["episodes"] == 200
    assert training["successful_episodes"] + training["failed_episodes"] == 200
    assert result["evaluation"]["episodes"] == 100
    assert (result["seed"], result["board_source"], result["minimum_moves"]) == (1, "demo", 3)
    assert result["duration_seconds"] > 0
    assert len(result["q_table"]) == 31 and result["q_table"][29] == [result["q_table"][29][0]] + [None] * 5


def test_progress_callback_is_complete_and_does_not_change_training():
    config, seen = TrainingConfig(episodes=120, seed=4), []
    board = DEMO_BOARDS["demo-30"]
    with_callback = train(board, "sarsa", config, seen.append)
    np.testing.assert_array_equal(with_callback["q"], train(board, "sarsa", config)["q"])
    assert [p["episode"] for p in seen] == list(range(1, 121))
    assert [p["checkpoint"]["episode"] for p in seen if p["checkpoint"]] == [50, 100, 120]


def test_background_progress_health_queue_and_cancel():
    first, second = create(**LONG), create(**LONG)
    early = wait(first, lambda j: j["episode"] > 0)
    assert early["status"] == "running"
    assert client.get("/api/v1/health").status_code == 200
    assert wait(first, lambda j: j["episode"] > early["episode"])["elapsed_seconds"] > 0
    assert client.get(f"{URL}/{second}").json()["status"] == "queued"
    assert client.get(f"{URL}/{first}/result").status_code == 409
    assert client.post(f"{URL}/{second}/cancel").json()["status"] == "cancelled"
    client.post(f"{URL}/{first}/cancel")
    assert wait(first)["status"] == "cancelled"


def test_jobs_are_independent():
    a, b = create(algorithm="sarsa", seed=2), create(algorithm="expected_sarsa", seed=3)
    assert a != b and wait(a)["status"] == wait(b)["status"] == "completed"
    results = [client.get(f"{URL}/{j}/result").json() for j in (a, b)]
    assert [(r["algorithm"], r["seed"]) for r in results] == [("sarsa", 2), ("expected_sarsa", 3)]


def test_failure_hides_internals_and_worker_survives(monkeypatch):
    def boom(*args):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(app.jobs, "train", boom)
    job = wait(create())
    assert job["status"] == "failed"
    assert "secret" not in job["error"] and "internal error" in job["error"]
    monkeypatch.undo()
    assert wait(create())["status"] == "completed"


@pytest.mark.parametrize("body,code", [
    ({**SMALL, "algorithm": "dqn"}, 422),
    ({**SMALL, "alpha": 0}, 422),
    ({**SMALL, "gamma": 1.5}, 422),
    ({**SMALL, "epsilon_start": 0.1, "epsilon_min": 0.5}, 422),
    ({**SMALL, "episodes": 10**7}, 422),
    ({**SMALL, "surprise": 1}, 422),
    ({**SMALL, "board_id": "nope"}, 404),
    ({"algorithm": "sarsa"}, 422),
    ({"algorithm": "sarsa", "board": {"size": 10, "snakes": {n: 2 for n in range(4, 10)}}}, 422),
])
def test_rejections(body, code):
    response = client.post(URL, json=body)
    assert response.status_code == code, response.text


def test_unknown_job():
    for path in ("", "/result"):
        assert client.get(f"{URL}/missing{path}").status_code == 404


def test_cancel_during_final_evaluation_wins(monkeypatch):
    import threading

    started, release = threading.Event(), threading.Event()
    real_train = app.jobs.train

    def slow_finish(*args):
        result = real_train(*args)
        started.set()
        release.wait(10)
        return result

    monkeypatch.setattr(app.jobs, "train", slow_finish)
    job_id = create()
    assert started.wait(10)
    client.post(f"{URL}/{job_id}/cancel")
    release.set()
    assert wait(job_id)["status"] == "cancelled"


def test_game_sessions_are_bounded(monkeypatch):
    from app.engine.manager import GameManager

    monkeypatch.setattr(GameManager, "MAX_SESSIONS", 2)
    manager = GameManager()
    ids = [manager.create_game(DEMO_BOARDS["demo-30"]).game_id for _ in range(3)]
    assert list(manager.sessions) == ids[1:]
