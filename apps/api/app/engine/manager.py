
from uuid import uuid4

from app.engine.game import BoardConfig, SmartDiceEnvironment
from app.engine.solver import solve_board, BFSResult


class GameSession:
    """Stores one active game and its optimal solution."""

    def __init__(self, config: BoardConfig):
        self.game_id = str(uuid4())
        self.config = config
        self.environment = SmartDiceEnvironment(config)
        self.solver_result: BFSResult = solve_board(config)


class GameManager:
    """Manages active game sessions."""

    MAX_SESSIONS = 500  # closed browser tabs never delete their games

    def __init__(self):
        self.sessions: dict[str, GameSession] = {}

    def create_game(self, config: BoardConfig) -> GameSession:
        session = GameSession(config)
        while len(self.sessions) >= self.MAX_SESSIONS:
            del self.sessions[next(iter(self.sessions))]  # oldest first
        self.sessions[session.game_id] = session
        return session

    def get_game(self, game_id: str) -> GameSession:
        session = self.sessions.get(game_id)

        if session is None:
            raise KeyError(f"Game '{game_id}' was not found.")

        return session

    def reset_game(self, game_id: str) -> GameSession:
        session = self.get_game(game_id)
        session.environment.reset()
        return session

    def remove_game(self, game_id: str) -> None:
        if game_id not in self.sessions:
            raise KeyError(f"Game '{game_id}' was not found.")

        del self.sessions[game_id]


# Shared manager instance for the API.
game_manager = GameManager()
