"""Exploration-free evaluation shared by agents and baselines."""
from typing import Callable

import numpy as np

from app.agents.policies import greedy_actions
from app.analytics.metrics import summarize
from app.engine.game import BoardConfig, SmartDiceEnvironment
from app.engine.solver import require_solvable

Policy = Callable[[SmartDiceEnvironment], int]


def greedy_policy(q, seed: int) -> Policy:
    rng = np.random.default_rng(seed)  # only used to break ties
    return lambda env: int(rng.choice(greedy_actions(q[env.position], env.get_valid_actions())))


def evaluate(config: BoardConfig, policy: Policy, episodes: int = 100, max_steps: int = 500) -> dict:
    if episodes < 1 or max_steps < 1:
        raise ValueError("episodes and max_steps must be positive.")
    minimum = require_solvable(config).minimum_moves
    env = SmartDiceEnvironment(config)
    results = []
    for _ in range(episodes):
        env.reset()
        moves, total = 0, 0.0
        while not env.done and moves < max_steps:
            total += env.step(policy(env)).reward
            moves += 1
        results.append({"moves": moves, "reward": total, "success": env.done})
    return summarize(results, minimum)
