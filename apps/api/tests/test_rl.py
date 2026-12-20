import numpy as np
import pytest

from app.agents.baselines import bfs_oracle, random_action
from app.agents.expected_sarsa import ExpectedSarsa
from app.agents.policies import action_probabilities, epsilon_greedy, greedy_actions
from app.agents.q_learning import QLearning
from app.agents.sarsa import Sarsa
from app.agents.trainer import AGENTS, TrainingConfig, train
from app.analytics.evaluation import evaluate
from app.analytics.metrics import convergence_episode, policy_agreement, summarize
from app.engine.game import BoardConfig
from app.engine.solver import solve_board

# On a plain 7-square board the only optimal die in state s is 7 - s.
LINE = BoardConfig(size=7)


def prepared(cls, gamma=0.5):
    agent = cls(10, alpha=0.5, gamma=gamma)
    agent.q[1, 2] = 4.0
    agent.q[3, 1], agent.q[3, 2], agent.q[3, 3] = 2.0, 8.0, 8.0
    agent.q[3, 6] = 100.0  # invalid in this test; must be ignored
    return agent


@pytest.mark.parametrize("cls,future", [
    (QLearning, 8.0),
    (Sarsa, 2.0),
    # epsilon .3 over [1,2,3]: P = .1, .45, .45
    (ExpectedSarsa, 0.1 * 2 + 0.45 * 8 + 0.45 * 8),
])
def test_update_targets(cls, future):
    agent = prepared(cls)
    agent.update(1, 2, -1, 3, [1, 2, 3], False, next_action=1, epsilon=0.3)
    assert agent.q[1, 2] == pytest.approx(4 + 0.5 * (-1 + 0.5 * future - 4))


@pytest.mark.parametrize("cls", AGENTS.values())
def test_terminal_does_not_bootstrap(cls):
    agent = prepared(cls)
    agent.update(1, 2, -1, 3, [], True)
    assert agent.q[1, 2] == pytest.approx(1.5)


def test_masking_ties_and_exploration():
    q = np.array([0, 5, 9, 9, 0, 0, 100.0])
    valid = [1, 2, 3]
    assert greedy_actions(q, valid) == [2, 3]
    assert action_probabilities(q, valid, 0.3) == pytest.approx({1: 0.1, 2: 0.45, 3: 0.45})
    rng = np.random.default_rng(0)
    assert {epsilon_greedy(q, valid, 0, rng, rng) for _ in range(100)} == {2, 3}
    assert {epsilon_greedy(q, valid, 1, rng, rng) for _ in range(100)} == {1, 2, 3}
    assert {random_action(valid, rng) for _ in range(100)} == {1, 2, 3}
    with pytest.raises(ValueError):
        epsilon_greedy(q, [], 0, rng, rng)


@pytest.mark.parametrize("algorithm", AGENTS)
def test_learns_known_optimal_policy_reproducibly(algorithm):
    config = TrainingConfig(alpha=0.5, epsilon_min=0.01, seed=3)
    first, second = train(LINE, algorithm, config), train(LINE, algorithm, config)
    np.testing.assert_array_equal(first["q"], second["q"])
    assert first["history"] == second["history"]
    assert [greedy_actions(first["q"][s], list(range(1, 8 - s))) for s in range(1, 7)] == [[7 - s] for s in range(1, 7)]
    assert first["policy_agreement"] == 1
    assert first["evaluation"]["optimality_gap"] == 0
    assert first["convergence_episode"] is not None
    assert not first["exploratory"]


@pytest.mark.parametrize("algorithm", AGENTS)
def test_truncation_is_tracked_and_bootstraps(algorithm):
    config = TrainingConfig(alpha=1, episodes=1, max_steps=1, epsilon_start=0, epsilon_min=0, gamma=0.9)
    result = train(BoardConfig(size=100), algorithm, config)
    assert result["training"]["truncated_rate"] == 1
    assert result["training"]["success_rate"] == 0
    assert result["training"]["mean_moves"] is None
    assert result["exploratory"]


def test_unsolvable_and_invalid_config_rejected():
    blocked = BoardConfig(size=10, snakes={n: 2 for n in range(4, 10)})
    with pytest.raises(ValueError, match="unsolvable"):
        train(blocked, "sarsa")
    with pytest.raises(ValueError, match="unsolvable"):
        evaluate(blocked, lambda env: 1)
    with pytest.raises(ValueError):
        TrainingConfig(alpha=0)


def test_metrics_and_oracle():
    episodes = [{"moves": 3, "reward": -3, "success": True}, {"moves": 9, "reward": -9, "success": False}]
    assert summarize(episodes, 2) == {
        "episodes": 2, "success_rate": 0.5, "truncated_rate": 0.5,
        "mean_moves": 3, "mean_reward": -6, "optimality_gap": 1,
    }
    solution = solve_board(LINE)
    result = evaluate(LINE, lambda env: bfs_oracle(env.position, solution))
    assert (result["success_rate"], result["mean_moves"], result["optimality_gap"]) == (1, 1, 0)
    q = np.zeros((8, 7))
    # untrained: chance level, 1/(7-s) in state s
    assert policy_agreement(q, solution) == pytest.approx(sum(1 / n for n in range(1, 7)) / 6)
    for s in range(1, 7):
        q[s, 7 - s] = 1
    assert policy_agreement(q, solution) == 1


def test_convergence_requires_sustained_final_run():
    good, bad = {"success_rate": 1, "optimality_gap": 0}, {"success_rate": 1, "optimality_gap": 1}
    points = [{"episode": i, **p} for i, p in enumerate([good, bad, good, good, good], 1)]
    assert convergence_episode(points, 3) == 3
    assert convergence_episode(points, 4) is None
