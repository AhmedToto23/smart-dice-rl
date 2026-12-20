# SMART DICE RL
### Learning to Win Through Reinforcement Learning

An interactive Reinforcement Learning platform for training, evaluating, and analyzing intelligent agents in a configurable Snakes and Ladders environment.

**SMART DICE RL** combines a playable board game, multiple RL algorithms, an optimal-search baseline, and research-oriented experiment analysis in one full-stack application.

---

## Overview

SMART DICE RL explores how Reinforcement Learning agents learn to make decisions in a constrained board-game environment.

Unlike a traditional Snakes and Ladders game, the agent controls the dice outcome by selecting an action from the available values (1–6). It must learn a policy that reaches the goal while minimizing the number of moves.

The project provides:

- An interactive game with configurable boards.
- Three model-free Reinforcement Learning algorithms.
- A Breadth-First Search (BFS) solver for optimal-path analysis.
- Training experiments with configurable hyperparameters.
- Agent evaluation against classical baselines.
- Policy visualization and analysis.
- A separate historical research dashboard.
- A FastAPI backend and modern Next.js frontend.

## Key Features

| Feature | Description |
|---|---|
| Interactive Playground | Play the game and explore valid actions, transitions, and optimal hints. |
| RL Training | Train Q-Learning, SARSA, and Expected SARSA agents. |
| Experiment Management | Create, save, reload, and evaluate trained experiments. |
| Agent Arena | Compare trained agents and baseline strategies. |
| Policy Explorer | Inspect learned policies and their decisions across board states. |
| Historical Research | Explore a separate collection of previously stored research experiments. |
| Optimal Solver | Use BFS to calculate shortest paths and optimal actions. |
| Evaluation Analytics | Analyze success rates, move counts, optimality, and policy agreement. |

## Game Environment

The environment is inspired by Snakes and Ladders and is formulated as a Markov Decision Process (MDP).

### Game Rules

- The player starts at position `1`.
- The objective is to reach the final square `N`.
- At each step, the agent chooses a dice value between `1` and `6`.
- Actions that would overshoot the final square are invalid and masked.
- Landing on a snake moves the player downward.
- Landing on a ladder moves the player upward.
- At most one snake or ladder transition is applied per move; transitions are not chained.
- The episode terminates when the player reaches exactly `N`.

### Reward Function

The environment uses a step-based reward:

\[
r_t = -1
\]

Every legal move, including the final move, receives a reward of `-1`.

Therefore, maximizing the return is equivalent to minimizing the number of moves required to reach the goal.

### MDP Formulation

| Component | Definition |
|---|---|
| State | Current board position |
| Action | Selected dice value from 1 to 6 |
| Transition | Movement followed by a possible snake or ladder |
| Reward | -1 per legal move |
| Initial State | Position 1 |
| Terminal State | Position N |
| Objective | Minimize the number of moves |

## Reinforcement Learning Algorithms

The platform implements three model-free Temporal-Difference learning algorithms.

### 1. Q-Learning

An off-policy algorithm that learns action values using the maximum estimated value of the next state.

\[
Q(s,a) \leftarrow Q(s,a) +
\alpha \left[r + \gamma \max_{a'}Q(s',a')-Q(s,a)\right]
\]

### 2. SARSA

An on-policy algorithm that updates its estimate using the next action actually selected by the current policy.

\[
Q(s,a) \leftarrow Q(s,a) +
\alpha \left[r+\gamma Q(s',a')-Q(s,a)\right]
\]

### 3. Expected SARSA

An on-policy method that uses the expected value of the next state's actions instead of a single sampled action.

\[
Q(s,a) \leftarrow Q(s,a) +
\alpha \left[r+\gamma
\sum_{a'}\pi(a'|s')Q(s',a')-Q(s,a)\right]
\]

### Training Configuration

The training pipeline supports configurable parameters, including:

- Learning rate (`alpha`)
- Discount factor (`gamma`)
- Initial exploration rate (`epsilon`)
- Minimum exploration rate
- Epsilon decay
- Number of training episodes
- Maximum steps per episode
- Random seed
- Evaluation episodes

The agent uses epsilon-greedy exploration over valid actions.

Training and evaluation use independent random-number streams to support reproducibility.

## Optimal Solver and Baselines

The project implements a Breadth-First Search solver to establish an optimal reference.

BFS calculates:

- Whether the board is solvable.
- The minimum number of moves to reach the goal.
- An optimal path.
- Optimal actions for reachable states.
- Distance-to-goal information.

Trained agents are evaluated against:

1. **BFS Optimal Solver** — the shortest-path reference.
2. **Random Agent** — selects randomly among valid actions.
3. **Always-Roll-6 Agent** — selects the highest valid dice value whenever possible.

This makes it possible to evaluate learned behavior against both an optimal solution and simple baseline strategies.

## System Architecture

The application follows a frontend/backend architecture.

```text
                  SMART DICE RL
                        |
             +----------+----------+
             |                     |
        Next.js Frontend       FastAPI Backend
        React + TypeScript          |
             |              +-------+--------+
             |              |       |        |
          API Client      Engine  Agents  Analytics
             |              |       |        |
             +--------------+-------+--------+
                            |
                     Experiment Data
                            |
                  Research Visualization
```

### Frontend

- Next.js
- React
- TypeScript
- Tailwind CSS
- Recharts
- Framer Motion

### Backend

- Python
- FastAPI
- Pydantic
- NumPy
- Pandas

### Main Backend Modules

| Module | Responsibility |
|---|---|
| `engine/` | Game rules, board configurations, sessions, and BFS solver |
| `agents/` | Q-Learning, SARSA, Expected SARSA, and baseline policies |
| `analytics/` | Evaluation, metrics, benchmarking, and policy analysis |
| `api/` | Training, research, and experiment API routes |
| `schemas/` | Request and response validation |
| `jobs.py` | Background training job management |

## Research and Experimental Results

The project contains two distinct experiment collections. They are presented separately because they have different provenance and verification status.

### A. Interactive Lab — Newly Trained Experiments

The Interactive Lab contains **27 newly trained experiments**.

Experimental design:

| Parameter | Configuration |
|---|---|
| Algorithms | Q-Learning, SARSA, Expected SARSA |
| Board sizes | 30, 50, 100 squares |
| Random seeds | 0, 1, 2 |
| Total experiments | 27 |
| Learning rate | 0.1 |
| Discount factor | 1.0 |
| Initial epsilon | 1.0 |
| Minimum epsilon | 0.05 |
| Maximum steps | 500 |

Episode budgets were scaled by board size:

| Board | Training Episodes | Checkpoint Interval | BFS Minimum |
|---|---:|---:|---:|
| demo-30 | 2,000 | 50 | 3 |
| demo-50 | 4,000 | 100 | 4 |
| demo-100 | 8,000 | 200 | 7 |

#### Results

| Metric | Result |
|---|---:|
| Experiments | 27 |
| Greedy evaluation success | 100% |
| Mean optimality gap | 0 |
| Mean moves vs. BFS | Equal |
| Stable optimal runs across checkpoints | 3/3 per configuration |

All 27 saved experiments achieved 100% greedy evaluation success and matched the BFS minimum move count on their respective demo boards.

The saved experiments were also reloaded and reevaluated against their stored benchmark results.

**Important interpretation:** These results demonstrate successful greedy performance on the selected demo boards. They do not establish that every Q-table state has converged to an optimal policy. Policy agreement with BFS varies across board sizes and algorithms, and states outside the experienced trajectories may remain insufficiently explored.

The experiment set also uses only three seeds and one main hyperparameter configuration, so it should not be treated as sufficient evidence for a general algorithm ranking.

### B. Historical Research — Previously Stored Experiments

The Historical Research dashboard contains a separate collection of previously stored experiments.

Its original experimental design includes:

| Parameter | Configuration |
|---|---|
| Boards | 30 |
| Board sizes | 30, 50, 100 |
| Algorithms | Q-Learning, SARSA, Expected SARSA |
| Learning rates | 0.1, 0.3, 0.5 |
| Repetitions | 5 |
| Configurations | 270 |
| Historical runs | 1,350 |
| Total training episodes | 4.05 million |
| Checkpoints | 13,500 |

#### Historical Results

| Metric | Result |
|---|---:|
| Final checkpoint optimal runs | 1,331 / 1,350 |
| Final checkpoint optimality rate | 98.6% |
| Configurations with all five repetitions optimal | 259 / 270 |
| Final greedy evaluation success | 1,350 / 1,350 |
| Mean M2 | 0.8173 |

Algorithm-level historical results:

| Algorithm | Final Optimal Runs | Mean M2 |
|---|---:|---:|
| Q-Learning | 450 / 450 | 0.8165 |
| SARSA | 431 / 450 | 0.8057 |
| Expected SARSA | 450 / 450 | 0.8297 |

Mean M2 by learning rate:

| Learning Rate | Mean M2 |
|---|---:|
| 0.1 | 0.7381 |
| 0.3 | 0.8469 |
| 0.5 | 0.8669 |

#### Historical Data and Reproducibility Notes

These historical results are based on previously stored experiment artifacts.

The project recomputes metrics from stored Q-tables and checkpoints and checks them against the original exported results.

However:

- The original 1,350 training runs have not been rerun as part of the current verification.
- The original notebook implementation has not been independently audited in full.
- The historical results are descriptive and do not establish statistical significance.
- The historical results should not be interpreted as proof that one algorithm is universally superior.

The Interactive Lab and Historical Research collections are intentionally kept separate.

## Project Structure

```text
smart-dice-rl/
│
├── apps/
│   ├── api/
│   │   └── app/
│   │       ├── agents/
│   │       ├── analytics/
│   │       ├── api/
│   │       ├── engine/
│   │       ├── schemas/
│   │       ├── main.py
│   │       └── requirements.txt
│   │
│   └── web/
│       ├── src/
│       │   ├── app/
│       │   └── lib/
│       ├── e2e/
│       └── package.json
│
├── artifacts/
│   └── experiments/
│       └── v1/
│
├── data/
│   └── v1/
│
├── docs/
├── research/
├── reference/
├── tests/
│
├── research_metrics.py
├── export_results.py
├── run_lab_experiments.py
├── R1_REPORT.md
├── R2_REPORT.md
├── PROGRESS.md
└── README.md
```

## Getting Started

### Prerequisites

Install the following:

- Python 3.12
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/AhmedToto23/smart-dice-rl.git
cd smart-dice-rl
```

### 2. Start the Backend

Open a terminal:

```powershell
cd apps/api

python -m venv .venv
```

Activate the environment on Windows:

```powershell
.venv\Scripts\Activate.ps