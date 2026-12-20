"""Real-training workflow: evaluation, persistence and API. Small boards and budgets keep this fast."""
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.jobs
from app import artifacts
from app.agents.expected_sarsa import ExpectedSarsa
from app.agents.q_learning import QLearning
from app.agents.sarsa import Sarsa
from app.agents.trainer import AGENTS, TrainingConfig, train
from app.analytics.benchmark import (EVAL_SEED_BASE, array_from_q_table, assess_convergence, benchmark,
                                     default_eval_seeds, rollout)
from app.engine.boards import DEMO_BOARDS
from app.engine.game import SmartDiceEnvironment
from app.experiment import run_experiment
from app.main import app as api

BOARD = DEMO_BOARDS["demo-30"]
QUICK = TrainingConfig(episodes=300, seed=3, checkpoint_every=50, benchmark_seeds=4)


@pytest.fixture(scope="module")
def trained():
    return run_experiment(BOARD, "demo-30", "q_learning", TrainingConfig(episodes=2000, seed=0, benchmark_seeds=5))


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("SMART_DICE_ARTIFACTS_DIR", str(tmp_path))
    return tmp_path


# ---- algorithm update equations, computed by hand -------------------------------------------------
@pytest.mark.parametrize("cls,next_action,expected", [
    (QLearning, None, 4 + 0.5 * (-1 + 8 - 4)),        # max over VALID next actions (8), the invalid 100 is ignored
    (Sarsa, 1, 4 + 0.5 * (-1 + 2 - 4)),               # the action actually selected (die 1, Q = 2)
    (ExpectedSarsa, None, 4 + 0.5 * (-1 + (0.1 * 2 + 0.45 * 8 + 0.45 * 8) - 4)),  # epsilon 0.3 over 3 valid dice
])
def test_update_equations_by_hand(cls, next_action, expected):
    agent = cls(10, alpha=0.5, gamma=1.0)
    agent.q[1, 2] = 4.0
    agent.q[3, 1], agent.q[3, 2], agent.q[3, 3], agent.q[3, 6] = 2.0, 8.0, 8.0, 100.0
    agent.update(1, 2, -1.0, 3, [1, 2, 3], False, next_action, 0.3)
    assert agent.q[1, 2] == pytest.approx(expected)


def test_terminal_transition_ignores_next_state_values():
    agent = QLearning(10, alpha=1.0, gamma=1.0)
    agent.q[10, :] = -999.0
    agent.update(9, 1, -1.0, 10, [], True)
    assert agent.q[9, 1] == -1.0


# ---- masking, reproducibility, evaluation -----------------------------------------------------------
def test_invalid_actions_are_never_executed(monkeypatch):
    real = SmartDiceEnvironment.step
    calls = []

    def spy(self, action):
        assert action in self.get_valid_actions(), f"invalid action {action} at {self.position}"
        calls.append(action)
        return real(self, action)

    monkeypatch.setattr(SmartDiceEnvironment, "step", spy)
    for algorithm in AGENTS:
        run_experiment(BOARD, "demo-30", algorithm, TrainingConfig(episodes=80, seed=5, benchmark_seeds=2))
    assert len(calls) > 1000


def test_same_seed_reproduces_everything_but_the_clock():
    a = run_experiment(BOARD, "demo-30", "sarsa", QUICK)
    b = run_experiment(BOARD, "demo-30", "sarsa", QUICK)
    assert np.array_equal(a["q"], b["q"])
    drop = {"duration_seconds", "training_seconds"}
    assert {k: v for k, v in a["result"].items() if k not in drop} == {k: v for k, v in b["result"].items() if k not in drop}
    other = run_experiment(BOARD, "demo-30", "sarsa", TrainingConfig(episodes=300, seed=4, checkpoint_every=50, benchmark_seeds=4))
    assert not np.array_equal(a["q"], other["q"])


def test_evaluation_never_changes_the_q_table(trained):
    q = trained["q"].copy()
    before = q.copy()
    benchmark(BOARD, q, default_eval_seeds(3), 50, 500)
    rollout(BOARD, q, 1)
    assert np.array_equal(q, before)


def test_evaluation_seeds_are_separate_from_training_seed(trained):
    seeds = trained["result"]["benchmark"]["eval_seeds"]
    assert seeds == default_eval_seeds(5) and min(seeds) >= EVAL_SEED_BASE
    assert trained["result"]["seed"] not in seeds
    other = run_experiment(BOARD, "demo-30", "q_learning", TrainingConfig(episodes=50, seed=9, benchmark_seeds=5))
    assert other["result"]["benchmark"]["eval_seeds"] == seeds


def test_bfs_oracle_and_baselines(trained):
    bench = trained["result"]["benchmark"]
    minimum, policies = bench["minimum_moves"], bench["policies"]
    assert minimum == trained["result"]["minimum_moves"]
    oracle = policies["bfs_oracle"]
    assert (oracle["success_rate"], oracle["mean_moves"], oracle["optimality_gap"]) == (1.0, minimum, 0.0)
    assert len({p["mean_moves"] for p in policies["always_roll_6"]["per_seed"]}) == 1  # deterministic policy
    assert len({p["mean_moves"] for p in policies["random"]["per_seed"]}) > 1  # random: depends on the seed
    for name in ("random", "always_roll_6"):
        gap = policies[name]["optimality_gap"]
        assert gap is None or gap > 0  # never better than the optimum
    agent = policies["agent"]
    assert agent["success_rate"] == 1 and agent["optimality_gap"] == 0  # 2000 episodes solve demo-30
    assert 0 < bench["policy_agreement"] <= 1


def test_convergence_assessment_keeps_statements_apart():
    def point(episode, ok):
        return {"episode": episode, "success_rate": 1.0 if ok else 0.5, "optimality_gap": 0 if ok else 2}
    stable = assess_convergence([point(50, False), point(100, True), point(150, True), point(200, True)], 3)
    assert (stable["first_optimal_episode"], stable["stable_from_episode"], stable["verdict"]) == (100, 100, "stable_optimal_play")
    last_only = assess_convergence([point(50, False), point(100, False), point(150, True)], 3)
    assert last_only["verdict"] == "optimal_at_final_checkpoint_only" and last_only["stable_from_episode"] is None
    regressed = assess_convergence([point(50, True), point(100, False), point(150, False)], 3)
    assert regressed["verdict"] == "optimal_then_regressed" and regressed["regressions_after_first_optimal"] == 2
    assert assess_convergence([point(50, False)], 3)["verdict"] == "never_optimal"


def test_rollout_is_valid_and_explains_decisions(trained):
    play = rollout(BOARD, trained["q"], seed=0)
    assert play["finished"] and play["moves"] == len(play["steps"]) and play["total_reward"] == -play["moves"]
    for step in play["steps"]:
        assert str(step["die"]) in step["q"] and step["die"] in step["greedy"]
    assert play["steps"][-1]["final"] == BOARD.size
    assert play["moves"] == play["minimum_moves"]  # the trained demo-30 agent plays the optimum
    assert rollout(BOARD, trained["q"], seed=0) == play


# ---- persistence --------------------------------------------------------------------------------------
def test_save_reload_and_reevaluate_without_retraining(store):
    run = run_experiment(BOARD, "demo-30", "expected_sarsa", QUICK)
    meta = artifacts.save_experiment(run["result"], run["q"], run["snapshots"], run["history"])
    loaded, arrays = artifacts.load_experiment(meta["experiment_id"])
    assert np.array_equal(arrays["q"], run["q"])
    assert arrays["snapshot_q"].shape == (6, BOARD.size + 1, 7) and list(arrays["snapshot_episodes"]) == [50, 100, 150, 200, 250, 300]
    assert np.array_equal(arrays["snapshot_q"][-1], run["q"])  # last checkpoint is the final table
    assert (loaded["algorithm"], loaded["training_seed"], loaded["historical"], loaded["schema_version"]) == ("expected_sarsa", 3, False, 1)
    assert loaded["config"]["alpha"] == 0.1 and loaded["eval_seeds"] == default_eval_seeds(4)
    again = benchmark(BOARD, arrays["q"], loaded["eval_seeds"], loaded["config"]["eval_episodes"], loaded["config"]["max_steps"])
    assert again == loaded["benchmark"]
    restored = artifacts.result_from_experiment(loaded, arrays)
    assert restored["q_table"] == run["result"]["q_table"] and np.array_equal(array_from_q_table(restored["q_table"]), run["q"])
    assert restored["training"]["reward_history"] == run["result"]["training"]["reward_history"]
    second = artifacts.save_experiment(run["result"], run["q"], run["snapshots"], run["history"])
    assert second["experiment_id"] == meta["experiment_id"] + "-2"
    assert {e["experiment_id"] for e in artifacts.list_experiments()} == {meta["experiment_id"], second["experiment_id"]}


def test_tampering_and_bad_ids_are_rejected(store):
    run = run_experiment(BOARD, "demo-30", "q_learning", TrainingConfig(episodes=60, seed=1, benchmark_seeds=1))
    meta = artifacts.save_experiment(run["result"], run["q"], run["snapshots"], run["history"], experiment_id="tamper-test")
    with pytest.raises(FileExistsError):
        artifacts.save_experiment(run["result"], run["q"], run["snapshots"], run["history"], experiment_id="tamper-test")
    path = store / meta["experiment_id"] / "arrays.npz"
    path.write_bytes(path.read_bytes()[:-8] + b"corrupt!")
    with pytest.raises(artifacts.ExperimentCorrupt):
        artifacts.load_experiment("tamper-test")
    for bad in ("../etc", "..", "a/b", "", "UPPER", "missing-one"):
        with pytest.raises(artifacts.ExperimentNotFound):
            artifacts.load_experiment(bad)


# ---- API integration ------------------------------------------------------------------------------------
client = TestClient(api)
JOBS = "/api/v1/training/jobs"


def finish(body):
    response = client.post(JOBS, json=body)
    assert response.status_code == 202, response.text
    job_id = response.json()["job_id"]
    deadline = time.time() + 40
    while time.time() < deadline:
        job = client.get(f"{JOBS}/{job_id}").json()
        if job["status"] not in ("queued", "running"):
            return job
        time.sleep(0.02)
    raise AssertionError("timed out")


@pytest.fixture(autouse=True)
def no_leftover_jobs():
    yield
    app.jobs.job_manager.cancel_all()


def test_api_train_benchmark_save_list_load_evaluate_play(store):
    job = finish({"board_id": "demo-30", "algorithm": "q_learning", "episodes": 2000, "seed": 0, "benchmark_seeds": 3})
    assert job["status"] == "completed"
    result = client.get(f"{JOBS}/{job['job_id']}/result").json()
    assert set(result["benchmark"]["policies"]) == {"agent", "random", "always_roll_6", "bfs_oracle"}
    assert result["convergence"]["verdict"] in {"stable_optimal_play", "optimal_at_final_checkpoint_only", "optimal_then_regressed", "never_optimal"}
    assert result["experiment_id"] is None and client.get("/api/v1/experiments").json() == {"experiments": []}

    play = client.get(f"{JOBS}/{job['job_id']}/rollout?seed=2").json()
    assert play["finished"] and play["steps"][0]["from"] == 1

    saved = client.post("/api/v1/experiments", json={"job_id": job["job_id"]})
    assert saved.status_code == 201
    experiment_id = saved.json()["experiment_id"]
    assert client.post("/api/v1/experiments", json={"job_id": job["job_id"]}).json()["experiment_id"] == experiment_id
    assert client.get(f"{JOBS}/{job['job_id']}/result").json()["experiment_id"] == experiment_id
    assert [e["experiment_id"] for e in client.get("/api/v1/experiments").json()["experiments"]] == [experiment_id]
    assert client.get(f"/api/v1/experiments/{experiment_id}").json()["historical"] is False

    again = client.post(f"/api/v1/experiments/{experiment_id}/evaluate", json={"eval_seeds": [7, 8], "eval_episodes": 20}).json()
    assert again["eval_seeds"] == [7, 8] and again["policies"]["agent"]["episodes"] == 40
    replay = client.get(f"/api/v1/experiments/{experiment_id}/rollout").json()
    assert replay["experiment_id"] == experiment_id and replay["finished"]

    loaded = client.post(f"/api/v1/experiments/{experiment_id}/load").json()
    new_id = loaded["job"]["job_id"]
    assert loaded["job"]["status"] == "completed" and new_id != job["job_id"]
    restored = client.get(f"{JOBS}/{new_id}/result").json()
    assert restored["q_table"] == result["q_table"] and restored["benchmark"] == result["benchmark"]
    assert client.get(f"{JOBS}/{new_id}/policy").status_code == 200  # Policy Explorer works on a loaded experiment
    assert client.get(f"{JOBS}/{new_id}/rollout").json()["finished"]
    assert client.post("/api/v1/experiments", json={"job_id": new_id}).json()["experiment_id"] == experiment_id


def test_api_errors(store):
    assert client.get("/api/v1/experiments/nope-nope").status_code == 404
    assert client.get("/api/v1/experiments/..%2F..").status_code == 404
    assert client.post("/api/v1/experiments", json={"job_id": "missing"}).status_code == 404
    assert client.post("/api/v1/experiments/nope-nope/load").status_code == 404
    assert client.post("/api/v1/experiments", json={"job_id": "x", "extra": 1}).status_code == 422
    long = client.post(JOBS, json={"board_id": "demo-100", "algorithm": "sarsa", "episodes": 50_000}).json()["job_id"]
    assert client.post("/api/v1/experiments", json={"job_id": long}).status_code == 409  # not finished
    assert client.get(f"{JOBS}/{long}/rollout").status_code == 409
    assert client.post(JOBS, json={"board_id": "demo-30", "algorithm": "sarsa", "benchmark_seeds": 0}).status_code == 422
