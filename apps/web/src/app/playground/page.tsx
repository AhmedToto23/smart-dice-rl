"use client";

import { useEffect, useRef, useState } from "react";
import AppShell from "@/components/AppShell";
import AgentReplay from "@/components/AgentReplay";
import Board, { HOP_SECONDS } from "@/components/Board";
import { api, type Game, type Hint, type Move, type PresetBoard } from "@/lib/api";

type Played = Move & { optimal: boolean | null };
const panel = "rounded-2xl border border-[#222a3d] bg-[#111624] p-4";
const button = "rounded-lg border border-[#303950] px-3 py-2 text-xs font-semibold hover:bg-white/5 disabled:opacity-40";
const message = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export default function Playground() {
  const [boards, setBoards] = useState<PresetBoard[]>([]);
  const [boardId, setBoardId] = useState("");
  const [game, setGame] = useState<Game | null>(null);
  const [hint, setHint] = useState<Hint | null>(null);
  const [history, setHistory] = useState<Played[]>([]);
  const [trail, setTrail] = useState([1]);
  const [moveId, setMoveId] = useState(0);
  const [showHint, setShowHint] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const run = useRef(0); // ignores responses from an abandoned game
  const gameId = useRef("");

  function clear() {
    setHistory([]); setHint(null); setTrail([1]); setMoveId((n) => n + 1); setError("");
  }

  async function loadHint(id: string, ticket: number) {
    try {
      const next = await api.hint(id);
      if (ticket === run.current) setHint(next);
    } catch (e) {
      if (ticket === run.current) setError(message(e));
    }
  }

  async function start(preset: PresetBoard) {
    const ticket = ++run.current;
    setBoardId(preset.id); setBusy(true); setGame(null); clear();
    if (gameId.current) api.remove(gameId.current).catch(() => {}); // best-effort cleanup
    gameId.current = "";
    try {
      const created = await api.create(preset.board);
      if (ticket !== run.current) { api.remove(created.game_id).catch(() => {}); return; }
      gameId.current = created.game_id;
      setGame(created);
      await loadHint(created.game_id, ticket);
    } catch (e) {
      if (ticket === run.current) setError(message(e));
    }
    if (ticket === run.current) setBusy(false);
  }

  function loadBoards() {
    api.boards().then(
      (list) => { setBoards(list); if (list.length) return start(list[0]); setBusy(false); },
      (e) => { setError(message(e)); setBusy(false); },
    );
  }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(loadBoards, []);

  async function play(action: number) {
    if (!game) return;
    const ticket = run.current;
    setBusy(true); setError("");
    try {
      const move = await api.step(game.game_id, action);
      if (ticket !== run.current) return;
      const path = Array.from({ length: action + 1 }, (_, i) => move.previous_position + i);
      if (move.final_position !== move.landing_position) path.push(move.final_position);
      const optimal = hint ? hint.recommended_actions.includes(action) : null;
      setTrail(path); setMoveId((n) => n + 1); setHint(null);
      await new Promise((done) => setTimeout(done, HOP_SECONDS * (path.length - 1) * 1000));
      if (ticket !== run.current) return;
      setHistory((h) => [...h, { ...move, optimal }]);
      setGame({ ...game, state: { position: move.final_position, done: move.done, valid_actions: move.valid_actions } });
      await loadHint(game.game_id, ticket);
    } catch (e) {
      if (ticket === run.current) setError(message(e));
    }
    if (ticket === run.current) setBusy(false);
  }

  async function reset() {
    if (!game) return;
    const ticket = ++run.current;
    setBusy(true); setError("");
    try {
      const state = await api.reset(game.game_id);
      if (ticket !== run.current) return;
      clear(); setGame({ ...game, state });
      await loadHint(game.game_id, ticket);
    } catch (e) {
      if (ticket === run.current) setError(message(e));
    }
    if (ticket === run.current) setBusy(false);
  }

  const preset = boards.find((b) => b.id === boardId);
  const minimum = game?.solver.minimum_moves ?? null;
  const last = history[history.length - 1];
  const done = game?.state.done ?? false;
  const wasted = hint?.distance_to_goal != null && minimum != null ? history.length + hint.distance_to_goal - minimum : null;
  const status = !game ? (busy ? "Creating game…" : "No active game")
    : done ? `Finished in ${history.length} moves (optimal: ${minimum}).`
    : busy ? "Moving…" : "Choose a die value.";

  return (
    <AppShell title="Game Playground" active="/playground">
      <div className="mx-auto max-w-6xl space-y-4 p-4 sm:p-6">
        <div className="flex flex-wrap items-center gap-2">
          {boards.map((b) => (
            <button key={b.id} aria-pressed={b.id === boardId} onClick={() => start(b)}
              className={`${button} ${b.id === boardId ? "border-violet-400 bg-violet-500/20" : ""}`}>
              N = {b.board.size}
            </button>
          ))}
          {preset?.source === "demo" && <span className="rounded-full border border-amber-400/30 px-3 py-1 text-xs text-amber-300">Demo board, not research data</span>}
          <span className="grow" />
          <button className={button} disabled={!game || busy} onClick={reset}>Reset</button>
          <button className={button} disabled={!preset} onClick={() => preset && start(preset)}>New game</button>
        </div>

        {error && (
          <div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl border border-red-400/40 bg-red-500/10 p-3 text-sm text-red-200">
            <span className="grow">{error}</span>
            <button className={button} onClick={() => { setError(""); if (preset) start(preset); else { setBusy(true); loadBoards(); } }}>
              {preset ? "Start a new game" : "Retry"}
            </button>
          </div>
        )}

        <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
          <section className={panel}>
            {game ? <Board board={game.board} trail={trail} moveId={moveId} /> : <p className="py-24 text-center text-sm text-slate-400">{status}</p>}
          </section>

          <div className="space-y-4">
            <section className={panel}>
              <p role="status" className="text-sm font-semibold">{status}</p>
              <div className="mt-3 grid grid-cols-6 gap-1.5">
                {[1, 2, 3, 4, 5, 6].map((die) => (
                  <button key={die} aria-label={`Play ${die}`} disabled={busy || !game?.state.valid_actions.includes(die)} onClick={() => play(die)}
                    className={`aspect-square rounded-lg border text-lg font-bold disabled:cursor-not-allowed disabled:opacity-30 ${showHint && hint?.recommended_actions.includes(die) ? "border-amber-300 bg-amber-400/20" : "border-violet-400/40 bg-violet-500/10 hover:bg-violet-500/30"}`}>
                    {die}
                  </button>
                ))}
              </div>
              <p className="mt-2 text-xs text-slate-400">Dimmed values would overshoot the goal.</p>
              {last && (
                <p className="mt-3 text-xs text-slate-300" data-testid="last-move">
                  Rolled {last.dice_value}: {last.previous_position} to {last.landing_position}
                  {last.transition_type !== "normal" && `, then ${last.transition_type} to ${last.final_position}`}.
                </p>
              )}
              <dl className="mt-4 grid grid-cols-2 gap-3 text-xs text-slate-400">
                {([["Position", game?.state.position], ["Total reward", history.reduce((sum, m) => sum + m.reward, 0)], ["Your moves", history.length], ["BFS minimum", minimum], ["Extra moves so far", wasted]] as const).map(([label, value]) => (
                  <div key={label}><dt>{label}</dt><dd data-testid={label} className="text-lg font-bold text-white">{value ?? "–"}</dd></div>
                ))}
              </dl>
            </section>

            <section className={panel}>
              <button className={button} aria-expanded={showHint} onClick={() => setShowHint(!showHint)}>{showHint ? "Hide BFS hint" : "Show BFS hint"}</button>
              {showHint && (done ? <p className="mt-3 text-xs text-slate-400">Goal reached. No moves left.</p> : hint ? (
                <div className="mt-3 space-y-1 text-xs text-slate-300">
                  <p>Recommended: <b className="text-amber-300">{hint.recommended_actions[0]}</b></p>
                  <p>All optimal values: {hint.recommended_actions.join(", ")}</p>
                  <p>Shortest remaining moves: {hint.distance_to_goal}</p>
                  <p className="pt-1 text-slate-400">Path: {hint.path.map((s) => `roll ${s.dice_value} to ${s.final_position}`).join(", ")}</p>
                </div>
              ) : <p className="mt-3 text-xs text-slate-400">{busy ? "Loading hint…" : "Hint unavailable."}</p>)}
            </section>
          </div>
        </div>

        <section tabIndex={0} aria-label="Move history" className={`${panel} overflow-x-auto`}>
          <h2 className="text-sm font-semibold">Move history</h2>
          {history.length === 0 ? <p className="mt-2 text-xs text-slate-400">No moves yet.</p> : (
            <table className="mt-3 w-full text-left text-xs text-slate-300">
              <thead className="text-slate-400"><tr>{["Move", "Die", "From", "Landed", "Final", "Reward", "BFS verdict"].map((h) => <th key={h} className="py-1 pr-3 font-medium">{h}</th>)}</tr></thead>
              <tbody>
                {history.map((m, i) => (
                  <tr key={i} className="border-t border-[#222a3d]">
                    {[i + 1, m.dice_value, m.previous_position, m.landing_position, m.final_position, m.reward, m.optimal === null ? "Not checked" : m.optimal ? "Optimal" : "Not optimal"].map((v, j) => <td key={j} className="py-1.5 pr-3">{v}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <AgentReplay />
      </div>
    </AppShell>
  );
}
