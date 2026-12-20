"use client";

import { useEffect, useState } from "react";
import Board from "@/components/Board";
import { api, type Rollout, type SavedExperiment } from "@/lib/api";

const panel = "rounded-2xl border border-[#222a3d] bg-[#111624] p-4";
const button = "rounded-lg border border-[#303950] px-3 py-2 text-xs font-semibold hover:bg-white/5 disabled:opacity-40";
const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");
const STEP_MS = 1100;

/** Replays one greedy episode of a trained Lab agent and shows the Q-values behind each decision. */
export default function AgentReplay() {
  const [saved, setSaved] = useState<SavedExperiment[]>([]);
  const [jobId, setJobId] = useState<string | null>(null);
  const [source, setSource] = useState("");
  const [seed, setSeed] = useState("0");
  const [play, setPlay] = useState<Rollout | null>(null);
  const [shown, setShown] = useState(0);
  const [trail, setTrail] = useState([1]);
  const [moveId, setMoveId] = useState(0);
  const [auto, setAuto] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    // State is set from the response callbacks only; ?job_id= comes from the Arena or Policy Explorer links.
    const settle = (list: SavedExperiment[]) => {
      const fromUrl = new URLSearchParams(window.location.search).get("job_id");
      setSaved(list);
      if (fromUrl) setJobId(fromUrl);
      setSource(fromUrl ? `job:${fromUrl}` : list[0] ? `exp:${list[0].experiment_id}` : "");
    };
    api.experiments().then((r) => settle(r.experiments), (e) => { settle([]); setError(message(e)); });
  }, []);

  function step(rollout: Rollout, index: number) {
    const s = rollout.steps[index];
    const path = Array.from({ length: s.die + 1 }, (_, i) => s.from + i);
    if (s.final !== s.landing) path.push(s.final);
    setTrail(path); setMoveId((n) => n + 1); setShown(index + 1);
  }

  const playing = auto && play !== null && shown < play.steps.length; // stops by itself at the goal
  useEffect(() => {
    if (!playing || !play) return;
    const timer = setTimeout(() => step(play, shown), shown === 0 ? 0 : STEP_MS);
    return () => clearTimeout(timer);
  }, [playing, play, shown]);

  async function load() {
    setError(""); setAuto(false);
    try {
      const [kind, ...rest] = source.split(":");
      const id = rest.join(":");
      const value = Number(seed);
      const rollout = kind === "job" ? await api.rolloutJob(id, value) : await api.rolloutExperiment(id, value);
      setPlay(rollout); setShown(0); setTrail([1]); setMoveId((n) => n + 1);
    } catch (e) { setError(message(e)); }
  }

  const last = play && shown > 0 ? play.steps[shown - 1] : null;
  const done = play !== null && shown >= play.steps.length;

  return (
    <section aria-label="Agent replay" data-testid="replay" className={`${panel} space-y-3`}>
      <h2 className="text-sm font-semibold">Watch a trained agent play</h2>
      <p className="text-xs text-slate-400">Greedy play with the learned Q-table (no exploration) on a demo board. Lab experiments only, not historical results.</p>
      {error && <p role="alert" className="text-xs text-red-300">{error}</p>}
      <div className="flex flex-wrap items-end gap-3 text-xs text-slate-400">
        <label>Agent
          <select aria-label="Agent" className="mt-1 block rounded-lg border border-[#303950] bg-[#0b0e17] p-2 text-white" value={source} onChange={(e) => setSource(e.target.value)}>
            {jobId && <option value={`job:${jobId}`}>Current Arena run</option>}
            {saved.map((e) => <option key={e.experiment_id} value={`exp:${e.experiment_id}`}>{e.experiment_id}</option>)}
            {!jobId && saved.length === 0 && <option value="">No saved agents</option>}
          </select>
        </label>
        <label>Replay seed
          <input aria-label="Replay seed" type="number" min={0} className="mt-1 block w-24 rounded-lg border border-[#303950] bg-[#0b0e17] p-2 text-white" value={seed} onChange={(e) => setSeed(e.target.value)} />
        </label>
        <button className={button} disabled={!source} onClick={load}>Load agent</button>
        {play && <>
          <button className={button} disabled={done || playing} onClick={() => step(play, shown)}>Step</button>
          <button className={button} disabled={done} onClick={() => setAuto(!playing)}>{playing ? "Pause" : "Play"}</button>
          <button className={button} onClick={() => { setAuto(false); setShown(0); setTrail([1]); setMoveId((n) => n + 1); }}>Restart</button>
        </>}
      </div>
      {!play && !error && <p className="text-xs text-slate-400">{saved.length || jobId ? "Choose an agent and select Load agent." : "Train a run in the Algorithm Arena and save it, then choose it here."}</p>}
      {play && (
        <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,420px)_1fr]">
          <div><Board board={play.board} trail={trail} moveId={moveId} /></div>
          <div className="space-y-3 text-xs text-slate-300">
            <p role="status" data-testid="replay-status" className="font-semibold">
              {done ? (play.finished ? `Reached the goal in ${play.moves} moves (BFS minimum ${play.minimum_moves}). Total reward ${play.total_reward}.` : `Stopped after ${play.moves} moves without reaching the goal (truncated).`)
                : `${play.algorithm.replace("_", "-")} on ${play.board_id}: ${shown} of ${play.steps.length} moves shown.`}
            </p>
            {last ? (
              <div data-testid="replay-step">
                <p>Move {last.step}: rolled <b>{last.die}</b> from {last.from} to {last.landing}{last.transition !== "normal" && `, then ${last.transition} to ${last.final}`}.
                  {last.is_optimal === null ? "" : last.is_optimal ? " BFS agrees." : " BFS would choose a different die."}</p>
                <table className="mt-2 text-left">
                  <caption className="sr-only">Q-values for the legal dice at square {last.from}</caption>
                  <thead className="text-slate-400"><tr>{["Die", "Q-value", "Note"].map((h) => <th key={h} className="py-1 pr-4 font-medium">{h}</th>)}</tr></thead>
                  <tbody>
                    {Object.entries(last.q).map(([die, q]) => (
                      <tr key={die} className={`border-t border-[#222a3d] ${Number(die) === last.die ? "font-semibold text-violet-200" : ""}`}>
                        <td className="py-1 pr-4">{die}</td><td className="py-1 pr-4">{Math.round(q * 1000) / 1000}</td>
                        <td className="py-1">{[Number(die) === last.die && "chosen", last.bfs_optimal?.includes(Number(die)) && "BFS-optimal", last.untried.includes(Number(die)) && "never tried"].filter(Boolean).join(", ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <p className="text-slate-400">Select Step or Play to watch the agent move.</p>}
          </div>
        </div>
      )}
    </section>
  );
}
