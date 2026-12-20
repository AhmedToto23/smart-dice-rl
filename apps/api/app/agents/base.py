import numpy as np


class TabularAgent:
    """Q(s,a) += alpha * [r + gamma * bootstrap(s') - Q(s,a)]; terminal s' bootstraps 0."""

    on_policy = False  # True: the next action is chosen before the update and then executed

    def __init__(self, size: int, alpha: float, gamma: float):
        self.q = np.zeros((size + 1, 7))
        self.alpha, self.gamma = alpha, gamma

    def bootstrap(self, state: int, valid: list[int], next_action: int | None, epsilon: float) -> float:
        raise NotImplementedError

    def update(self, state, action, reward, next_state, next_valid, terminal, next_action=None, epsilon=0.0):
        future = 0.0 if terminal else self.bootstrap(next_state, next_valid, next_action, epsilon)
        self.q[state, action] += self.alpha * (reward + self.gamma * future - self.q[state, action])
