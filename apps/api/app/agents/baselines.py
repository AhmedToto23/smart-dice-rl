def always_roll_six(valid_actions: list[int]) -> int:
    """Roll 6 when legal; otherwise the largest legal die."""
    if not valid_actions:
        raise ValueError("No valid actions in a terminal state.")
    return 6 if 6 in valid_actions else max(valid_actions)


def random_action(valid_actions: list[int], rng) -> int:
    if not valid_actions:
        raise ValueError("No valid actions in a terminal state.")
    return int(rng.choice(valid_actions))


def bfs_oracle(position: int, solution) -> int:
    """Smallest optimal die from the BFS solution (a benchmark, not a learner)."""
    return solution.optimal_actions[position][0]
