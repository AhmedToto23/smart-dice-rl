"use client";

import { useEffect, useState, type ReactNode } from "react";
import { CartesianGrid, ErrorBar, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import AppShell from "@/components/AppShell";
import Board from "@/components/Board";
import {
  research, type RAlgorithm, type RBoard, type RBoardPoint, type RCell, type RCheckpoint, type RMetrics, type ROverview,
  type RPolicy, type RRun, type RRunDetail, type RSummaryPoint, type RTrainingPoint,
} from "@/lib/api";

const ALGORITHMS: RAlgorithm[] = ["Q-Learning", "SARSA", "Expected SARSA"];
const ALPHAS = [0.1, 0.3, 0.5];
const SIZES = [30, 50, 100];
const panel = "rounded-2xl border border-[#222a3d] bg-[#111624] p-4 text-sm text-slate-300";
const field = "mt-1 rounded-lg border border-[#303950] bg-[#0b0e17] p-2 text-xs text-white";
const button = "rounded-lg border border-[#303950] px-3 py-1.5 text-xs font-semibold hover:bg-white/5 disabled:opacity-40";
const COLORS = ["#a78bfa", "#34d399", "#38bdf8", "#fbbf24", "#f472b6", "#fb923c", "#94a3b8", "#c084fc", "#4ade80", "#22d3ee"];
const DASHES = ["", "6 3", "2 3"];

const cache = new Map<string, Promise<unknown>>();
function useResource<T>(path: string | null) {
  const [res, setRes] = useState<{ path: string; data?: T; error?: string }>();
  useEffect(() => {
    if (!path) return;
    let live = true;
    let promise = cache.get(path) as Promise<T> | undefined;
    if (!promise) {
      promise = research<T>(path);
      cache.set(path, promise);
      promise.catch(() => cache.delete(path)); // failures are retried, successes are immutable
    }
    promise.then((data) => live && setRes({ path, data }), (e: Error) => live && setRes({ path, error: e.message }));
    return () => { live = false; };
  }, [path]);
  const ready = path !== null && res?.path === path;
  return { data: ready ? res?.data : undefined, error: ready ? res?.error : undefined, loading: path !== null && !ready };
}
const query = (o: Record<string, string | number | undefined>) =>
  new URLSearchParams(Object.entries(o).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)])).toString();
const num = (v: number | null | undefined, digits = 3) => (v === null || v === undefined ? "undefined" : String(Math.round(v * 10 ** digits) / 10 ** digits));
const stat = (s: { mean: number | null; sd_boards: number | null }) => `${num(s.mean)} ± ${num(s.sd_boards)}`;
const range = (s: { min: number | null; max: number | null }) => `${num(s.min)} to ${num(s.max)}`;

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return <section id={id} aria-labelledby={`${id}-h`} className={`${panel} space-y-3`}><h2 id={`${id}-h`} className="text-base font-bold text-white">{title}</h2>{children}</section>;
}
function State({ r, children }: { r: { error?: string; loading: boolean }; children: ReactNode }) {
  if (r.error) return <div role="alert" className="space-y-2 rounded-xl border border-red-400/40 bg-red-500/10 p-3 text-red-200"><p>{r.error}</p><button className={button} onClick={() => location.reload()}>Reload</button></div>;
  if (r.loading) return <p role="status" className="text-slate-400">Loading…</p>;
  return <>{children}</>;
}
function Pick({ label, value, options, onChange, any }: { label: string; value: string | number; options: readonly (string | number)[]; onChange: (v: string) => void; any?: string }) {
  return (
    <label className="text-xs text-slate-400">{label}
      <select className={`${field} block w-full`} value={value} onChange={(e) => onChange(e.target.value)}>
        {any && <option value="">{any}</option>}
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    </label>
  );
}
const Note = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="text-xs text-slate-400"><summary className="cursor-pointer text-violet-300">{title}</summary><div className="mt-2 space-y-1">{children}</div></details>
);

function Overview() {
  const r = useResource<ROverview>("/overview");
  const o = r.data;
  const cards: [string, string, string][] = o ? [
    ["Boards", String(o.boards), "original layouts, not regenerated"], ["Training runs", String(o.runs), ""],
    ["Evaluation checkpoints", String(o.checkpoints), "greedy evaluations"], ["Training episodes", o.training_episodes.toLocaleString("en-US"), ""],
    ["Optimal at the final checkpoint", `${o.final_optimality.optimal_runs} / ${o.final_optimality.total_runs}`, "runs"],
    ["All five replicates optimal at the final checkpoint", `${o.final_optimality.board_configurations_all_replicates_optimal} / ${o.final_optimality.total_board_configurations}`, "board × algorithm × learning-rate configurations"],
    ["M2, primary metric", num(o.m2_mean_over_runs, 4), "mean over all runs"],
  ] : [];
  return (
    <Section id="overview" title="Research overview">
      <State r={r}>
        {o && <>
          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {cards.map(([label, value, hint]) => <div key={label} className="rounded-lg border border-[#222a3d] p-3"><dt className="text-xs text-slate-400">{label}</dt><dd className="text-xl font-bold text-white" data-testid={label}>{value}</dd><dd className="text-xs text-slate-400">{hint}</dd></div>)}
          </dl>
          <p className="text-xs">M2 by board size: {Object.entries(o.m2_by_board_size).map(([n, v]) => `N=${n}: ${num(v, 4)}`).join(", ")}. Final-checkpoint optimality is a snapshot, not convergence: {o.convergence.runs_regressing_after_first_optimal} runs lost optimality after first reaching it and {o.convergence.never_optimal_runs} never reached it.</p>
          <Note title="What is M2?"><p>For each eligible state, the share of the agent’s greedy dice that are BFS-optimal, averaged over states. Eligible states are reachable, non-goal squares that can still finish and are not snake heads or ladder bottoms. Ties within 1e-12 count as greedy.</p><p>It is not the Policy Explorer’s “strict agreement”, which excludes ambiguous squares.</p></Note>
        </>}
      </State>
    </Section>
  );
}

function SizeRow({ n }: { n: number }) {
  const list = useResource<{ items: RRun[] }>(`/runs?${query({ n, page_size: 1 })}`);
  const id = list.data?.items[0]?.run_id;
  const detail = useResource<RRunDetail>(id === undefined ? null : `/runs/${id}`);
  const c = detail.data?.configuration;
  const cells = [n, c?.n_episodes, c?.decay_rate, c?.eval_every, c?.eval_episodes, c?.gamma];
  return (
    <tr className="border-t border-[#222a3d]">
      {cells.map((v, i) => <td key={i} className="py-1.5 pr-4">{v === undefined ? (list.error || detail.error ? "unavailable" : "…") : String(v)}</td>)}
    </tr>
  );
}

function Configuration() {
  const r = useResource<RMetrics>("/metrics");
  const cells = r.data?.cells ?? [];
  const list = (key: "algorithm" | "alpha" | "n") => [...new Set(cells.map((c) => c[key]))].join(", ");
  return (
    <Section id="design" title="Experimental configuration">
      <State r={r}>
        <ul className="list-disc space-y-1 pl-5">
          <li>Board sizes: {list("n")}. Algorithms: {list("algorithm")}. Learning rates: {list("alpha")}.</li>
          <li>Replicates per board and configuration: {cells[0] ? cells[0].runs / cells[0].m2.n_boards : "…"} ({cells[0]?.m2.n_boards} boards per size).</li>
        </ul>
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Settings per board size">
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400"><tr>{["Board size", "Training episodes", "ε decay rate", "Evaluate every (episodes)", "Evaluation episodes", "γ"].map((h) => <th key={h} className="py-1 pr-4 font-medium">{h}</th>)}</tr></thead>
            <tbody>{SIZES.map((n) => <SizeRow key={n} n={n} />)}</tbody>
          </table>
        </div>
        <p className="text-xs text-slate-400">Values are read from the stored run configurations. These are the notebook’s own settings, not the Arena’s defaults.</p>
      </State>
    </Section>
  );
}

function Performance() {
  const [f, setF] = useState({ n: "", algorithm: "", alpha: "" });
  const r = useResource<RMetrics>(`/metrics?${query(f)}`);
  const set = (k: string) => (v: string) => setF({ ...f, [k]: v });
  return (
    <Section id="performance" title="Performance comparison">
      <div className="flex flex-wrap gap-3">
        <Pick label="Board size" value={f.n} options={SIZES} onChange={set("n")} any="All" />
        <Pick label="Algorithm" value={f.algorithm} options={ALGORITHMS} onChange={set("algorithm")} any="All" />
        <Pick label="Learning rate" value={f.alpha} options={ALPHAS} onChange={set("alpha")} any="All" />
      </div>
      <State r={r}>
        {r.data && (r.data.cells.length === 0 ? <p>No configuration matches these filters.</p> : (
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Performance by configuration">
            <table className="w-full whitespace-nowrap text-left text-xs">
              <thead className="text-slate-400"><tr><th className="py-1 pr-3 font-medium">N</th><th className="pr-3 font-medium">Algorithm</th><th className="pr-3 font-medium">α</th>
                <th className="pr-3 font-medium text-amber-300">M2 (primary), mean ± SD</th><th className="pr-3 font-medium">M2 min to max</th><th className="pr-3 font-medium">M1</th><th className="pr-3 font-medium">M3</th>
                <th className="pr-3 font-medium">Speed</th><th className="pr-3 font-medium">Stability</th><th className="pr-3 font-medium">Boards</th><th className="font-medium">Censored runs</th></tr></thead>
              <tbody>
                {r.data.cells.map((c: RCell) => (
                  <tr key={`${c.n}${c.algorithm}${c.alpha}`} className="border-t border-[#222a3d]">
                    <td className="py-1.5 pr-3">{c.n}</td><td className="pr-3">{c.algorithm}</td><td className="pr-3">{c.alpha}</td>
                    <td className="pr-3 font-bold text-amber-300">{stat(c.m2)}</td><td className="pr-3">{range(c.m2)}</td><td className="pr-3">{stat(c.m1)}</td><td className="pr-3">{stat(c.m3)}</td>
                    <td className="pr-3">{stat(c.speed)}</td><td className="pr-3">{stat(c.stability)}</td><td className="pr-3">{c.m2.n_boards}</td><td>{c.censored_runs} of {c.runs}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
        {r.data && (
          <Note title="Definitions and denominators">
            {Object.entries(r.data.definitions).map(([k, v]) => <p key={k}><b className="text-slate-200">{k}:</b> {v}</p>)}
            <p>Each value is the mean over a board’s replicates; ± is the sample SD across boards. Speed is a fraction of the episode budget (lower is faster). Stability counts regressions (lower is steadier). Both use the notebook’s definitions.</p>
          </Note>
        )}
      </State>
    </Section>
  );
}

type View = "gap" | "success" | "boards" | "training";
interface Row { episode: number; [key: string]: number | null }

function Curves() {
  const [view, setView] = useState<View>("gap");
  const [n, setN] = useState(30);
  const [by, setBy] = useState<"alpha" | "algorithm">("algorithm");
  const [alpha, setAlpha] = useState(0.1);
  const [algorithm, setAlgorithm] = useState<RAlgorithm>("Q-Learning");
  const summary = useResource<{ note: string; points: RSummaryPoint[] }>(view === "gap" || view === "success" ? `/curves?n=${n}` : null);
  const training = useResource<{ note: string; points: RTrainingPoint[] }>(view === "training" ? `/curves/training?n=${n}` : null);
  const boards = useResource<{ note: string; points: (RBoardPoint & { algorithm: string; alpha: number })[] }>(view === "boards" ? `/curves/boards?${query({ n, algorithm, alpha })}` : null);
  const active = view === "training" ? training : view === "boards" ? boards : summary;

  const rows = new Map<number, Row>();
  const keys: string[] = [];
  const add = (episode: number, key: string, value: number | null, ci?: number | null, valid?: number) => {
    if (!keys.includes(key)) keys.push(key);
    const row = rows.get(episode) ?? { episode };
    row[key] = value;
    row[`${key}|ci`] = ci ?? null;
    row[`${key}|n`] = valid ?? null;
    rows.set(episode, row);
  };
  const keep = (p: { algorithm: RAlgorithm; alpha: number }) => (by === "alpha" ? p.algorithm === algorithm : p.alpha === alpha);
  const label = (p: { algorithm: RAlgorithm; alpha: number }) => (by === "alpha" ? `α = ${p.alpha}` : p.algorithm);
  if (view !== "training" && view !== "boards") summary.data?.points.filter(keep).forEach((p) => add(p.episode, label(p), view === "gap" ? p.mean_gap : p.mean_success, view === "gap" ? p.ci95 : null, p.n_valid_boards));
  if (view === "training") training.data?.points.filter(keep).forEach((p) => add(p.episode, label(p), p.mean, null, p.n_runs));
  if (view === "boards") boards.data?.points.forEach((p) => add(p.episode, `board ${p.board_seed}`, p.gap_moves, null, p.n_replicates));
  const data = [...rows.values()].sort((a, b) => a.episode - b.episode);
  const series = keys.sort();
  const undefinedPoints = series.reduce((sum, key) => sum + data.filter((row) => row[key] === null).length, 0);
  const yLabel = { gap: "Mean gap (moves)", success: "Greedy success rate", boards: "Gap (moves)", training: "Training return" }[view];
  const explain = {
    gap: "Greedy evaluation. Bars are 95% intervals across boards. A board has no gap if any replicate had no successful evaluation episode, so early points can rest on few boards; hover to see how many.",
    success: "Greedy evaluation success rate, averaged over boards.",
    boards: "One line per board (replicates averaged). Breaks in a line are undefined values, not zeros.",
    training: "Training return includes exploration (ε-greedy) and is not the same as greedy evaluation performance. Binned means over the runs shown.",
  }[view];

  return (
    <Section id="curves" title="Learning curves">
      <div className="flex flex-wrap gap-3">
        <Pick label="Curve" value={view} options={["gap", "success", "boards", "training"] as View[]} onChange={(v) => setView(v as View)} />
        <Pick label="Board size" value={n} options={SIZES} onChange={(v) => setN(Number(v))} />
        {view !== "boards" && <Pick label="Compare" value={by} options={["algorithm", "alpha"] as const} onChange={(v) => setBy(v as "alpha" | "algorithm")} />}
        {(view === "boards" || by === "alpha") && <Pick label="Algorithm" value={algorithm} options={ALGORITHMS} onChange={(v) => setAlgorithm(v as RAlgorithm)} />}
        {(view === "boards" || by === "algorithm") && <Pick label="Learning rate" value={alpha} options={ALPHAS} onChange={(v) => setAlpha(Number(v))} />}
      </div>
      <p className="text-xs text-slate-400">{explain}</p>
      <State r={active}>
        {data.length === 0 ? <p>No data for this selection.</p> : (
          <div role="img" aria-label={`${yLabel} by training episode for ${series.join(", ")}`} data-testid="curve-chart">
            <ResponsiveContainer width="100%" height={320}>
              <LineChart data={data} margin={{ left: 4, right: 12, bottom: 8 }}>
                <CartesianGrid stroke="#222a3d" />
                <XAxis dataKey="episode" type="number" domain={["dataMin", "dataMax"]} stroke="#8992a8" fontSize={11} label={{ value: view === "training" ? "Episode (bin centre)" : "Training episode", position: "insideBottom", offset: -2, fill: "#8992a8", fontSize: 11 }} />
                <YAxis stroke="#8992a8" fontSize={11} label={{ value: yLabel, angle: -90, position: "insideLeft", fill: "#8992a8", fontSize: 11 }} />
                <Tooltip contentStyle={{ background: "#0b0e17", border: "1px solid #303950", fontSize: 12 }} labelFormatter={(e) => `Episode ${e}`}
                  formatter={(value, name, item) => [value === null || value === undefined ? "undefined" : num(Number(value)) + (item?.payload?.[`${name}|n`] != null ? ` (${item.payload[`${name}|n`]} ${view === "training" ? "runs" : view === "boards" ? "replicates" : "boards"})` : ""), name]} />
                <Legend verticalAlign="top" height={28} />
                {series.map((key, i) => (
                  <Line key={key} dataKey={key} stroke={COLORS[i % COLORS.length]} strokeDasharray={DASHES[i % 3]} strokeWidth={2} dot={{ r: 2 }} connectNulls={false} isAnimationActive={false}>
                    {view === "gap" && <ErrorBar dataKey={`${key}|ci`} stroke={COLORS[i % COLORS.length]} strokeWidth={1} width={4} />}
                  </Line>
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
        {data.length > 0 && <p className="text-xs text-slate-400" data-testid="undefined-count">{undefinedPoints === 0 ? "Every plotted point is defined." : `${undefinedPoints} of ${series.length * data.length} points are undefined and left as gaps, not zeros.`}</p>}
      </State>
    </Section>
  );
}

function PolicyInspection({ runId }: { runId: number }) {
  const policy = useResource<RPolicy>(`/runs/${runId}/policy`);
  const board = useResource<RBoard>(policy.data ? `/boards/${policy.data.board_id}` : null);
  const [square, setSquare] = useState<number>(1);
  const p = policy.data, b = board.data;
  const layout = b && { size: b.n, snakes: Object.fromEntries(b.snakes.map(([h, t]) => [h, t])), ladders: Object.fromEntries(b.ladders.map(([h, t]) => [h, t])) };
  const marks: Record<number, "agree" | "disagree" | "ambiguous"> = {};
  p?.states.forEach((s) => {
    if (s.status !== "evaluated" || !s.greedy_actions || !s.optimal_actions) return;
    const hits = s.greedy_actions.filter((a) => s.optimal_actions!.includes(a)).length;
    marks[s.state] = hits === s.greedy_actions.length ? "agree" : hits === 0 ? "disagree" : "ambiguous";
  });
  const count = (m: string) => Object.values(marks).filter((v) => v === m).length;
  const sel = p?.states.find((s) => s.state === square);
  return (
    <Section id="policy" title={`Policy inspection: run ${runId}`}>
      <State r={policy.error ? policy : board}>
        {p && b && layout && (
          <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div>
              <Board board={layout} trail={[square]} moveId={square} marks={marks} onSelect={setSquare} />
              <p className="mt-2 text-xs text-slate-400">✓ every greedy die is BFS-optimal ({count("agree")} states). ✗ none is ({count("disagree")}). ? a tie mixing optimal and non-optimal dice ({count("ambiguous")}). Unmarked squares are not evaluated.</p>
            </div>
            <div className="space-y-3 text-xs">
              <dl className="grid grid-cols-3 gap-2">
                {([["M1", p.m1], ["M2 (primary)", p.m2], ["M3", p.m3]] as const).map(([k, v]) => <div key={k}><dt className="text-slate-400">{k}</dt><dd className="text-lg font-bold text-white" data-testid={`policy-${k.slice(0, 2)}`}>{num(v, 4)}</dd></div>)}
              </dl>
              <p>M1, M2 over {p.n_evaluated_states} eligible states; M3 over {p.n_greedy_actions} greedy dice. This is the historical notebook M2, not the Policy Explorer’s strict-agreement heuristic.</p>
              <p data-testid="hash-status" className={b.hash_verified && b.sha256 === p.board_sha256 ? "text-emerald-300" : "text-red-300"}>{b.hash_verified && b.sha256 === p.board_sha256 ? "✓ Board hash verified" : "✗ Board hash mismatch"} <span className="break-all text-slate-400">{p.board_id}, SHA-256 {p.board_sha256.slice(0, 16)}…</span></p>
              <h3 className="font-semibold text-white" data-testid="policy-square">Square {square}</h3>
              {sel && sel.status === "evaluated" ? (
                <table className="w-full text-left"><thead className="text-slate-400"><tr><th>Die</th><th>Q-value</th><th /></tr></thead>
                  <tbody>{sel.legal_actions.map((a) => (
                    <tr key={a} className="border-t border-[#222a3d]"><td className="py-1">{a}</td><td>{num(p.q_table[square][a - 1])}</td>
                      <td>{sel.greedy_actions?.includes(a) ? "greedy " : ""}{sel.optimal_actions?.includes(a) ? "★ BFS-optimal" : ""}</td></tr>))}</tbody></table>
              ) : <p className="text-slate-400">{sel ? `Not evaluated: ${sel.status.replace("_", " ")}.` : "Goal square: no actions."}</p>}
            </div>
          </div>
        )}
      </State>
    </Section>
  );
}

function RunExplorer() {
  const [f, setF] = useState({ n: "", algorithm: "", alpha: "", replicate: "", final_optimal: "", censored: "", regressed: "", sort: "run_id", order: "asc", page: 1 });
  const [selected, setSelected] = useState<number | null>(null);
  const [typed, setTyped] = useState("");
  const change = (k: string) => (v: string) => setF({ ...f, [k]: v, page: 1 });
  const runs = useResource<{ total: number; items: RRun[] }>(`/runs?${query({ ...f, page_size: 15 })}`);
  const detail = useResource<RRunDetail>(selected === null ? null : `/runs/${selected}`);
  const cps = useResource<RCheckpoint[]>(selected === null ? null : `/runs/${selected}/checkpoints`);
  const pages = runs.data ? Math.max(1, Math.ceil(runs.data.total / 15)) : 1;
  const tri = (label: string, key: string) => (
    <label className="text-xs text-slate-400">{label}
      <select className={`${field} block w-full`} value={f[key as keyof typeof f]} onChange={(e) => change(key)(e.target.value)}>
        <option value="">Any</option><option value="true">Yes</option><option value="false">No</option>
      </select>
    </label>
  );
  return (
    <>
      <Section id="runs" title="Run explorer">
        <div className="flex flex-wrap items-end gap-3">
          <Pick label="Board size" value={f.n} options={SIZES} onChange={change("n")} any="Any" />
          <Pick label="Algorithm" value={f.algorithm} options={ALGORITHMS} onChange={change("algorithm")} any="Any" />
          <Pick label="Learning rate" value={f.alpha} options={ALPHAS} onChange={change("alpha")} any="Any" />
          <Pick label="Replicate" value={f.replicate} options={[0, 1, 2, 3, 4]} onChange={change("replicate")} any="Any" />
          {tri("Optimal at final checkpoint", "final_optimal")}{tri("Censored (never optimal)", "censored")}{tri("Regressed after first optimal", "regressed")}
          <Pick label="Sort by" value={f.sort} options={["run_id", "m2", "first_optimal_frac_censored", "n_regressions", "n", "alpha"]} onChange={change("sort")} />
          <Pick label="Order" value={f.order} options={["asc", "desc"]} onChange={change("order")} />
          <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); if (typed) setSelected(Number(typed)); }}>
            <label className="text-xs text-slate-400">Open run ID<input className={`${field} block w-24`} inputMode="numeric" value={typed} onChange={(e) => setTyped(e.target.value)} /></label>
            <button className={button}>Open</button>
          </form>
        </div>
        <State r={runs}>
          {runs.data && <>
            <p className="text-xs" data-testid="run-total">{runs.data.total} runs, page {f.page} of {pages}{runs.data.total === 0 && ". No run matches these filters."}</p>
            <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Historical runs">
              <table className="w-full whitespace-nowrap text-left text-xs">
                <thead className="text-slate-400"><tr>{["Run", "Board", "Algorithm", "α", "Rep.", "Optimal at final", "M2", "Speed", "Regressions", ""].map((h) => <th key={h} className="py-1 pr-3 font-medium">{h}</th>)}</tr></thead>
                <tbody>
                  {runs.data.items.map((r) => (
                    <tr key={r.run_id} data-testid="run-row" className={`border-t border-[#222a3d] ${selected === r.run_id ? "bg-violet-500/10" : ""}`}>
                      <td className="py-1.5 pr-3">{r.run_id}</td><td className="pr-3">N{r.n}, seed {r.board_seed}</td><td className="pr-3">{r.algorithm}</td><td className="pr-3">{r.alpha}</td><td className="pr-3">{r.replicate}</td>
                      <td className="pr-3">{r.optimal_at_final_checkpoint ? "yes" : "no"}</td><td className="pr-3">{num(r.m2)}</td>
                      <td className="pr-3">{r.censored ? "censored (never optimal)" : num(r.first_optimal_frac)}</td><td className="pr-3">{r.n_regressions}</td>
                      <td><button className="text-violet-300 underline" aria-label={`Open run ${r.run_id}`} onClick={() => setSelected(r.run_id)}>Open</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex gap-2">
              <button className={button} disabled={f.page <= 1} onClick={() => setF({ ...f, page: f.page - 1 })}>Previous</button>
              <button className={button} disabled={f.page >= pages} onClick={() => setF({ ...f, page: f.page + 1 })}>Next</button>
            </div>
          </>}
        </State>
        {selected !== null && (
          <div className="space-y-3 border-t border-[#222a3d] pt-3" data-testid="run-detail">
            <h3 className="font-semibold text-white">Run {selected}</h3>
            <State r={detail.error ? detail : cps}>
              {detail.data && cps.data && <>
                <p className="text-xs">{detail.data.run.algorithm}, α {detail.data.run.alpha}, N{detail.data.run.n} seed {detail.data.run.board_seed}, replicate {detail.data.run.replicate}. {detail.data.run.censored ? "Never reached an optimal checkpoint (censored): speed is shown as 1.0 and regressions as 0 by the notebook’s definition." : `First optimal at ${num(detail.data.run.first_optimal_frac)} of the budget, ${detail.data.run.n_regressions} regressions afterwards.`}</p>
                <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Evaluation checkpoints">
                  <table className="text-left text-xs"><thead className="text-slate-400"><tr>{["Episode", "Success", "Mean moves", "Gap (moves)", "Gap %", "Mean return"].map((h) => <th key={h} className="py-1 pr-4 font-medium">{h}</th>)}</tr></thead>
                    <tbody>{cps.data.map((c) => <tr key={c.episode} data-testid="checkpoint-row" className="border-t border-[#222a3d]"><td className="py-1 pr-4">{c.episode}</td><td className="pr-4">{num(c.success_rate)}</td><td className="pr-4">{num(c.mean_moves)}</td><td className="pr-4">{num(c.gap_moves)}</td><td className="pr-4">{num(c.gap_pct)}</td><td className="pr-4">{num(c.mean_return)}</td></tr>)}</tbody></table>
                </div>
                <Note title="All stored configuration and final metrics">
                  <p>{Object.entries({ ...detail.data.configuration, ...detail.data.final_metrics }).map(([k, v]) => `${k}: ${v === null ? "undefined" : v}`).join(" · ")}</p>
                </Note>
              </>}
            </State>
          </div>
        )}
      </Section>
      {selected !== null && !detail.error && <PolicyInspection key={selected} runId={selected} />}
    </>
  );
}

function Provenance() {
  const r = useResource<ROverview>("/overview");
  const p = r.data?.provenance;
  return (
    <Section id="provenance" title="Provenance and limits">
      <State r={r}>
        {p && <ul className="list-disc space-y-1 pl-5 text-xs">
          <li>Dataset schema {r.data?.schema_version}, exported {p.exported_at}. Source results SHA-256 <span className="break-all">{p.source_sha256}</span>.</li>
          <li>Source notebook SHA-256 <span className="break-all">{p.notebook_sha256 ?? "not recorded"}</span>.</li>
          <li><b className="text-white">The notebook’s algorithm implementations have not yet been independently audited.</b> Metrics, tables and curves were reproduced from the stored results.</li>
          <li>Everything on this page is served from stored notebook runs. Nothing here comes from the Interactive Lab (Playground, Arena, Policy Explorer), and Arena metrics are never mixed with it.</li>
        </ul>}
      </State>
    </Section>
  );
}

export default function Research() {
  return (
    <AppShell title="Historical Research" active="/research">
      <div className="mx-auto max-w-6xl space-y-4 p-4 sm:p-6">
        <p className="rounded-lg border border-sky-400/30 p-3 text-xs text-sky-200">Historical notebook results: 1,350 stored training runs. This is not the Interactive Lab, whose Arena trains new demo agents.</p>
        <Overview /><Configuration /><Performance /><Curves /><RunExplorer /><Provenance />
      </div>
    </AppShell>
  );
}
