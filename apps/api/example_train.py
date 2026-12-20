"""Run from apps/api:  python example_train.py"""
import numpy as np

from app.agents.baselines import always_roll_six, random_action
from app.agents.trainer import AGENTS, train
from app.analytics.evaluation import evaluate
from app.engine.boards import DEMO_BOARDS

for name, board in DEMO_BOARDS.items():
    rng = np.random.default_rng(0)
    print(name, "random", evaluate(board, lambda env: random_action(env.get_valid_actions(), rng)))
    print(name, "roll-6", evaluate(board, lambda env: always_roll_six(env.get_valid_actions())))
    for algorithm in AGENTS:
        r = train(board, algorithm)
        e = r["evaluation"]
        print(name, algorithm, f"min={r['minimum_moves']} success={e['success_rate']} moves={e['mean_moves']} "
              f"gap={e['optimality_gap']} agreement={r['policy_agreement']:.3f} converged={r['convergence_episode']} "
              f"train_truncated={r['training']['truncated_rate']}")
