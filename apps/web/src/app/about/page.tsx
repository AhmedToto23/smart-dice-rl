"use client";

import { useEffect, useState, type ReactNode } from "react";
import AppShell from "@/components/AppShell";
import { api, type PresetBoard } from "@/lib/api";

const sections = [
  ["overview", "Overview"], ["problem", "Problem formulation"], ["algorithms", "Algorithms"], ["bfs", "BFS benchmark"],
  ["method", "Methodology"], ["limits", "Limitations and integrity"], ["architecture", "Architecture"],
] as const;

function Section({ id, children }: { id: (typeof sections)[number][0]; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-4 space-y-3 rounded-2xl border border-[#222a3d] bg-[#111624] p-5 text-sm leading-6 text-slate-300">
      <h2 id={`${id}-title`} className="text-lg font-bold text-white">{sections.find((s) => s[0] === id)![1]}</h2>
      {children}
    </section>
  );
}

const Equation = ({ children }: { children: string }) => (
  <pre tabIndex={0} className="overflow-x-auto rounded-lg border border-[#303950] bg-[#0b0e17] p-3 text-[13px] text-violet-200">{children}</pre>
);

function Terms({ items }: { items: [string, string][] }) {
  return (
    <dl className="divide-y divide-[#222a3d]">
      {items.map(([term, text]) => (
        <div key={term} className="grid gap-1 py-2 sm:grid-cols-[170px_1fr]"><dt className="font-semibold text-white">{term}</dt><dd>{text}</dd></div>
      ))}
    </dl>
  );
}

export default function About() {
  const [boards, setBoards] = useState<PresetBoard[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { api.boards().then(setBoards, () => setFailed(true)); }, []);

  return (
    <AppShell title="About the Research" active="/about">
      <div className="mx-auto max-w-4xl space-y-4 p-4 sm:p-6">
        <header className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-widest text-violet-300">Smart Dice Board Game</p>
          <p className="text-2xl font-bold text-white sm:text-3xl">Learning to Win Using Reinforcement Learning</p>
          <p className="rounded-lg border border-amber-400/30 p-3 text-xs text-amber-300">An educational research project, not a published paper. Results produced in the Interactive Lab are demo results. Stored notebook results are in the Historical Research dashboard.</p>
          <nav aria-label="On this page" className="flex flex-wrap gap-2 pt-1">
            {sections.map(([id, name]) => <a key={id} href={`#${id}`} className="rounded-full border border-[#303950] px-3 py-1 text-xs text-slate-300 hover:bg-white/5">{name}</a>)}
          </nav>
        </header>

        <Section id="overview">
          <p>The project investigates how different tabular reinforcement learning algorithms learn policies in a deterministic board game with snakes, ladders and constrained dice actions. Instead of rolling a random die, the player chooses its value.</p>
          <p>Because the game is small and fully known, the exact optimum can be computed and compared with what an agent learned. This makes it a useful teaching simulation. It is not a validated scientific benchmark, and results here should not be assumed to carry over to other problems.</p>
        </Section>

        <Section id="problem">
          <Terms items={[
            ["State", "The current square. The board is fixed and fully observable. Play starts at square 1."],
            ["Action", "A die value from 1 to 6."],
            ["Transition", "Move by that value, then apply at most one snake or ladder. Transitions never chain."],
            ["Invalid actions", "Values that would overshoot the goal are masked."],
            ["Terminal state", "Reaching square N exactly. It has no actions."],
            ["Reward", "−1 for every valid move, including the final one."],
            ["Discount", "γ = 1 for the primary shortest-path objective."],
          ]} />
          <p>The objective is to find a policy π that maximizes the expected return:</p>
          <Equation>{"max_π E_π[G],   G = Σ γ^t r_(t+1),  t = 0 … T−1"}</Equation>
          <p>With γ = 1 and every reward equal to −1, an episode that reaches the goal in T moves has G = −T. A larger return therefore means fewer moves. The best value of a move is Q*(s,a) = −(1 + d(s′)), where d(s′) is the fewest moves from the resulting square to the goal.</p>
          <p>Because the game is deterministic, any γ between 0 and 1 keeps the same optimal moves and only changes the values. The app still labels those runs exploratory.</p>
        </Section>

        <Section id="algorithms">
          <p>All three keep a table Q(s,a) starting at zero and explore with an ε-greedy policy over valid actions, breaking ties at random. They differ in the value they use for the next state s′.</p>
          <h3 className="font-semibold text-white">Q-Learning (off-policy)</h3>
          <Equation>{"Q(s,a) ← Q(s,a) + α[r + γ max_a′ Q(s′,a′) − Q(s,a)]"}</Equation>
          <p>Uses the best valid next action, whether or not the agent takes it.</p>
          <h3 className="font-semibold text-white">SARSA (on-policy)</h3>
          <Equation>{"Q(s,a) ← Q(s,a) + α[r + γ Q(s′,a′) − Q(s,a)]"}</Equation>
          <p>Uses the next action a′ actually chosen by the ε-greedy policy, which is then played.</p>
          <h3 className="font-semibold text-white">Expected SARSA</h3>
          <Equation>{"Q(s,a) ← Q(s,a) + α[r + γ Σ_a′ π(a′|s′) Q(s′,a′) − Q(s,a)]"}</Equation>
          <p>Averages over the ε-greedy probabilities, sharing the greedy probability equally among tied actions. This removes the sampling noise of choosing a′.</p>
          <p>When s′ is the goal, the next-state term is zero. An episode cut off by the step limit is not terminal, so its last update still uses s′.</p>
        </Section>

        <Section id="bfs">
          <p>Breadth-first search (BFS) first finds every square reachable from square 1. It then searches backwards from the goal to get the shortest distance d(s) from each of them. An action is optimal when it leads to a square with distance d(s) − 1, so a state can have several optimal actions.</p>
          <p>BFS is an oracle: it is given the board rules and computes the answer. It does not learn and is not a competing learning method. Random play and Always-Roll-6 (the largest valid value when 6 is not allowed) are the simple baselines in the code. The Arena does not display them yet.</p>
        </Section>

        <Section id="method">
          <p>This describes what the Interactive Lab does. The original notebook experiments (1,350 runs) are shown, with their own settings, in the Historical Research dashboard.</p>
          {boards ? (
            <table className="w-full text-left">
              <thead className="text-slate-400"><tr><th>Demo board</th><th>Snakes</th><th>Ladders</th><th>BFS minimum</th></tr></thead>
              <tbody>{boards.map((b) => <tr key={b.id} className="border-t border-[#222a3d]"><td>{b.board.size} squares</td><td>{Object.keys(b.board.snakes).length}</td><td>{Object.keys(b.board.ladders).length}</td><td>{b.minimum_moves} moves</td></tr>)}</tbody>
            </table>
          ) : <p role="status" className="text-slate-400">{failed ? "Board details are unavailable because the API could not be reached." : "Loading board details…"}</p>}
          <Terms items={[
            ["Training defaults", "2,000 episodes, at most 500 steps each, α = 0.1, γ = 1. All can be changed in the Arena."],
            ["Exploration", "ε starts at 1, is multiplied by 0.995 after each episode and stops at 0.05."],
            ["Seeds", "Default 0. It drives separate random streams for exploration, tie-breaking and evaluation."],
            ["Greedy evaluation", "100 episodes by default with no exploration. Ties are still broken at random."],
            ["Success rate", "Share of episodes that reach the goal within the step limit."],
            ["Mean moves", "Averaged over successful episodes only; undefined if there are none."],
            ["Mean reward", "Averaged over all episodes, including cut-off ones."],
            ["BFS gap", "Mean successful moves minus the BFS minimum."],
            ["Policy agreement", "Arena: each square scores the share of its tied greedy actions that are optimal. Policy Explorer: a strict count that excludes ambiguous squares."],
            ["Convergence", "Evaluation runs every 50 episodes and at the end. The reported episode starts the final unbroken run of at least 3 checks with 100% success and zero gap. Otherwise it is “not reached”."],
          ]} />
        </Section>

        <Section id="limits">
          <ul className="list-disc space-y-1 pl-5">
            <li>A few demo boards are not broad experimental evidence.</li>
            <li>One seed cannot show that one algorithm is better than another.</li>
            <li>Policy agreement is not convergence. A policy can be optimal from the start and still be wrong on rarely visited squares.</li>
            <li>Visit counts are not recorded. The ambiguity check only detects untried actions and exact ties that mix optimal and non-optimal actions, not values that are poorly estimated or nearly tied.</li>
            <li>Training jobs are held in memory and are lost when the backend restarts.</li>
            <li>Historical results come from stored notebook runs, and their metrics were reproduced from the original result files. The notebook’s algorithm implementations have not been independently audited.</li>
            <li>No literature review has been done here, so no claim of novelty is made.</li>
          </ul>
        </Section>

        <Section id="architecture">
          <ol aria-label="Data flow" className="space-y-1 text-center text-xs">
            {[["Next.js and React frontend", "Playground · Arena · Policy Explorer · About"], ["FastAPI backend", "Game API · Training jobs (one background thread) · Policy analysis"], ["NumPy-based RL engine", "Game rules · BFS · Q-tables · Training and evaluation"]].map(([name, parts], i) => (
              <li key={name}>
                {i > 0 && <div aria-hidden className="pb-1 text-slate-400">↕</div>}
                <div className="rounded-lg border border-violet-400/30 bg-violet-500/10 p-3"><b className="text-white">{name}</b><br />{parts}</div>
              </li>
            ))}
          </ol>
          <p><b className="text-white">Implemented:</b> the game, the three algorithms, BFS, training jobs, the Arena and the Policy Explorer. <b className="text-white">Research:</b> the Historical Research dashboard, served from stored notebook results. <b className="text-white">Planned:</b> an independent audit of the notebook’s algorithm implementations.</p>
        </Section>
      </div>
    </AppShell>
  );
}
