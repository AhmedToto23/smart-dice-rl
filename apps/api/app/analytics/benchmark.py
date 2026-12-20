"""Evaluation of a frozen Q-table against BFS and baseline policies.

Evaluation never learns: the Q-table is copied and made read-only before use. The evaluation seeds are
a fixed set (EVAL_SEED_BASE + i) that is independent of the training seed. The game is deterministic
given the dice chosen, so seeds only influence tie-breaking of the agent and the Random baseline.
"""
import numpy as np

from app.agents.baselines import always_roll_six, bfs_oracle, random_action
from app.agents.policies import greedy_actions
from app.analytics.metrics import convergence_episode, policy_agreement, summarize
from app.engine.game import BoardConfig, SmartDiceEnvironment
from app.engine.solver import require_solvable

EVAL_SEED_BASE = 1_000_003
POLICY_LABELS = {
    "agent": "Trained agent (greedy)", "random": "Random valid dice",
    "always_roll_6": "Always roll 6", "bfs_oracle": "BFS oracle (benchmark)",
}


def default_eval_seeds(count: int = 10) -> list[int]:
    return [EVAL_SEED_BASE + i for i in range(count)]


def q_table_from_array(q, size: int) -> list[list[float | None]]:
    """q_table[state][die - 1]; None where the die is not a legal action."""
    return [[float(q[s, a]) if s != 0 and s + a <= size else None for a in range(1, 7)] for s in range(size + 1)]


def array_from_q_table(table) -> np.ndarray:
    return np.array([[0.0] + [0.0 if v is None else float(v) for v in row] for row in table])


def _play(board: BoardConfig, choose, episodes: int, max_steps: int) -> list[dict]:
    env = SmartDiceEnvironment(board)
    out = []
    for _ in range(episodes):
        env.reset()
        moves, total = 0, 0.0
        while not env.done and moves < max_steps:
            total += env.step(choose(env)).reward
            moves += 1
        out.append({"moves": moves, "reward": total, "success": env.done})
    return out


def benchmark(board: BoardConfig, q, eval_seeds: list[int], eval_episodes: int = 100, max_steps: int = 500) -> dict:
    if not eval_seeds or eval_episodes < 1 or max_steps < 1:
        raise ValueError("Evaluation needs at least one seed, one episode and one step.")
    q = np.array(q, dtype=float)
    q.setflags(write=False)  # evaluation cannot update the Q-table
    solution = require_solvable(board)
    minimum = solution.minimum_moves
    pooled = {name: [] for name in POLICY_LABELS}
    per_seed = {name: [] for name in POLICY_LABELS}
    for seed in eval_seeds:
        tie_rng, random_rng = np.random.default_rng([seed, 1]), np.random.default_rng([seed, 2])
        choosers = {
            "agent": lambda env: int(tie_rng.choice(greedy_actions(q[env.position], env.get_valid_actions()))),
            "random": lambda env: random_action(env.get_valid_actions(), random_rng),
            "always_roll_6": lambda env: always_roll_six(env.get_valid_actions()),
            "bfs_oracle": lambda env: bfs_oracle(env.position, solution),
        }
        for name, choose in choosers.items():
            episodes = _play(board, choose, eval_episodes, max_steps)
            pooled[name] += episodes
            summary = summarize(episodes, minimum)
            per_seed[name].append({"seed": seed, "success_rate": summary["success_rate"], "mean_moves": summary["mean_moves"]})
    return {
        "eval_seeds": list(eval_seeds), "eval_episodes_per_seed": eval_episodes, "max_steps": max_steps,
        "minimum_moves": minimum,
        "policies": {
            name: {"label": POLICY_LABELS[name], **summarize(pooled[name], minimum), "per_seed": per_seed[name]}
            for name in POLICY_LABELS
        },
        "policy_agreement": policy_agreement(q, solution),
    }


def _optimal(point: dict) -> bool:
    return point["success_rate"] == 1 and point["optimality_gap"] == 0


def assess_convergence(checkpoints: list[dict], stable_checkpoints: int) -> dict:
    """Separates four different statements that must not be confused (see 'note')."""
    first = next((p["episode"] for p in checkpoints if _optimal(p)), None)
    final = bool(checkpoints) and _optimal(checkpoints[-1])
    regressions = 0 if first is None else sum(not _optimal(p) for p in checkpoints if p["episode"] > first)
    stable = convergence_episode(checkpoints, stable_checkpoints)
    if stable is not None:
        verdict = "stable_optimal_play"
    elif final:
        verdict = "optimal_at_final_checkpoint_only"
    elif first is not None:
        verdict = "optimal_then_regressed"
    else:
        verdict = "never_optimal"
    spacing = checkpoints[1]["episode"] - checkpoints[0]["episode"] if len(checkpoints) > 1 else None
    return {
        "first_optimal_episode": first, "checkpoint_spacing": spacing, "final_checkpoint_optimal": final,
        "regressions_after_first_optimal": regressions, "stable_from_episode": stable,
        "stable_checkpoints_required": stable_checkpoints, "verdict": verdict,
        "note": "Optimal greedy play is judged from square 1 on one evaluation per checkpoint. It does not prove "
                "that the Q-table has converged; see policy agreement. First-optimal is only resolved to the checkpoint spacing.",
    }


def rollout(board: BoardConfig, q, seed: int = 0, max_steps: int = 500) -> dict:
    """One greedy episode with the learned Q-table, recording the Q-values behind every decision."""
    q = np.array(q, dtype=float)
    q.setflags(write=False)
    solution = require_solvable(board)
    env, rng = SmartDiceEnvironment(board), np.random.default_rng([seed, 3])
    env.reset()
    steps, total = [], 0.0
    while not env.done and len(steps) < max_steps:
        state, valid = env.position, env.get_valid_actions()
        greedy = greedy_actions(q[state], valid)
        die = int(rng.choice(greedy))
        optimal = solution.optimal_actions.get(state)
        move = env.step(die)
        total += move.reward
        steps.append({
            "step": len(steps) + 1, "from": state, "die": die, "greedy": greedy,
            "q": {str(a): float(q[state, a]) for a in valid}, "untried": [a for a in valid if q[state, a] == 0],
            "bfs_optimal": list(optimal) if optimal else None, "is_optimal": None if optimal is None else die in optimal,
            "landing": move.landing_position, "final": move.final_position,
            "transition": move.transition_type, "reward": move.reward,
        })
    return {
        "seed": seed, "board": {"size": board.size, "snakes": board.snakes, "ladders": board.ladders},
        "minimum_moves": solution.minimum_moves, "finished": env.done, "truncated": not env.done,
        "moves": len(steps), "total_reward": total, "steps": steps,
    }
