"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import AppShell from "@/components/AppShell";
import ArenaCharts from "@/components/ArenaCharts";
import { api, type Algorithm, type Job, type PolicyKey, type PresetBoard, type SavedExperiment, type TrainingResult, type TrainingSettings, type Verdict } from "@/lib/api";

type Run = { n: number; board: string; algorithm: Algorithm; job: Job; result?: TrainingResult };
const names: Record<Algorithm, string> = { q_learning: "Q-Learning", sarsa: "SARSA", expected_sarsa: "Expected SARSA" };
// key, label, default (mirrors TrainingConfig), min, max, step
const fields: [keyof TrainingSettings, string, number, number, number, number | "any"][] = [
  ["alpha", "Learning rate", 0.1, 0.001, 1, "any"],
  ["gamma", "Discount factor", 1, 0.001, 1, "any"],
  ["epsilon_start", "Initial epsilon", 1, 0, 1, "any"],
  ["epsilon_min", "Minimum epsilon", 0.05, 0, 1, "any"],
  ["epsilon_decay", "Epsilon decay", 0.995, 0.001, 1, "any"],
  ["episodes", "Training episodes", 2000, 1, 50000, 1],
  ["max_steps", "Max steps per episode", 500, 1, 10000, 1],
  ["eval_episodes", "Evaluation episodes", 100, 1, 1000, 1],
  ["seed", "Random seed", 0, 0, 4294967295, 1],
];
const panel = "rounded-2xl border border-[#222a3d] bg-[#111624] p-4";
const input = "mt-1 w-full rounded-lg border border-[#303950] bg-[#0b0e17] p-2 text-sm text-white";
const active = (j: Job) => j.status === "queued" || j.status === "running";
const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");
const num = (v: number | null) => (v === null ? "Undefined" : String(Math.round(v * 1000) / 1000));
const percent = (v: number) => `${Math.round(v * 1000) / 10}%`;
const verdicts: Record<Verdict, string> = {
  stable_optimal_play: "Greedy play was optimal at the last checkpoints in a row (sustained optimal play from square 1). This is not proof that the Q-table has converged.",
  optimal_at_final_checkpoint_only: "Optimal at the final checkpoint only. It was not sustained, so no convergence can be claimed.",
  optimal_then_regressed: "The agent was optimal at an earlier checkpoint but is not optimal at the end.",
  never_optimal: "The agent was never optimal at any checkpoint.",
};
const policyOrder: PolicyKey[] = ["bfs_oracle", "agent", "always_roll_6", "random"];
let saved: Run[] = []; // keeps runs while moving between pages; a reload clears them

function Stats({ title, items }: { title: string; items: [string, string][] }) {
  return (
    <section className={panel}>
      <h3 className="text-xs font-semibold text-slate-200">{title}</h3>
      <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {items.map(([label, value]) => <div key={label}><dt className="text-xs text-slate-400">{label}</dt><dd className="text-lg font-bold">{value}</dd></div>)}
      </dl>
    </section>
  );
}

export default function Arena() {
  const [boards, setBoards] = useState<PresetBoard[]>([]);
  const [boardId, setBoardId] = useState("demo-30");
  const [algorithm, setAlgorithm] = useState<Algorithm>("q_learning");
  const [values, setValues] = useState<Record<string, string>>(() => Object.fromEntries(fields.map((f) => [f[0], String(f[2])])));
  const [runs, setRuns] = useState<Run[]>(() => saved);
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const [stored, setStored] = useState<SavedExperiment[]>([]);
  const [notice, setNotice] = useState("");
  const refreshStored = () => api.experiments().then((r) => setStored(r.experiments), (e) => setError(message(e)));

  useEffect(() => { api.boards().then(setBoards, (e) => setError(message(e))); refreshStored(); }, []);
  useEffect(() => {
    saved = runs;
    if (!runs.some((r) => active(r.job))) return;
    const timer = setTimeout(async () => {
      const updates = await Promise.all(runs.filter((r) => active(r.job)).map(async (run) => {
        try {
          const job = await api.job(run.job.job_id);
          const result = job.status === "completed" ? await api.result(job.job_id) : undefined;
          setError("");
          return { ...run, job, result };
        } catch (e) {
          const text = message(e);
          if (text.includes("was not found")) return { ...run, job: { ...run.job, status: "failed" as const, error: "Job lost: the backend was restarted." } };
          setError(text);
          return run;
        }
      }));
      setRuns((current) => current.map((r) => updates.find((u) => u.n === r.n) ?? r));
    }, 1000);
    return () => clearTimeout(timer);
  }, [runs]);

  async function start(event: FormEvent) {
    event.preventDefault();
    setSending(true); setError("");
    const settings = Object.fromEntries(fields.map((f) => [f[0], Number(values[f[0]])])) as unknown as TrainingSettings;
    try {
      const job = await api.submit({ ...settings, board_id: boardId, algorithm });
      setRuns((current) => [...current, { n: current.length + 1, board: boardId, algorithm, job }]);
      setSelected(null);
    } catch (e) {
      setError(message(e));
    }
    setSending(false);
  }

  async function saveRun(run: Run) {
    setError(""); setNotice("");
    try {
      const meta = await api.save(run.job.job_id);
      setRuns((current) => current.map((r) => (r.n === run.n && r.result ? { ...r, result: { ...r.result, experiment_id: meta.experiment_id } } : r)));
      setNotice(`Saved as ${meta.experiment_id}.`);
      refreshStored();
    } catch (e) { setError(message(e)); }
  }

  async function loadSaved(id: string) {
    setError(""); setNotice("");
    try {
      const { job } = await api.loadExperiment(id);
      const result = await api.result(job.job_id);
      setRuns((current) => [...current, { n: current.length + 1, board: result.board_id, algorithm: result.algorithm, job, result }]);
      setSelected(runs.length + 1);
      setNotice(`Loaded ${id}. No retraining was needed.`);
    } catch (e) { setError(message(e)); }
  }

  const completed = runs.filter((r) => r.result);
  const shown = completed.find((r) => r.n === selected) ?? completed[completed.length - 1];
  const result = shown?.result;
  const minimum = boards.find((b) => b.id === boardId)?.minimum_moves;
  const differs = (read: (r: TrainingResult) => unknown) => new Set(completed.map((r) => read(r.result!))).size > 1;
  const conditions = [differs((r) => r.board_id) && "board", ...(["seed", "eval_episodes", "max_steps"] as const).map((k) => differs((r) => r.config[k]) && k)].filter(Boolean);
  const training = fields.map((f) => f[0]).filter((k) => !["seed", "eval_episodes", "max_steps"].includes(k) && differs((r) => r.config[k]));

  return (
    <AppShell title="Algorithm Arena" active="/arena">
      <div className="mx-auto max-w-6xl space-y-4 p-4 sm:p-6">
        <p className="text-xs text-amber-300">Demo experiments on demo boards. These are not historical research results.</p>
        {error && <p role="alert" className="rounded-xl border border-red-400/40 bg-red-500/10 p-3 text-sm text-red-200">{error}</p>}

        <form onSubmit={start} className={panel}>
          <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4">
            <label className="text-xs text-slate-400">Board
              <select aria-label="Board" className={input} value={boardId} onChange={(e) => setBoardId(e.target.value)}>
                {boards.map((b) => <option key={b.id} value={b.id}>Demo {b.board.size}</option>)}
              </select>
            </label>
            <label className="text-xs text-slate-400">Algorithm
              <select aria-label="Algorithm" className={input} value={algorithm} onChange={(e) => setAlgorithm(e.target.value as Algorithm)}>
                {Object.entries(names).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
            {fields.map(([key, label, , min, max, step]) => (
              <label key={key} className="text-xs text-slate-400">{label}
                <input className={input} type="number" required min={step === "any" && min > 0 ? undefined : min} max={max} step={step}
                  value={values[key]} onChange={(e) => setValues({ ...values, [key]: e.target.value })} />
              </label>
            ))}
          </div>
          {Number(values.gamma) < 1 && <p className="mt-3 text-xs text-amber-300">Exploratory: a discount factor below 1 is not the primary shortest-path objective.</p>}
          <div className="mt-4 flex flex-wrap items-center gap-4">
            <button disabled={sending || !boards.length} className="rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-violet-700 disabled:opacity-40">Start training</button>
            <span className="text-xs text-slate-300">BFS minimum for this board: <b>{minimum ?? "–"}</b> moves</span>
          </div>
        </form>

        {runs.length > 0 && (
          <section className={`${panel} space-y-3`}>
            <h2 className="text-sm font-semibold">Runs</h2>
            {[...runs].reverse().map(({ n, board, algorithm: a, job }) => (
              <div key={n} data-testid={`run-${n}`} className="border-t border-[#222a3d] pt-3 text-xs text-slate-300">
                <div className="flex flex-wrap items-center gap-3">
                  <b>Run {n}: {names[a]}, {board}</b>
                  <span role="status">{job.status === "completed" ? "Training completed" : job.status}</span>
                  <span>{job.episode} / {job.total_episodes} episodes, {job.elapsed_seconds.toFixed(1)} s</span>
                  {active(job) && <button className="rounded border border-[#303950] px-2 py-1" onClick={() => api.cancel(job.job_id).catch((e) => setError(message(e)))}>Cancel</button>}
                  {job.status === "completed" && <button className="rounded border border-[#303950] px-2 py-1" aria-pressed={shown?.n === n} onClick={() => setSelected(n)}>View results</button>}
                  {job.status === "completed" && <Link className="rounded border border-violet-400/50 px-2 py-1 text-violet-300" href={`/policy?job_id=${job.job_id}`}>Explore policy</Link>}
                </div>
                <progress aria-label={`Run ${n} progress`} className="mt-2 h-1.5 w-full accent-violet-500" max={job.total_episodes} value={job.episode} />
                {active(job) && job.metrics && (
                  <p className="mt-1">Training, last {job.metrics.window}: mean reward {num(job.metrics.recent_mean_reward)}, success {percent(job.metrics.recent_success_rate)}.
                    {job.metrics.latest_checkpoint && ` Greedy check at ${job.metrics.latest_checkpoint.episode}: success ${percent(job.metrics.latest_checkpoint.success_rate)}.`}</p>
                )}
                {job.error && <p className="mt-1 text-red-300">{job.error}</p>}
              </div>
            ))}
          </section>
        )}

        {shown && result && (
          <>
            <h2 className="text-sm font-semibold">Results for run {shown.n}: {names[shown.algorithm]}{result.exploratory && " (exploratory)"}</h2>
            <Stats title={`Greedy evaluation (no exploration, ${result.evaluation.episodes} episodes)`} items={[
              ["Success rate", percent(result.evaluation.success_rate)], ["Mean moves", num(result.evaluation.mean_moves)],
              ["BFS minimum", String(result.minimum_moves)], ["BFS optimality gap", num(result.evaluation.optimality_gap)],
              ["Mean reward", num(result.evaluation.mean_reward)], ["Truncated", percent(result.evaluation.truncated_rate)],
              ["Policy agreement", percent(result.policy_agreement)], ["Stable optimal from episode", result.convergence_episode?.toString() ?? "Not reached"],
            ]} />
            <Stats title="Training (with exploration)" items={[
              ["Episodes", String(result.training.episodes)], ["Successful", String(result.training.successful_episodes)],
              ["Truncated (failed)", String(result.training.truncated_episodes)], ["Success rate", percent(result.training.success_rate)],
              ["Mean moves", num(result.training.mean_moves)], ["Mean reward", num(result.training.mean_reward)],
              ["Duration", `${result.duration_seconds.toFixed(2)} s`],
            ]} />
            <section className={panel} aria-label="Evaluation against BFS and baselines">
              <h3 className="text-xs font-semibold text-slate-200">Evaluation against BFS and baselines (frozen Q-table, separate seeds)</h3>
              <p className="mt-1 text-xs text-slate-400">
                {result.benchmark.eval_seeds.length} evaluation seeds ({result.benchmark.eval_seeds[0]} to {result.benchmark.eval_seeds[result.benchmark.eval_seeds.length - 1]}) x {result.benchmark.eval_episodes_per_seed} episodes,
                independent of the training seed. Evaluation never updates the Q-table. The agent is deterministic except for ties; Random depends on the seed; BFS is a benchmark, not a learner.
              </p>
              <div className="overflow-x-auto" tabIndex={0} aria-label="Baseline comparison table">
                <table className="mt-3 w-full whitespace-nowrap text-left text-xs">
                  <thead className="text-slate-400"><tr>{["Policy", "Success", "Mean moves", "Mean reward", "BFS gap", "Truncated"].map((h) => <th key={h} className="py-1 pr-4 font-medium">{h}</th>)}</tr></thead>
                  <tbody>
                    {policyOrder.map((key) => {
                      const p = result.benchmark.policies[key];
                      return (
                        <tr key={key} data-testid={`policy-${key}`} className={`border-t border-[#222a3d] ${key === "agent" ? "font-semibold text-violet-200" : ""}`}>
                          {[p.label, percent(p.success_rate), num(p.mean_moves), num(p.mean_reward), num(p.optimality_gap), percent(p.truncated_rate)].map((v, i) => <td key={i} className="py-1.5 pr-4">{v}</td>)}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
            <section className={panel} aria-label="Convergence assessment" data-testid="convergence">
              <h3 className="text-xs font-semibold text-slate-200">Convergence assessment</h3>
              <p className="mt-1 text-xs text-slate-300">{verdicts[result.convergence.verdict]}</p>
              <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                {([
                  ["First optimal checkpoint", result.convergence.first_optimal_episode?.toString() ?? "Never"],
                  ["Optimal at final checkpoint", result.convergence.final_checkpoint_optimal ? "Yes" : "No"],
                  ["Regressions after first optimal", String(result.convergence.regressions_after_first_optimal)],
                  [`Stable (${result.convergence.stable_checkpoints_required} in a row) from`, result.convergence.stable_from_episode?.toString() ?? "Not reached"],
                ] as const).map(([label, value]) => <div key={label}><dt className="text-xs text-slate-400">{label}</dt><dd className="text-lg font-bold">{value}</dd></div>)}
              </dl>
              <p className="mt-2 text-xs text-slate-400">
                First-optimal is resolved only to the checkpoint spacing ({result.convergence.checkpoint_spacing ?? "n/a"} episodes). Policy agreement with BFS is {percent(result.benchmark.policy_agreement)}:
                optimal play from square 1 does not mean every square has been learned.
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
                <button className="rounded-lg border border-[#303950] px-3 py-2 font-semibold hover:bg-white/5 disabled:opacity-40" disabled={!!result.experiment_id} onClick={() => saveRun(shown)}>
                  {result.experiment_id ? "Saved" : "Save experiment"}
                </button>
                {result.experiment_id && <span className="text-slate-300">Experiment <b>{result.experiment_id}</b></span>}
                <Link className="rounded-lg border border-violet-400/50 px-3 py-2 text-violet-300" href={`/playground?job_id=${shown.job.job_id}`}>Watch agent play</Link>
                <Link className="rounded-lg border border-violet-400/50 px-3 py-2 text-violet-300" href={`/policy?job_id=${shown.job.job_id}`}>Inspect Q-values</Link>
              </div>
            </section>
            <ArenaCharts result={result} />
          </>
        )}

        {notice && <p role="status" className="text-xs text-emerald-300">{notice}</p>}
        <section className={panel} aria-label="Saved experiments">
          <h2 className="text-sm font-semibold">Saved Lab experiments</h2>
          <p className="mt-1 text-xs text-slate-400">New training runs saved with their Q-tables, seeds and evaluations. Not part of the historical research dataset.</p>
          {stored.length === 0 ? <p className="mt-2 text-xs text-slate-400">Nothing saved yet. Train a run and choose Save experiment.</p> : (
            <div className="overflow-x-auto" tabIndex={0} aria-label="Saved experiments table">
              <table className="mt-3 w-full whitespace-nowrap text-left text-xs">
                <thead className="text-slate-400"><tr>{["Experiment", "Episodes", "Seed", "Success", "Gap", "Agreement", "Assessment", ""].map((h, i) => <th key={i} className="py-1 pr-4 font-medium">{h}</th>)}</tr></thead>
                <tbody>
                  {stored.map((e) => (
                    <tr key={e.experiment_id} className="border-t border-[#222a3d]" data-testid="saved-row">
                      {[e.experiment_id, e.episodes, e.seed, percent(e.success_rate), num(e.optimality_gap), percent(e.policy_agreement), e.verdict.replaceAll("_", " ")].map((v, i) => <td key={i} className="py-1.5 pr-4">{v}</td>)}
                      <td className="py-1.5"><button className="rounded border border-[#303950] px-2 py-1" aria-label={`Load ${e.experiment_id}`} onClick={() => loadSaved(e.experiment_id)}>Load</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {completed.length > 1 && (
          <section tabIndex={0} aria-label="Comparison of runs" className={`${panel} overflow-x-auto`}>
            <h2 className="text-sm font-semibold">Comparison</h2>
            <p className={`mt-1 text-xs ${conditions.length || training.length ? "text-amber-300" : "text-slate-400"}`}>
              {conditions.length ? `Not a like-for-like comparison. These differ: ${conditions.join(", ")}.`
                : training.length ? `Same board, seed and evaluation settings, but training settings differ: ${training.join(", ")}.`
                : "Same board and settings. One seed per run is not enough to rank algorithms."}
            </p>
            <table className="mt-3 w-full whitespace-nowrap text-left text-xs">
              <thead className="text-slate-400"><tr>{["Run", "Algorithm", "Board", "Success", "Moves", "Gap", "Agreement", "Stable optimal from", ...fields.map((f) => f[1])].map((h) => <th key={h} className="py-1 pr-4 font-medium">{h}</th>)}</tr></thead>
              <tbody>
                {completed.map(({ n, algorithm: a, result: r }) => (
                  <tr key={n} className="border-t border-[#222a3d]">
                    {[n, names[a], r!.board_id, percent(r!.evaluation.success_rate), num(r!.evaluation.mean_moves), num(r!.evaluation.optimality_gap), percent(r!.policy_agreement), r!.convergence_episode ?? "Not reached", ...fields.map((f) => r!.config[f[0]])].map((v, i) => <td key={i} className="py-1.5 pr-4">{v}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}
      </div>
    </AppShell>
  );
}
