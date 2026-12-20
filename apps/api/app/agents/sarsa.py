from app.agents.base import TabularAgent


class Sarsa(TabularAgent):
    on_policy = True

    def bootstrap(self, state, valid, next_action, epsilon):
        if next_action not in valid:
            raise ValueError("SARSA needs the valid next action chosen by the behaviour policy.")
        return self.q[state, next_action]
