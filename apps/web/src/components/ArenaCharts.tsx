"use client";

import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { TrainingResult } from "@/lib/api";

function Chart({ title, data, color, minimum, domain }: { title: string; data: { episode: number; value: number | null }[]; color: string; minimum?: number; domain?: [number, number] }) {
  return (
    <figure className="rounded-2xl border border-[#222a3d] bg-[#111624] p-4">
      <figcaption className="mb-3 text-xs font-semibold text-slate-200">{title}</figcaption>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data} margin={{ left: -15, right: 8 }}>
          <CartesianGrid stroke="#222a3d" />
          <XAxis dataKey="episode" type="number" domain={["dataMin", "dataMax"]} stroke="#8992a8" fontSize={11} />
          <YAxis domain={domain} stroke="#8992a8" fontSize={11} />
          <Tooltip contentStyle={{ background: "#0e1320", border: "1px solid #303950", fontSize: 12 }} labelFormatter={(e) => `Episode ${e}`} />
          {minimum !== undefined && <ReferenceLine y={minimum} stroke="#fcd34d" strokeDasharray="5 4" ifOverflow="extendDomain" />}
          <Line dataKey="value" stroke={color} strokeWidth={2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </figure>
  );
}

export default function ArenaCharts({ result }: { result: TrainingResult }) {
  const rewards = result.training.reward_history;
  const size = Math.ceil(rewards.length / 200);
  const binned = Array.from({ length: Math.ceil(rewards.length / size) }, (_, i) => {
    const bin = rewards.slice(i * size, (i + 1) * size);
    return { episode: i * size + bin.length, value: bin.reduce((a, b) => a + b, 0) / bin.length };
  });
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Chart title={`Training reward (mean of ${size}-episode bins)`} data={binned} color="#a78bfa" />
      <Chart title="Greedy evaluation success rate (%)" color="#34d399" domain={[0, 100]}
        data={result.checkpoints.map((c) => ({ episode: c.episode, value: c.success_rate * 100 }))} />
      <Chart title={`Greedy mean moves (dashed: BFS minimum ${result.minimum_moves})`} color="#38bdf8" minimum={result.minimum_moves}
        data={result.checkpoints.map((c) => ({ episode: c.episode, value: c.mean_moves }))} />
    </div>
  );
}
