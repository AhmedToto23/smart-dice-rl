"""Metric definitions. A value that is undefined is None, never a substitute number."""
from app.agents.policies import greedy_actions


def summarize(episodes: list[dict], minimum_moves: int) -> dict:
    """episodes: {moves, reward, success}. An unsuccessful episode was truncated."""
    if not episodes:
        raise ValueError("At least one episode is required.")
    wins = [e["moves"] for e in episodes if e["success"]]
    mean_moves = sum(wins) / len(wins) if wins else None
    return {
        "episodes": len(episodes),
        "success_rate": len(wins) / len(episodes),
        "truncated_rate": 1 - len(wins) / len(episodes),
        "mean_moves": mean_moves,  # successful episodes only
        "mean_reward": sum(e["reward"] for e in episodes) / len(episodes),  # all episodes
        "optimality_gap": None if mean_moves is None else mean_moves - minimum_moves,
    }


def policy_agreement(q, solution) -> float:
    """Mean over solvable reachable states of the share of greedy-tied actions that are BFS-optimal.

    Unvisited states have all-zero ties, so they earn only chance-level credit.
    """
    scores = []
    for state, optimal in solution.optimal_actions.items():
        size = len(q) - 1
        greedy = greedy_actions(q[state], [a for a in range(1, 7) if state + a <= size])
        scores.append(len(set(greedy) & set(optimal)) / len(greedy))
    return sum(scores) / len(scores)


def convergence_episode(checkpoints: list[dict], stable: int) -> int | None:
    """First checkpoint of a final run of >= stable checkpoints that are all optimal.

    This project's definition, not the historical study's criterion.
    """
    run = []
    for point in reversed(checkpoints):
        if point["success_rate"] == 1 and point["optimality_gap"] == 0:
            run.append(point["episode"])
        else:
            break
    return run[-1] if len(run) >= stable else None
