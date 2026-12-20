from app.agents.base import TabularAgent
from app.agents.policies import action_probabilities


class ExpectedSarsa(TabularAgent):
    def bootstrap(self, state, valid, next_action, epsilon):
        probabilities = action_probabilities(self.q[state], valid, epsilon)
        return sum(p * self.q[state, a] for a, p in probabilities.items())
