"""Action selection over valid dice only. q_row is indexed by dice value (0 unused)."""
import numpy as np


def greedy_actions(q_row: np.ndarray, valid: list[int]) -> list[int]:
    best = max(q_row[a] for a in valid)
    return [a for a in valid if q_row[a] >= best - 1e-12]


def epsilon_greedy(q_row, valid, epsilon: float, explore_rng, tie_rng) -> int:
    if not valid:
        raise ValueError("No valid actions in a terminal state.")
    if explore_rng.random() < epsilon:
        return int(explore_rng.choice(valid))
    return int(tie_rng.choice(greedy_actions(q_row, valid)))


def action_probabilities(q_row, valid, epsilon: float) -> dict[int, float]:
    best = greedy_actions(q_row, valid)
    return {a: epsilon / len(valid) + ((1 - epsilon) / len(best) if a in best else 0.0) for a in valid}
