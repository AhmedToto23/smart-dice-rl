"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/AppShell";
import Board from "@/components/Board";
import { api, type PolicyReport, type PolicyState, type Status } from "@/lib/api";

const panel = "rounded-2xl border border-[#222a3d] bg-[#111624] p-4";
const button = "rounded-lg border border-[#303950] px-3 py-2 text-xs font-semibold hover:bg-white/5 disabled:opacity-40";
const arena = <Link href="/arena" className="text-violet-300 underline">Go to the Algorithm Arena</Link>;
const tone: Record<Status, string> = { agree: "text-emerald-300", disagree: "text-red-300", ambiguous: "text-amber-300" };

function label(s: PolicyState) {
  if (s.status === "agree") return "✓ Agrees with BFS";
  if (s.status === "disagree") return "✗ Disagrees with BFS";
  if (s.reason === "unvisited") return "? Unvisited: no action was ever tried";
  if (s.reason === "untried") return "? Undertrained: greedy choice is an untried die";
  return "? Tie between optimal and non-optimal dice";
}

function Explorer({ report }: { report: PolicyReport }) {
  const [path, setPath] = useState<number[]>([1]); // visited squares; the last is selected
  const [move, setMove] = useState({ id: 0, trail: [1] });
  const [mode, setMode] = useState<"agent" | "bfs">("agent");
  const [onlyProblems, setOnlyProblems] = useState(false);
  const position = path[path.length - 1];
  const states = report.states;
  const current = states.find((s) => s.state === position);
  const goal = position === report.board.size;
  const jumpsTo = report.board.snakes[position] ?? report.board.ladders[position];
  const choices = current ? (mode === "agent" ? current.greedy : current.optimal) : [];
  const next = current?.actions.find((a) => a.die === choices[0]);
  const count = (status: Status) => states.filter((s) => s.status === status).length;

  function show(nextPath: number[], trail = [nextPath[nextPath.length - 1]]) {
    setPath(nextPath); setMove((m) => ({ id: m.id + 1, trail }));
  }
  function go(a: PolicyState["actions"][number]) {
    const trail = [position, a.landing];
    if (a.final !== a.landing) trail.push(a.final);
    show([...path, a.final], trail);
  }

  return (
    <>
      <p className="text-xs text-slate-300"><Link className="mr-3 text-violet-300 underline" href={`/playground?job_id=${report.job_id}`}>Watch this agent play</Link>{report.algorithm.replace("_", "-")} on {report.board_id}, {report.episodes} episodes, seed {report.seed}{report.exploratory && " (exploratory: γ below 1)"}. <span className="text-amber-300">Demo training run, not research data.</span></p>
      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
        <section className={panel}>
          <Board board={report.board} trail={move.trail} moveId={move.id} onSelect={(n) => show([...path, n])}
            marks={Object.fromEntries(states.map((s) => [s.state, s.status]))} />
          <p className="mt-3 text-xs text-slate-400">Click a square. ✓ agrees with BFS, ✗ disagrees, ? ambiguous.</p>
        </section>

        <section className={`${panel} space-y-3 text-xs`} aria-live="polite">
          <div className="flex gap-2">
            {(["agent", "bfs"] as const).map((m) => <button key={m} aria-pressed={mode === m} onClick={() => setMode(m)} className={`${button} ${mode === m ? "border-violet-400 bg-violet-500/20" : ""}`}>{m === "agent" ? "Agent policy" : "BFS policy"}</button>)}
          </div>
          <h2 className="text-lg font-bold" data-testid="selected">Square {position}</h2>
          {current ? (
            <>
              <p className={`font-semibold ${tone[current.status]}`} data-testid="status">{label(current)}</p>
              <p>Agent greedy: <b>{current.greedy.length > 1 ? `tied between ${current.greedy.join(", ")}` : current.greedy[0]}</b></p>
              <p>BFS optimal: <b className="text-amber-300">{current.optimal.join(", ")}</b></p>
              <p>Moves to goal (BFS): <b>{current.distance}</b></p>
              <table className="w-full text-left">
                <thead className="text-slate-400"><tr><th>Die</th><th>Q-value</th><th>Goes to</th><th /></tr></thead>
                <tbody>
                  {current.actions.map((a) => (
                    <tr key={a.die} className={`border-t border-[#222a3d] ${choices.includes(a.die) ? "bg-violet-500/15" : ""}`}>
                      <td className="py-1">{a.die}{current.greedy.includes(a.die) && " (agent)"}{current.optimal.includes(a.die) && " ★"}</td>
                      <td>{a.tried ? a.q.toFixed(3) : "untried"}</td>
                      <td>{a.transition === "normal" ? a.final : `${a.landing}, ${a.transition} to ${a.final}`}</td>
                      <td><button aria-label={`Try die ${a.die}`} className="px-1 text-violet-300 underline" onClick={() => go(a)}>Try</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="text-slate-400">★ BFS optimal. Highlighted rows follow the chosen policy.</p>
              {next && path.includes(next.final) && <p className="text-amber-300">Following this returns to a square already on your path.</p>}
            </>
          ) : (
            <p className="text-slate-300">{goal ? "Goal reached. There are no actions." : jumpsTo ? `A piece never rests here: it moves immediately to ${jumpsTo}.` : "This square has no policy: it is unreachable or cannot reach the goal."}</p>
          )}
          <div className="flex flex-wrap gap-2">
            <button className={button} disabled={!next} onClick={() => next && go(next)}>{next ? `${choices.length > 1 ? "Follow tie with" : "Follow"} die ${next.die}` : "Follow"}</button>
            <button className={button} disabled={path.length === 1} onClick={() => show(path.slice(0, -1))}>Back</button>
            <button className={button} onClick={() => show([1])}>Reset</button>
          </div>
        </section>
      </div>

      <section className={panel}>
        <h2 className="text-sm font-semibold">Policy comparison</h2>
        <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-5">
          {([["States compared", states.length], ["Agree", count("agree")], ["Disagree", count("disagree")], ["Ambiguous", count("ambiguous")],
            ["Strict agreement", `${((count("agree") / states.length) * 100).toFixed(1)}%`]] as const).map(([name, value]) => (
            <div key={name}><dt className="text-xs text-slate-400">{name}</dt><dd className="text-lg font-bold" data-testid={name}>{value}</dd></div>
          ))}
        </dl>
        <p className="mt-3 text-xs text-slate-400">
          Denominator: the {states.length} non-goal squares reachable from square 1 that can reach the goal. Strict agreement is Agree divided by that number; ambiguous squares never count. A square is ambiguous if a legal die was never tried (the greedy choice then comes from the zero starting value) or its greedy tie mixes optimal and non-optimal dice. The Arena’s policy agreement, {(report.policy_agreement * 100).toFixed(1)}%, instead gives each square partial credit for the share of tied greedy dice that are optimal. Agreement does not show that a Q-value has converged.
        </p>
        <label className="mt-3 flex items-center gap-2 text-xs"><input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} />Show only disagreements and ambiguous squares</label>
        <div tabIndex={0} role="region" aria-label="State comparison table" className="mt-2 max-h-80 overflow-auto">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 bg-[#111624] text-slate-400"><tr><th className="py-1">Square</th><th>Agent</th><th>BFS</th><th>To goal</th><th>Comparison</th></tr></thead>
            <tbody>
              {states.filter((s) => !onlyProblems || s.status !== "agree").map((s) => (
                <tr key={s.state} className="border-t border-[#222a3d]">
                  <td className="py-1"><button className="px-2 text-violet-300 underline" onClick={() => show([...path, s.state])}>{s.state}</button></td>
                  <td>{s.greedy.join(", ")}</td><td>{s.optimal.join(", ")}</td><td>{s.distance}</td><td className={tone[s.status]}>{label(s)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function Loader() {
  const jobId = useSearchParams().get("job_id");
  const [data, setData] = useState<{ id: string; report?: PolicyReport; error?: string }>();
  const load = useCallback((id: string) => {
    api.policy(id).then((report) => setData({ id, report }), (e: Error) => setData({ id, error: e.message }));
  }, []);
  useEffect(() => { if (jobId) load(jobId); }, [jobId, load]);

  if (!jobId) return <p className="text-sm text-slate-300">No training run selected. Finish a run and choose “Explore policy”. {arena}</p>;
  if (data?.id !== jobId) return <p role="status" className="text-sm text-slate-400">Loading policy…</p>;
  if (data.report) return <Explorer key={jobId} report={data.report} />;
  return (
    <div role="alert" className="space-y-3 rounded-xl border border-red-400/40 bg-red-500/10 p-4 text-sm text-red-200">
      <p>{data.error}</p>
      {data.error?.includes("was not found") && <p>Jobs are kept in memory, so restarting the backend removes them. Train a new run.</p>}
      <div className="flex gap-3"><button className={button} onClick={() => { setData(undefined); load(jobId); }}>Retry</button>{arena}</div>
    </div>
  );
}

export default function Policy() {
  return (
    <AppShell title="Policy Explorer" active="/policy">
      <div className="mx-auto max-w-6xl space-y-4 p-4 sm:p-6">
        <Suspense fallback={<p className="text-sm text-slate-400">Loading…</p>}><Loader /></Suspense>
      </div>
    </AppShell>
  );
}
