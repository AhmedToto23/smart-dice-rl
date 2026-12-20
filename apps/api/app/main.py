
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.experiments import router as experiments_router
from app.api.research import router as research_router
from app.api.training import router as training_router
from app.engine.boards import DEMO_BOARDS
from app.engine.game import BoardConfig
from app.engine.manager import game_manager
from app.engine.solver import shortest_path_from, solve_board
from app.jobs import job_manager
from app.schemas.game import (
    BoardConfigResponse,
    GameStartRequest,
    GameStartResponse,
    GameStateResponse,
    GameStepRequest,
    GameStepResponse,
    HintResponse,
    PresetBoardResponse,
    SolverResponse,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    job_manager.cancel_all()  # let the server stop without waiting for long training


app = FastAPI(
    lifespan=lifespan,
    title="SMART DICE RL API",
    description=(
        "Interactive Reinforcement Learning Board Game "
        "and Research Visualization"
    ),
    version="0.2.0",
)


app.include_router(training_router)
app.include_router(research_router)
app.include_router(experiments_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "ok",
        "service": "SMART DICE RL API",
        "version": "0.2.0",
    }


@app.get("/")
async def root():
    return {
        "message": "Welcome to SMART DICE RL",
        "documentation": "/docs",
    }


def build_state_response(environment) -> GameStateResponse:
    return GameStateResponse(
        position=environment.position,
        done=environment.done,
        valid_actions=environment.get_valid_actions(),
        action_mask=environment.get_action_mask(),
    )


def build_solver_response(result) -> SolverResponse:
    return SolverResponse(
        reachable=result.reachable,
        minimum_moves=result.minimum_moves,
        optimal_path=result.optimal_path,
        optimal_actions=result.optimal_actions,
        distance_to_goal=result.distance_to_goal,
    )


@app.get("/api/v1/boards", response_model=list[PresetBoardResponse])
async def list_boards():
    return [
        PresetBoardResponse(
            id=board_id,
            source="demo",
            minimum_moves=solve_board(config).minimum_moves,
            board=BoardConfigResponse(
                size=config.size,
                snakes=config.snakes,
                ladders=config.ladders,
            ),
        )
        for board_id, config in DEMO_BOARDS.items()
    ]


@app.get("/api/v1/games/{game_id}/hint", response_model=HintResponse)
async def get_hint(game_id: str):
    try:
        session = game_manager.get_game(game_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    position = session.environment.position
    solution = session.solver_result
    return HintResponse(
        position=position,
        distance_to_goal=solution.distance_to_goal.get(position),
        recommended_actions=solution.optimal_actions.get(position, []),
        path=shortest_path_from(position, session.config, solution),
    )


@app.post(
    "/api/v1/games",
    response_model=GameStartResponse,
)
async def create_game(request: GameStartRequest):
    try:
        config = BoardConfig(
            size=request.board.size,
            snakes=request.board.snakes,
            ladders=request.board.ladders,
        )

        session = game_manager.create_game(config)

        return GameStartResponse(
            game_id=session.game_id,
            board=BoardConfigResponse(
                size=config.size,
                snakes=config.snakes,
                ladders=config.ladders,
            ),
            state=build_state_response(session.environment),
            solver=build_solver_response(session.solver_result),
        )

    except (ValueError, TypeError) as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error


@app.get(
    "/api/v1/games/{game_id}",
    response_model=GameStartResponse,
)
async def get_game(game_id: str):
    try:
        session = game_manager.get_game(game_id)

        return GameStartResponse(
            game_id=session.game_id,
            board=BoardConfigResponse(
                size=session.config.size,
                snakes=session.config.snakes,
                ladders=session.config.ladders,
            ),
            state=build_state_response(session.environment),
            solver=build_solver_response(session.solver_result),
        )

    except KeyError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@app.post(
    "/api/v1/games/step",
    response_model=GameStepResponse,
)
async def step_game(request: GameStepRequest):
    try:
        session = game_manager.get_game(request.game_id)
        result = session.environment.step(request.action)

        return GameStepResponse(
            game_id=session.game_id,
            previous_position=result.previous_position,
            dice_value=result.dice_value,
            landing_position=result.landing_position,
            final_position=result.final_position,
            transition_type=result.transition_type,
            reward=result.reward,
            done=result.done,
            valid_actions=result.valid_actions,
            action_mask=session.environment.get_action_mask(),
        )

    except KeyError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except (ValueError, TypeError, RuntimeError) as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error


@app.post(
    "/api/v1/games/{game_id}/reset",
    response_model=GameStateResponse,
)
async def reset_game(game_id: str):
    try:
        session = game_manager.reset_game(game_id)
        return build_state_response(session.environment)

    except KeyError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@app.delete("/api/v1/games/{game_id}")
async def delete_game(game_id: str):
    try:
        game_manager.remove_game(game_id)
        return {
            "message": "Game deleted successfully.",
            "game_id": game_id,
        }

    except KeyError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error
