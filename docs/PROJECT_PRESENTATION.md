# SMART DICE — Project Presentation Guide

**Project:** SMART DICE BOARD GAME — Learning to Win Using Reinforcement Learning

This guide is written for a university project discussion and live demonstration. It explains what the project does, how the game and learning methods are formulated, what the stored historical data shows, and which claims must not be made.

**Status statement to use:** this is an educational research project, not a published paper and not a publication-ready study. The historical results come from stored notebook runs. The notebook’s algorithm implementations have not been independently audited, and the original 1,350 experiments were not rerun for this project.

---

## 1. Problem statement and motivation

Snakes and ladders is normally a game of chance: the player rolls a die and the board decides the outcome. This project turns the die roll into a decision. The player chooses a value from 1 to 6, subject to the rule that the piece may not overshoot the final square. The question is:

> Can a tabular reinforcement-learning agent learn which die value to choose in every square, and how does its learned policy compare with the exact optimum?

The game is small, deterministic and fully observable. That makes it possible to compute the exact shortest path with breadth-first search (BFS). The project can therefore compare what an agent learned with the true optimum instead of relying only on win rate.

The motivation is educational:

- It is a finite MDP that can be solved exactly.
- It separates decision-making from randomness: the environment is deterministic, and the randomness in training comes from the agent’s exploration and tie-breaking.
- It supports a direct comparison of three standard tabular algorithms: Q-Learning, SARSA and Expected SARSA.
- It exposes common interpretation traps: a high final score is not the same as sustained convergence, and policy agreement is not proof of learning.

The web application has two deliberately separate parts:

1. **Interactive Lab:** play the game, train new demo agents, and inspect their policies.
2. **Historical Research:** read-only dashboard for the stored notebook experiments.

Results produced in the Lab are demonstration results. They are never mixed with the historical data.

---

## 2. Game rules and mathematical formulation

### 2.1 Board

A board has:

- \(N\) squares, numbered \(1\) to \(N\).
- A start square \(1\).
- A goal square \(N\).
- A set of snakes, each mapping a head square to a lower tail square.
- A set of ladders, each mapping a bottom square to a higher top square.

A square cannot be both a snake head and a ladder bottom. The goal square is not a jump endpoint.

### 2.2 A move

At square \(s\), the player chooses a die value \(a \in \{1,\ldots,6\}\). The action is legal only if

\[
s + a \le N.
\]

The piece first lands on \(s+a\). If that square is a snake head or a ladder bottom, exactly one jump is applied. Transitions never chain: the piece does not move from a snake tail to another ladder, for example.

Formally, define a jump function:

\[
f(s,a) =
\begin{cases}
\text{snake}(s+a), & \text{if } s+a \text{ is a snake head},\\
\text{ladder}(s+a), & \text{if } s+a \text{ is a ladder bottom},\\
s+a, & \text{otherwise}.
\end{cases}
\]

Only one of the two jump cases can apply because a square cannot be both a snake head and a ladder bottom.

### 2.3 Terminal condition and reward

- The episode starts at square \(1\).
- The episode ends immediately when the piece reaches square \(N\) **exactly**.
- Every legal move, including the final move, gives reward \(-1\).
- There is no reward for an illegal action because illegal actions are not part of the action space.

With discount factor \(\gamma = 1\), an episode that finishes in \(T\) moves has return

\[
G = \sum_{t=0}^{T-1} \gamma^t r_{t+1} = -T.
\]

Maximizing return therefore means minimizing the number of moves. Because the game is deterministic, the optimal policy is a shortest-path policy.

For a reachable non-terminal square \(s\) that can still reach \(N\), let \(d(s)\) be the fewest moves from \(s\) to \(N\). Then the exact values are

\[
V^*(s) = -d(s),
\qquad
Q^*(s,a) = -\left(1 + d(f(s,a))\right).
\]

The Bellman optimality equation is

\[
V^*(s) = \min_{a \in A(s)} \left[1 + V^*(f(s,a))\right].
\]

This is why an exact oracle is possible: BFS can compute \(d(s)\) directly.

### 2.4 Why the action set is state-dependent

At square \(s\), the legal action set is

\[
A(s) = \{a \in \{1,\ldots,6\} : s+a \le N\}.
\]

Near the goal, for example at square \(N-2\), only actions \(1\) and \(2\) are legal. At the goal, \(A(N)=\varnothing\) and the episode is over.

---

## 3. MDP formulation

The game is a finite, episodic, deterministic MDP with a stochastic behaviour policy during training.

| Element | Definition |
|---|---|
| **State** \(s\) | The current square, \(s \in \{1,\ldots,N\}\). The board is fixed and fully observable. |
| **Action** \(a\) | A chosen die value. The legal set is \(A(s)=\{a \in \{1,\ldots,6\}: s+a \le N\}\). |
| **Transition** | Deterministic: \(s' = f(s,a)\), including at most one snake or ladder. |
| **Reward** | \(r(s,a,s')=-1\) for every legal move, including the move that reaches \(N\). |
| **Terminal condition** | \(s'=N\). The terminal state has no actions and no future reward. |
| **Discount** | \(\gamma=1\) for the primary shortest-path objective. The Arena marks \(\gamma<1\) as exploratory. |
| **Horizon** | Episodic. The Lab also has a step limit for training and evaluation; a step-limited episode is truncated, not terminal. |

The transition is deterministic, but the training behaviour is not: the agent chooses actions with an \(\epsilon\)-greedy rule. This distinction matters when explaining Q-Learning versus SARSA.

---

## 4. Why invalid actions are masked

Actions that would overshoot \(N\) are removed from the action space (equivalently, an action mask is applied). This is necessary for several reasons.

1. **The environment does not allow overshooting.** A move with \(s+a>N\) is invalid by the game rules. Exposing it to the learner would create transitions that the real game cannot execute.
2. **The maximum must be taken over legal actions only.** In Q-Learning,
   \[
   \max_{a' \in A(s')} Q(s',a')
   \]
   must ignore dice values that cannot be played from \(s'\). Otherwise the agent could bootstrap from a fictional action.
3. **Exploration must stay legal.** The \(\epsilon\)-greedy policy samples uniformly from \(A(s)\), not from all six dice values. Near the goal, this prevents wasted exploration on impossible moves.
4. **SARSA needs a legal next action.** The next action \(a'\) used in the SARSA update must belong to \(A(s')\).
5. **Terminal states have no actions.** At \(s=N\), \(A(N)=\varnothing\). The update uses a zero future term instead of trying to maximize over an empty set.

The Policy Explorer also uses the mask: it only evaluates legal dice in each square.

---

## 5. Why exact finishing is required

The goal must be reached exactly: a move that would pass \(N\) is illegal, not an automatic win or a bounce-back.

This choice gives the project:

- a **well-defined terminal state** \(N\);
- a **well-defined shortest path**: every episode ends at the same state;
- a **clean unit-cost objective**: every legal move costs exactly one reward unit;
- a direct comparison with BFS, which computes the minimum number of legal moves;
- a meaningful action mask near the goal.

A common alternative in casual snakes-and-ladders is to bounce back from the goal. That changes the transition rule and makes the shortest-path interpretation less direct. This project deliberately uses exact finishing and documents it as a rule.

---

## 6. Q-Learning, SARSA and Expected SARSA

All three methods are tabular. They store a value \(Q(s,a)\) for each legal state-action pair. The table starts at zero. Illegal actions are not used.

### 6.1 Behaviour policy

During training the agent uses \(\epsilon\)-greedy exploration:

- with probability \(\epsilon\), choose uniformly from the legal actions \(A(s)\);
- otherwise choose uniformly among the greedy actions, i.e. the legal actions with the largest Q-value (ties are broken randomly).

The greedy set is written as

\[
G(s) = \left\{a \in A(s) : Q(s,a) \ge \max_{b \in A(s)} Q(s,b) - 10^{-12}\right\}.
\]

The small tolerance treats numerically equal values as ties.

### 6.2 Q-Learning (off-policy)

\[
Q(s,a) \leftarrow Q(s,a) + \alpha \left[r + \gamma \max_{a' \in A(s')} Q(s',a') - Q(s,a)\right].
\]

Q-Learning updates toward the best legal next action, whether or not the behaviour policy would actually take it. It is off-policy: the target is greedy, while the data-generating behaviour is exploratory.

### 6.3 SARSA (on-policy)

SARSA first chooses the next action \(a'\) using the current \(\epsilon\)-greedy policy, then updates toward the value of that action:

\[
Q(s,a) \leftarrow Q(s,a) + \alpha \left[r + \gamma Q(s',a') - Q(s,a)\right].
\]

The same chosen action is then executed. It is on-policy because the update uses the action the behaviour policy actually selected.

### 6.4 Expected SARSA

Expected SARSA replaces the sampled next action with its expectation under the \(\epsilon\)-greedy policy:

\[
Q(s,a) \leftarrow Q(s,a) + \alpha \left[r + \gamma \sum_{a' \in A(s')} \pi(a' \mid s') Q(s',a') - Q(s,a)\right].
\]

For the \(\epsilon\)-greedy policy used here,

\[
\pi(a' \mid s') =
\begin{cases}
\dfrac{\epsilon}{|A(s')|} + \dfrac{1-\epsilon}{|G(s')|}, & a' \in G(s'),\\[6pt]
\dfrac{\epsilon}{|A(s')|}, & \text{otherwise}.
\end{cases}
\]

This averages over all legal next actions instead of relying on one sampled action.

### 6.5 Terminal and truncated transitions

If \(s'=N\), the episode is terminal and the future term is zero:

\[
Q(s,a) \leftarrow Q(s,a) + \alpha\left[r - Q(s,a)\right].
\]

If a training episode is cut off by the step limit, it is **truncated**, not terminal. The last update still bootstraps from \(s'\), because the state is not a real terminal state. The Lab records truncated episodes separately.

---

## 7. Mathematical differences and interpretation

| Method | Target for the next state | Policy type | Main difference |
|---|---|---|---|
| Q-Learning | \(\max_{a' \in A(s')} Q(s',a')\) | Off-policy | Learns the greedy target while exploring |
| SARSA | \(Q(s',a')\) for the sampled next action | On-policy | The target includes the exploratory action actually taken |
| Expected SARSA | \(\sum_{a'} \pi(a' \mid s') Q(s',a')\) | On-policy expectation | Averages over the behaviour policy instead of sampling one action |

Standard interpretation:

- Q-Learning separates the learned target from the exploratory behaviour.
- SARSA evaluates the policy that is actually being followed, exploration included.
- Expected SARSA keeps the on-policy expectation but removes the sampling noise of choosing a single \(a'\).

These are descriptions of the update rules. They are **not** claims that one algorithm is better in this project. The historical study is descriptive, and this project does not provide a significance test that would support a ranking.

---

## 8. BFS oracle and its role

Breadth-first search is an exact solver for this deterministic board.

The implementation used by the Lab and the research metrics:

1. Explores forward from square \(1\) using only legal actions and one jump per move.
2. Builds the reverse graph.
3. Runs BFS backwards from the goal \(N\) to obtain \(d(s)\), the minimum number of moves from each reachable square.
4. Marks an action \(a\) as optimal in state \(s\) when
   \[
   d(f(s,a)) = d(s) - 1.
   \]
5. Returns the minimum number of moves, one shortest route, and all optimal actions for each reachable square.

BFS is an **oracle benchmark**, not a learning method. It is used for:

- the Playground’s “Show BFS hint”;
- the Arena’s BFS minimum and optimality gap;
- policy agreement in the Arena;
- the Policy Explorer’s square-by-square comparison;
- the historical M1, M2 and M3 metrics;
- the eligible-state definition in the historical metrics engine.

BFS assumes the rules are known. The learning agents do not receive the BFS table; they learn only from reward.

---

## 9. System architecture

```text
Browser
  |
  | HTTP / JSON
  v
Next.js 16 + React 19 frontend
  - Overview, Game Playground, Algorithm Arena,
    Policy Explorer, Historical Research, About
  |
  v
FastAPI backend (/api/v1)
  - game sessions and BFS hints
  - one background training worker
  - evaluation and policy analysis
  - read-only historical research endpoints
  |
  +--> NumPy tabular RL engine
  |      game rules, BFS, Q-tables, training, evaluation
  |
  +--> data/v1/
         boards.json, runs.csv, checkpoints.csv.gz,
         q_tables.npz, curves.npz, manifest.json
```

Key implementation facts:

- The backend is a single local process.
- Games and training jobs are held in memory. Restarting the backend loses them.
- Training jobs run in one background worker, so jobs are queued rather than executed in parallel.
- The historical research service loads `data/v1/` on first use, verifies file and board hashes, and keeps the verified snapshot until restart.
- The frontend does not train models. It submits jobs, polls progress, and renders results.

---

## 10. Backend and frontend responsibilities

### Backend

- Validate board configurations and actions.
- Implement the deterministic game rules.
- Compute BFS distances, optimal actions and hints.
- Run Q-Learning, SARSA and Expected SARSA training in a background job.
- Perform greedy evaluation and compute Lab metrics.
- Analyze a trained Q-table square by square for the Policy Explorer.
- Serve the historical dataset through GET-only research endpoints.
- Verify dataset integrity and refuse to serve inconsistent data.

### Frontend

- Render the board, move history, hints and controls.
- Submit Arena training settings and poll job status.
- Display training progress, evaluation results and comparison charts.
- Load a completed job’s policy and compare it with BFS.
- Load historical overview, metrics, curves, run details and Q-tables from the read-only API.
- Keep Lab and historical results visually and conceptually separate.

---

## 11. Training workflow and evaluation

### 11.1 Lab workflow

1. The user chooses a demo board, an algorithm and hyperparameters in the **Algorithm Arena**.
2. The frontend sends `POST /api/v1/training/jobs`.
3. The backend queues the job and returns a job ID.
4. One background worker trains the agent and reports progress.
5. Greedy evaluation runs every 50 episodes by default and once at the end.
6. When the job completes, the frontend fetches the result, including training history, evaluation, Q-table, policy agreement and convergence episode.
7. The user can open the **Policy Explorer** for a square-by-square comparison with BFS.

Default Arena settings:

| Setting | Default |
|---|---|
| Episodes | 2,000 |
| Maximum steps per episode | 500 |
| Learning rate \(\alpha\) | 0.1 |
| Discount \(\gamma\) | 1.0 |
| Initial \(\epsilon\) | 1.0 |
| Minimum \(\epsilon\) | 0.05 |
| \(\epsilon\) decay | 0.995 per episode |
| Evaluation episodes | 100 |
| Seed | 0 |
| Greedy evaluation interval | Every 50 episodes |

These defaults are demonstration settings. The historical protocol uses different budgets and schedules.

### 11.2 Evaluation

The evaluation policy is greedy: no exploration. Ties are still broken randomly. The backend reports:

- success rate over evaluation episodes;
- mean moves over successful episodes only;
- mean reward over all episodes, including truncated ones;
- BFS gap: mean successful moves minus the BFS minimum;
- truncated rate;
- policy agreement;
- convergence episode.

### 11.3 Lab convergence definition

The Arena’s “converged at episode” is:

> the first checkpoint of the final unbroken run of at least three checkpoints, 50 episodes apart, in which success is 100% and the BFS gap is zero.

This is the project’s own Lab definition. It is **not** the historical notebook’s measure, and it must not be compared with the historical final-checkpoint counts.

### 11.4 Policy Explorer

The Policy Explorer compares the greedy policy from a trained Q-table with BFS in every reachable, occupiable, solvable, non-goal square.

It labels a square:

- **agree** if every greedy action is BFS-optimal;
- **disagree** if no greedy action is BFS-optimal;
- **ambiguous** if a legal action was never tried (its Q-value is still exactly zero) or if a greedy tie mixes optimal and non-optimal actions.

The Explorer’s “strict agreement” is stricter than the historical M1/M2 metrics: ambiguous squares count as zero. This is why the Explorer and the research dashboard can show different numbers for the same learned policy.

---

## 12. Historical experiment design

The historical dataset is stored in `data/v1/`. It was exported from the original notebook results and is served read-only.

| Design element | Value |
|---|---|
| Boards | 30 original boards |
| Boards per size | 10 for \(N=30\), 10 for \(N=50\), 10 for \(N=100\) |
| Algorithms | Q-Learning, SARSA, Expected SARSA |
| Learning rates | 0.1, 0.3, 0.5 |
| Replicates | 5 per board × algorithm × learning-rate configuration |
| Configurations | 30 boards × 3 algorithms × 3 learning rates = 270 |
| Runs | 1,350 |
| Checkpoints per run | 10 greedy evaluations |
| Total checkpoints | 13,500 |
| Evaluation episodes per checkpoint | 100 |
| Training episodes | 1,000 (N=30), 3,000 (N=50), 5,000 (N=100) |
| Total training episodes | 4,050,000 |
| Discount | \(\gamma=1\) |
| Exploration | \(\epsilon\) from 1.0 down to 0.05, with size-specific stored decay rates |
| Stored Q-tables | 1,350 |
| Training step cap | No value is recorded in the exported run configuration |

Checkpoint spacing is also size-specific: every 100 episodes for N=30, every 300 for N=50, and every 500 for N=100. Each run therefore has exactly 10 checkpoints.

The exported files are:

- `boards.json`: board layouts and hashes;
- `runs.csv`: run configuration and final metrics;
- `checkpoints.csv.gz`: greedy evaluation history;
- `q_tables.npz`: final Q-table per run;
- `curves.npz`: per-episode training step arrays;
- `manifest.json`: counts, file hashes, board hashes and provenance.

The dataset is checked by hash against `manifest.json`. The metrics engine reproduces the stored tables from the Q-tables and checkpoints. The original notebook was read for provenance but was not executed by this project, and the 1,350 experiments were not rerun.

---

## 13. Metrics M1, M2 and M3

The historical policy metrics compare the greedy policy of a stored Q-table with BFS.

### 13.1 Eligible states

Let \(S\) be the set of squares that are:

- reachable from square 1;
- not the goal;
- not a snake head or ladder bottom (the piece never rests there);
- still able to reach the goal (dead ends are excluded).

For each \(s \in S\):

- \(G(s)\): the greedy actions, using a \(10^{-12}\) tie tolerance;
- \(O(s)\): the BFS-optimal actions.

### 13.2 Definitions

\[
M1 = \frac{1}{|S|}\sum_{s \in S} \mathbf{1}\left[G(s) \subseteq O(s)\right]
\]

M1 is the share of eligible states where **every** greedy action is optimal. It is all-or-nothing per state.

\[
M2 = \frac{1}{|S|}\sum_{s \in S} \frac{|G(s) \cap O(s)|}{|G(s)|}
\]

M2 is the mean, over eligible states, of the share of greedy actions that are optimal. A state with a mixed tie receives partial credit. **M2 is the primary historical metric.**

\[
M3 = \frac{\sum_{s \in S} |G(s) \cap O(s)|}{\sum_{s \in S} |G(s)|}
\]

M3 pools all greedy actions, so states with more tied actions contribute more weight. M3 is not a mean over states.

### 13.3 Important distinctions

- M1, M2 and M3 use different denominators. They answer different questions and should not be treated as interchangeable.
- M2 is not the Policy Explorer’s “strict agreement”. The Explorer excludes ambiguous squares; M2 gives partial credit for ties.
- The Arena’s policy agreement is computed on new demo runs with different boards and settings. It is not the historical M2.
- These metrics evaluate the final Q-table’s greedy policy. They do not measure how stable learning was during training.

### 13.4 Other historical measures

- **Speed:** the first checkpoint with success rate 1 and gap 0, expressed as a fraction of the episode budget. A never-optimal run is censored and stored as 1.0.
- **Stability:** the number of non-optimal checkpoints after the first optimal checkpoint. A never-optimal run is stored as 0 regressions by the notebook’s definition.
- **Censoring flag:** distinguishes a genuinely fast run from a never-optimal run whose speed is stored as 1.0.

---

## 14. Historical results and their correct interpretation

The figures below were read from the verified `data/v1/` dataset and the existing metrics engine. No historical experiment was rerun.

### 14.1 Dataset-level figures

| Result | Value |
|---|---|
| Historical runs | 1,350 |
| Boards | 30 |
| Checkpoints | 13,500 |
| Training episodes | 4,050,000 |
| Runs optimal at the final checkpoint | 1,331 / 1,350 (98.6%) |
| Configurations where all five replicates were optimal at the final checkpoint | 259 / 270 (95.9%) |
| Mean M2 over all runs | 0.8173 |
| Runs with full success at the final evaluation | 1,350 / 1,350 |
| Runs never optimal at any checkpoint (censored) | 1 |
| Runs that regressed after first becoming optimal | 119 |

A run is counted as “optimal at the final checkpoint” when its final 100-episode greedy evaluation has success rate 1 and gap 0. “Full success” is weaker: the agent reached the goal in every evaluation episode but may have used more than the minimum number of moves. That is why 1,350 runs have full final success while 1,331 are final-checkpoint optimal.

The 270 configurations are 30 boards × 3 algorithms × 3 learning rates. Each configuration has five replicates. For 259 of the 270 configurations, **all five replicates** were optimal at the final checkpoint. This is a configuration-level statement, not a count of 259 runs, and it still describes only the final checkpoint.

### 14.2 Descriptive algorithm summary

These are run-level descriptive means. They are not a ranking and no significance test is reported here.

| Algorithm | Runs | Runs optimal at final checkpoint | Mean M2 over runs |
|---|---:|---:|---:|
| Q-Learning | 450 | 450 | 0.8165 |
| SARSA | 450 | 431 | 0.8057 |
| Expected SARSA | 450 | 450 | 0.8297 |

The run-level M2 mean by board size in this dataset is also descriptive: N=30: 0.8392, N=50: 0.8650, N=100: 0.7477. Board layouts, state-space sizes and training budgets differ, so this pattern must not be presented as a causal finding.

### 14.3 One meaningful result to discuss

A useful result is the gap between “optimal at the final checkpoint” and “sustained convergence”:

- 1,331 runs finish optimal at the final checkpoint;
- 119 runs regress after first becoming optimal;
- one run never reaches an optimal checkpoint at all.

The censored run is run 1127: N=100, SARSA, \(\alpha=0.5\), replicate 2. Its final success rate is 1.0, but its final gap is 1.0 move. It is therefore censored: speed is stored as 1.0 and regressions as 0 by definition. Those stored values must not be read as “fastest” and “most stable”.

This is the correct interpretation:

- The final checkpoint is a snapshot, not a convergence proof.
- A high final optimality count does not show that learning was monotonic.
- The historical dataset has only 10 checkpoints per run. A final-checkpoint count alone cannot establish sustained convergence; that would require an unbroken optimal run across checkpoints and beyond the observed budget.
- The one censored run shows why the censoring flag matters when reading speed and stability.

### 14.4 What must not be claimed

- Do not claim that one algorithm is significantly better. The dataset is descriptive and no significance test is presented.
- Do not claim that 259/270 proves sustained convergence.
- Do not claim that the Lab’s “converged at episode” matches the historical results.
- Do not describe the results as publication-ready.
- Do not invent p-values, confidence intervals or literature support.
- Do not say the original experiments were rerun. They were exported and their metrics were reproduced; the training itself was not repeated.

---

## 15. Research limitations

1. **Algorithm audit pending.** The notebook’s implementations of Q-Learning, SARSA, Expected SARSA, board generation, seeds and training loop have not been independently audited. The project uses the stored outputs and reproduces the metrics, but that is not the same as auditing the code that produced them.
2. **No rerun of the 1,350 experiments.** The historical results are stored artifacts. The project did not retrain the agents to reproduce them.
3. **Final-checkpoint snapshots.** Ten checkpoints per run are sparse. Final optimality is not sustained convergence.
4. **Descriptive study.** There are five replicates per configuration and 30 boards. The project does not include inferential statistics or a formal ranking.
5. **Metric limitations.** M1, M2 and M3 use a fixed tie tolerance and treat untried actions as their initial Q-value of zero. They do not record visit counts or confidence in a Q-value.
6. **Censoring conventions.** A never-optimal run has speed 1.0 and 0 regressions by definition. These values are not comparable to genuine fast/stable runs without the censoring flag.
7. **Lab and historical data are not comparable.** The Arena uses different demo boards, training budgets, evaluation schedules and a different convergence definition.
8. **Lab limitations.** The Arena uses one background worker, in-memory jobs and demo boards. One seed cannot support an algorithm ranking.
9. **No literature review or novelty claim.** The project is an educational implementation of standard tabular methods. It does not claim a new algorithm or a new theoretical result.

---

## 16. Future work

1. Independently audit the notebook’s algorithm implementations and training protocol.
2. Re-run a controlled subset of the historical protocol and compare it with the stored results.
3. Add more seeds, boards and statistical analysis before making any comparative claim.
4. Define and measure sustained convergence with denser checkpoints, rather than relying on the final checkpoint.
5. Record visit counts and uncertainty so that rarely tried actions can be distinguished from well-learned ones.
6. Compare the Lab and historical protocols under matched boards, budgets and evaluation settings.
7. Persist jobs or add a database if the project needs results to survive server restarts.
8. Add optional baselines to the Arena’s comparison, while keeping BFS clearly labelled as an oracle.
9. Add real screenshots and a licence before public release.

---

## Anticipated discussion questions

**Why let the player choose the die value?**
It turns a game of chance into a sequential decision problem. The action space becomes meaningful, BFS can compute the exact optimum, and a learned policy can be compared with that optimum square by square.

**Why use a deterministic game?**
Determinism isolates the learning problem. The only randomness in training comes from exploration, tie-breaking and evaluation. It also makes the BFS oracle exact.

**Why not use a standard random-dice snakes-and-ladders game?**
Then the agent would have no action to choose (or chance would have to be part of the model), and the comparison with a deterministic shortest path would be less direct. The project is intentionally a controlled teaching environment, not a realistic game simulation.

**What does M2 mean in one sentence?**
For each eligible square, M2 measures the share of the agent’s greedy dice that are BFS-optimal, then averages those shares over eligible squares; M2 is the primary historical metric.

**Why does the Policy Explorer’s agreement differ from the dashboard’s M1/M2?**
They use different denominators and ambiguity rules. The Explorer’s strict agreement counts ambiguous squares as zero; M2 gives partial credit for mixed ties, and M1 is all-or-nothing per state.

**Does 259/270 mean the agents converged?**
No. It means that for 259 of 270 board × algorithm × learning-rate configurations, all five replicates were optimal at the final checkpoint. It is a final-snapshot statement, not evidence of sustained convergence.

**Is one algorithm better?**
The dataset shows descriptive differences, but no significance test is presented and the study is not designed to rank algorithms. The correct answer is that this project does not establish superiority.

**Were the 1,350 experiments rerun?**
No. The original results were exported from stored artifacts, checked by hash, and the metrics were reproduced from the stored Q-tables and checkpoints. The training runs themselves were not repeated.

**Is this publication-ready?**
No. The notebook implementations have not been audited, the experiments were not rerun, the analysis is descriptive, and there is no literature review or novelty claim.
