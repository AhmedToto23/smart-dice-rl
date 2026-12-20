from app.agents.base import TabularAgent


class QLearning(TabularAgent):
    def bootstrap(self, state, valid, next_action, epsilon):
        return max(self.q[state, a] for a in valid)
