from dataclasses import asdict, dataclass
from typing import Callable

import numpy as np

from app.agents.expected_sarsa import ExpectedSarsa
from app.agents.policies import epsilon_greedy
from app.agents.q_learning import QLearning
from app.agents.sarsa import Sarsa
from app.analytics.evaluation import evaluate, greedy_policy
from app.analytics.metrics import convergence_episode, policy_agreement, summarize
from app.engine.game import BoardConfig, SmartDiceEnvironment
from app.engine.solver import require_solvable

AGENTS = {"q_learning": QLearning, "sarsa": Sarsa, "expected_sarsa": ExpectedSarsa}


@dataclass(frozen=True)
class TrainingConfig:
    alpha: float = 0.1
    gamma: float = 1.0
    epsilon_start: float = 1.0
    epsilon_min: float = 0.05
    epsilon_decay: float = 0.995  # multiplied once per episode
    episodes: int = 2000
    max_steps: int = 500
    eval_episodes: int = 100
    seed: int = 0
    checkpoint_every: int = 50
    stable_checkpoints: int = 3
    benchmark_seeds: int = 10  # size of the separate evaluation seed set used after training

    def __post_init__(self):
        if not (0 < self.alpha <= 1 and 0 < self.gamma <= 1 and 0 < self.epsilon_decay <= 1):
            raise ValueError("alpha, gamma and epsilon_decay must be in (0, 1].")
        if not 0 <= self.epsilon_min <= self.epsilon_start <= 1:
            raise ValueError("Require 0 <= epsilon_min <= epsilon_start <= 1.")
        counts = (self.episodes, self.max_steps, self.eval_episodes, self.checkpoint_every, self.stable_checkpoints)
        if min(counts + (self.benchmark_seeds,)) < 1 or self.seed < 0:
            raise ValueError("Counts must be positive and seed non-negative.")


def train(board: BoardConfig, algorithm: str, config: TrainingConfig = TrainingConfig(),
          on_progress: Callable[[dict], None] | None = None) -> dict:
    """Train one agent. The same board, algorithm, config and library versions reproduce the result."""
    if algorithm not in AGENTS:
        raise ValueError(f"Unknown algorithm: {algorithm}")
    solution = require_solvable(board)
    agent = AGENTS[algorithm](board.size, config.alpha, config.gamma)  # zero initialisation
    # Independent streams for exploration, tie-breaking and evaluation.
    explore, ties, evaluation = np.random.SeedSequence(config.seed).spawn(3)
    explore_rng, tie_rng = np.random.default_rng(explore), np.random.default_rng(ties)
    eval_seed = int(evaluation.generate_state(1)[0])
    env = SmartDiceEnvironment(board)
    history, checkpoints, snapshots = [], [], []

    def greedy_eval():
        return evaluate(board, greedy_policy(agent.q, eval_seed), config.eval_episodes, config.max_steps)

    for episode in range(1, config.episodes + 1):
        epsilon = max(config.epsilon_min, config.epsilon_start * config.epsilon_decay ** (episode - 1))

        def choose(state, valid):
            return epsilon_greedy(agent.q[state], valid, epsilon, explore_rng, tie_rng)

        env.reset()
        moves, total = 0, 0.0
        action = choose(env.position, env.get_valid_actions())
        while True:
            state = env.position
            step = env.step(action)
            moves += 1
            total += step.reward
            truncated = not step.done and moves >= config.max_steps
            next_action = None
            if agent.on_policy and not step.done:
                next_action = choose(step.final_position, step.valid_actions)
            # A truncated step still bootstraps: the state is not terminal.
            agent.update(state, action, step.reward, step.final_position, step.valid_actions,
                         step.done, next_action, epsilon)
            if step.done or truncated:
                break
            action = next_action if agent.on_policy else choose(step.final_position, step.valid_actions)
        history.append({"moves": moves, "reward": total, "success": step.done})
        checkpoint = None
        if episode % config.checkpoint_every == 0 or episode == config.episodes:
            checkpoint = {"episode": episode, **greedy_eval()}
            checkpoints.append(checkpoint)
            snapshots.append((episode, agent.q.copy()))  # Q-table at this checkpoint
        if on_progress:  # reporting only: must not touch the random streams
            on_progress({"episode": episode, "episodes": config.episodes, "moves": moves,
                         "reward": total, "success": step.done, "checkpoint": checkpoint})

    return {
        "algorithm": algorithm,
        "config": asdict(config),
        "exploratory": config.gamma < 1,
        "minimum_moves": solution.minimum_moves,
        "q": agent.q,
        "q_snapshots": snapshots,
        "history": history,
        "training": summarize(history, solution.minimum_moves),
        "checkpoints": checkpoints,
        "evaluation": greedy_eval(),
        "policy_agreement": policy_agreement(agent.q, solution),
        "convergence_episode": convergence_episode(checkpoints, config.stable_checkpoints),
    }
