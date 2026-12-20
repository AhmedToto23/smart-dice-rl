# Smart Dice Board Game: Learning to Win Using Reinforcement Learning

An interactive web-based research and educational lab for a Snakes and Ladders game in which the player **chooses the die value** rather than relying on a random roll.

The project implements and compares three tabular Reinforcement Learning algorithms:

- Q-Learning
- SARSA
- Expected SARSA

It supports deterministic, stochastic, and dynamic board environments, with BFS benchmarking, optimal-policy comparison, training analytics, and performance evaluation.

You can play the game, train RL agents, and explore how they learn to make decisions.

> This is an educational research project, not a published scientific paper.

## Documentation

| File | Content |
|---|---|
| `docs/PROJECT_PRESENTATION.md` | Problem, MDP, equations, BFS, results, and discussion questions |
| `docs/DEMO_GUIDE.md` | Timed live-demonstration script and exact claims |

## Project Structure

- `apps/web/` — Interactive frontend
- `apps/api/` — Backend API and RL environment
- `data/` — Research datasets and saved experiment data
- `artifacts/` — Experiment results and reproducibility artifacts
- `docs/` — Project documentation
- `tests/` — Automated tests

## Algorithms

The project compares Q-Learning, SARSA, and Expected SARSA under different board configurations and transition settings.

## Benchmarking

Breadth-First Search (BFS) provides an exact optimal benchmark for deterministic environments, allowing the learned policies to be evaluated against the optimal solution.

## Purpose

The project demonstrates how Reinforcement Learning agents learn decision-making strategies in a controlled board-game environment and how different learning algorithms perform under varying conditions.
