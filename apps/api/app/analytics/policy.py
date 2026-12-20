"""State-by-state comparison of a learned Q-table with BFS.

Q starts at 0 and every reward is -1, so any updated value is below 0.
A legal action whose Q is exactly 0 was therefore never tried in training.
"""
import numpy as np

from app.agents.policies import greedy_actions
from app.engine.game import BoardConfig, SmartDiceEnvironment
from app.engine.solver import solve_board


def analyze_policy(board: BoardConfig, q_table: list[list[float | None]]) -> list[dict]:
    """q_table[state][die - 1]; one entry per reachable, solvable, non-terminal state."""
    solution = solve_board(board)
    env = SmartDiceEnvironment(board)
    states = []
    for state, optimal in solution.optimal_actions.items():
        env.position = state
        env.done = False
        legal = env.get_valid_actions()
        row = np.zeros(7)
        for die in legal:
            row[die] = q_table[state][die - 1]
        greedy = greedy_actions(row, legal)
        untried = [die for die in legal if row[die] == 0]
        hits = len(set(greedy) & set(optimal))
        if untried:
            status, reason = "ambiguous", "unvisited" if len(untried) == len(legal) else "untried"
        elif 0 < hits < len(greedy):
            status, reason = "ambiguous", "mixed_tie"
        else:
            status, reason = ("agree" if hits else "disagree"), None
        actions = []
        for die in legal:
            env.position, env.done = state, False
            step = env.step(die)
            actions.append({
                "die": die, "q": float(row[die]), "tried": die not in untried,
                "landing": step.landing_position, "final": step.final_position,
                "transition": step.transition_type,
            })
        states.append({
            "state": state, "distance": solution.distance_to_goal[state], "status": status,
            "reason": reason, "greedy": greedy, "optimal": optimal, "actions": actions,
        })
    return states
