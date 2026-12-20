
from collections import deque
from dataclasses import dataclass

from app.engine.game import BoardConfig


@dataclass
class BFSResult:
    reachable: bool
    minimum_moves: int | None
    optimal_path: list[int]
    optimal_actions: dict[int, list[int]]
    distance_to_goal: dict[int, int]


def get_next_position(
    position: int,
    action: int,
    config: BoardConfig,
) -> int:
    """Apply one valid action and resolve one snake or ladder."""
    landing = position + action

    if landing in config.snakes:
        return config.snakes[landing]

    if landing in config.ladders:
        return config.ladders[landing]

    return landing


def solve_board(config: BoardConfig) -> BFSResult:
    """
    Solve the board for every state reachable from square 1.

    A reverse BFS from the goal gives each state's distance to the goal.
    An action is optimal in state s when it leads to a state exactly one
    move closer: distance[next_state] == distance[s] - 1.
    """
    start, goal = 1, config.size

    graph: dict[int, list[tuple[int, int]]] = {}
    reverse_graph: dict[int, list[int]] = {s: [] for s in range(1, goal + 1)}
    queue = deque([start])
    seen = {start}

    # Forward search: only states a player can actually occupy.
    while queue:
        position = queue.popleft()
        graph[position] = []
        if position == goal:
            continue
        for action in range(1, min(6, goal - position) + 1):
            next_position = get_next_position(position, action, config)
            graph[position].append((action, next_position))
            reverse_graph[next_position].append(position)
            if next_position not in seen:
                seen.add(next_position)
                queue.append(next_position)

    distance_to_goal = {goal: 0} if goal in seen else {}
    queue = deque(distance_to_goal)

    while queue:
        position = queue.popleft()
        for previous_position in reverse_graph[position]:
            if previous_position not in distance_to_goal:
                distance_to_goal[previous_position] = distance_to_goal[position] + 1
                queue.append(previous_position)

    optimal_actions = {
        position: [
            action
            for action, next_position in graph[position]
            if distance_to_goal.get(next_position) == distance - 1
        ]
        for position, distance in sorted(distance_to_goal.items())
        if position != goal
    }

    result = BFSResult(
        reachable=start in distance_to_goal,
        minimum_moves=distance_to_goal.get(start),
        optimal_path=[],
        optimal_actions=optimal_actions,
        distance_to_goal=distance_to_goal,
    )
    if result.reachable:
        steps = shortest_path_from(start, config, result)
        result.optimal_path = [start] + [step["final_position"] for step in steps]
    return result


def shortest_path_from(position: int, config: BoardConfig, result: BFSResult) -> list[dict]:
    """One shortest route from a position, as dice actions (smallest die on ties)."""
    steps = []
    while position != config.size and position in result.optimal_actions:
        action = result.optimal_actions[position][0]
        landing = position + action
        final = get_next_position(position, action, config)
        steps.append({
            "from_position": position,
            "dice_value": action,
            "landing_position": landing,
            "final_position": final,
        })
        position = final
    return steps


def require_solvable(config: BoardConfig) -> BFSResult:
    """Guard for training tasks: reject boards whose goal cannot be reached."""
    result = solve_board(config)
    if not result.reachable:
        raise ValueError("Board is unsolvable: the goal cannot be reached from square 1.")
    return result
