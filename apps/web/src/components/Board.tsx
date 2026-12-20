"use client";

import { motion, useReducedMotion } from "framer-motion";
import type { Board as BoardData } from "@/lib/api";

export const HOP_SECONDS = 0.18;

/** trail: squares the token visits; a single entry means it is at rest. */
type Props = {
  board: BoardData; trail: number[]; moveId: number;
  marks?: Record<number, "agree" | "disagree" | "ambiguous">; // policy comparison badges
  onSelect?: (square: number) => void; // makes squares clickable
};
const badges = { agree: ["✓", "bg-emerald-600"], disagree: ["✗", "bg-red-600"], ambiguous: ["?", "bg-amber-600"] };

export default function Board({ board, trail, moveId, marks, onSelect }: Props) {
  const Cell = onSelect ? "button" : "div";
  const reduced = useReducedMotion();
  const cols = board.size === 30 ? 6 : 10;
  const rows = Math.ceil(board.size / cols);
  const cell = (n: number) => {
    const row = Math.floor((n - 1) / cols);
    const offset = (n - 1) % cols;
    return { x: (row % 2 ? cols - 1 - offset : offset) + 0.5, y: rows - row - 0.5 };
  };
  const links = [
    ...Object.entries(board.ladders).map(([a, b]) => ({ from: Number(a), to: b, ladder: true })),
    ...Object.entries(board.snakes).map(([a, b]) => ({ from: Number(a), to: b, ladder: false })),
  ];
  const left = trail.map((n) => `${(cell(n).x / cols) * 100}%`);
  const top = trail.map((n) => `${(cell(n).y / rows) * 100}%`);

  return (
    <div className="relative w-full" style={{ aspectRatio: `${cols} / ${rows}` }}
      role={onSelect ? "group" : "img"} aria-label={`Board of ${board.size} squares. Player on square ${trail[trail.length - 1]}. ${links.map((l) => `${l.ladder ? "Ladder" : "Snake"} ${l.from} to ${l.to}`).join(", ")}.`}>
      {Array.from({ length: board.size }, (_, i) => i + 1).map((n) => {
        const { x, y } = cell(n);
        const up = board.ladders[n];
        const down = board.snakes[n];
        const tone = up ? "border-emerald-400/60 bg-emerald-500/15" : down ? "border-rose-400/60 bg-rose-500/15"
          : n === board.size ? "border-amber-300/70 bg-amber-400/15" : n === 1 ? "border-sky-300/60 bg-sky-400/15" : "border-[#222a3d] bg-[#141a2a]";
        return (
          <div key={n} className="absolute p-px sm:p-0.5" style={{ left: `${((x - 0.5) / cols) * 100}%`, top: `${((y - 0.5) / rows) * 100}%`, width: `${100 / cols}%`, height: `${100 / rows}%` }}>
            <Cell onClick={onSelect && (() => onSelect(n))} aria-label={onSelect && `Square ${n}${marks?.[n] ? `, ${marks[n]}` : ""}`}
              className={`${onSelect ? "w-full cursor-pointer text-left hover:brightness-150 " : ""}relative flex h-full flex-col justify-between rounded-md border p-0.5 text-[9px] leading-none sm:p-1 sm:text-[11px] ${tone}`}>
              <span className="text-slate-300">{n}</span>
              <span className="self-end font-semibold text-white">{up ? `↑${up}` : down ? `↓${down}` : n === board.size ? "Goal" : n === 1 ? "Start" : ""}</span>
              {marks?.[n] && <span className={`absolute right-0 top-0 rounded-bl px-0.5 text-[9px] font-bold text-white ${badges[marks[n]][1]}`}>{badges[marks[n]][0]}</span>}
            </Cell>
          </div>
        );
      })}
      <svg viewBox={`0 0 ${cols} ${rows}`} className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden>
        {links.map(({ from, to, ladder }) => {
          const a = cell(from), b = cell(to);
          if (ladder) return (
            <g key={from} stroke="#34d399" opacity={0.65}>
              <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} strokeWidth={0.2} strokeDasharray="0.04 0.16" />
              {[-0.1, 0.1].map((d) => {
                const len = Math.hypot(b.x - a.x, b.y - a.y);
                const dx = (-(b.y - a.y) / len) * d, dy = ((b.x - a.x) / len) * d;
                return <line key={d} x1={a.x + dx} y1={a.y + dy} x2={b.x + dx} y2={b.y + dy} strokeWidth={0.045} />;
              })}
            </g>
          );
          return (
            <g key={from} opacity={0.7}>
              <path d={`M${a.x} ${a.y} C${a.x + 1} ${a.y + (b.y - a.y) / 3} ${b.x - 1} ${a.y + ((b.y - a.y) * 2) / 3} ${b.x} ${b.y}`} fill="none" stroke="#fb7185" strokeWidth={0.1} strokeLinecap="round" />
              <circle cx={a.x} cy={a.y} r={0.14} fill="#fb7185" />
            </g>
          );
        })}
      </svg>
      <motion.div key={moveId} data-testid="token" data-square={trail[trail.length - 1]}
        className="pointer-events-none absolute z-10 -ml-2 -mt-2 h-4 w-4 rounded-full border-2 border-white bg-violet-500 shadow-lg shadow-violet-400 sm:-ml-3 sm:-mt-3 sm:h-6 sm:w-6"
        initial={{ left: left[0], top: top[0] }} animate={{ left, top }}
        transition={{ duration: reduced ? 0 : HOP_SECONDS * (trail.length - 1), ease: "easeInOut" }} />
    </div>
  );
}
