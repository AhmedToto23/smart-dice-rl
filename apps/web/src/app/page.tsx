
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import AppShell from "@/components/AppShell";
import { api, research, type ROverview } from "@/lib/api";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  BrainCircuit,
  CheckCircle2,
  Dices,
  FlaskConical,
  Gamepad2,
  GitBranch,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";

const features = [
  {
    number: "01",
    title: "Game Playground",
    description:
      "Explore the board, choose dice values, and understand snakes, ladders, and legal moves.",
    href: "/playground",
    icon: Gamepad2,
    color: "text-violet-300",
    background: "bg-violet-500/10",
  },
  {
    number: "02",
    title: "Algorithm Arena",
    description:
      "Compare Q-Learning, SARSA, and Expected SARSA under the same game conditions.",
    href: "/arena",
    icon: FlaskConical,
    color: "text-sky-300",
    background: "bg-sky-500/10",
  },
  {
    number: "03",
    title: "Policy Explorer",
    description:
      "Inspect learned decisions and understand how an agent chooses its next action.",
    href: "/policy",
    icon: GitBranch,
    color: "text-emerald-300",
    background: "bg-emerald-500/10",
  },
  {
    number: "04",
    title: "Research Dashboard",
    description:
      "Inspect stored historical runs, M1–M3, learning curves, and final-checkpoint optimality.",
    href: "/research",
    icon: BarChart3,
    color: "text-amber-300",
    background: "bg-amber-500/10",
  },
];

type Check = "checking" | "ok" | "failed";

function StatusItem({ state, label }: { state: Check; label: string }) {
  const color = state === "ok" ? "text-emerald-400" : state === "failed" ? "text-red-400" : "text-amber-300";
  const word = state === "ok" ? "OK" : state === "failed" ? "Unavailable" : "Checking";
  return (
    <div className="flex items-center gap-2 text-xs text-slate-400">
      {state === "ok" ? <CheckCircle2 size={15} className={color} aria-hidden /> : <span aria-hidden className={`h-2.5 w-2.5 rounded-full ${state === "failed" ? "bg-red-400" : "bg-amber-300"}`} />}
      <span>{label}: <span className={color}>{word}</span></span>
    </div>
  );
}

export default function Home() {
  const [apiState, setApiState] = useState<Check>("checking");
  const [dataState, setDataState] = useState<Check>("checking");
  const [overview, setOverview] = useState<ROverview | null>(null);
  useEffect(() => {
    api.health().then(() => setApiState("ok"), () => setApiState("failed"));
    research<ROverview>("/overview").then((o) => { setOverview(o); setDataState("ok"); }, () => setDataState("failed"));
  }, []);

  return (
    <AppShell title="Overview" active="/">
        <div className="mx-auto max-w-[1500px] space-y-8 px-5 py-8 sm:px-8 lg:px-10">
          <motion.section
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="relative overflow-hidden rounded-2xl border border-violet-400/15 bg-gradient-to-br from-[#191b38] via-[#15182c] to-[#111624] p-6 sm:p-9"
          >
            <div className="pointer-events-none absolute -right-20 -top-32 h-80 w-80 rounded-full bg-violet-500/10 blur-3xl" />

            <div className="relative max-w-2xl">
              <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-violet-300/20 bg-violet-300/[0.08] px-3 py-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-violet-200">
                <Sparkles size={13} />
                Reinforcement Learning Laboratory
              </div>

              <h2 className="text-3xl font-bold leading-tight tracking-tight text-white sm:text-4xl lg:text-5xl">
                Learn to win.
                <br />
                <span className="bg-gradient-to-r from-violet-300 to-indigo-300 bg-clip-text text-transparent">
                  One decision at a time.
                </span>
              </h2>

              <p className="mt-5 max-w-xl text-sm leading-7 text-slate-400 sm:text-base">
                Explore how reinforcement learning agents master a
                strategic board game. Experiment with algorithms, inspect
                policies, and understand the science behind every move.
              </p>

              <div className="mt-7 flex flex-wrap gap-3">
                <button
                  onClick={() =>
                    document
                      .getElementById("explore")
                      ?.scrollIntoView({ behavior: "smooth" })
                  }
                  className="flex items-center gap-2 rounded-xl bg-violet-600 px-5 py-3 text-xs font-semibold text-white shadow-lg shadow-violet-500/20 transition hover:bg-violet-700"
                >
                  Explore the laboratory
                  <ArrowRight size={15} />
                </button>

                <a
                  href="#research-status"
                  className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-5 py-3 text-xs font-semibold text-slate-200 transition hover:bg-white/[0.08]"
                >
                  Research status
                  <ArrowUpRight size={15} />
                </a>
              </div>
            </div>

            <div className="pointer-events-none absolute bottom-0 right-4 hidden h-64 w-64 items-center justify-center opacity-30 xl:flex">
              <div className="absolute h-52 w-52 rounded-full border border-violet-300/20" />
              <div className="absolute h-40 w-40 rounded-full border border-violet-300/20" />
              <div className="absolute h-28 w-28 rounded-full border border-violet-300/20" />
              <div className="flex h-20 w-20 rotate-12 items-center justify-center rounded-2xl border border-violet-200/30 bg-violet-300/10 shadow-2xl shadow-violet-500/20">
                <Dices size={43} className="text-violet-200" />
              </div>
            </div>
          </motion.section>

          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              {
                label: "Board sizes",
                value: "30 / 50 / 100",
                detail: "Squares per environment",
                icon: Dices,
                color: "text-violet-300",
                bg: "bg-violet-400/10",
              },
              {
                label: "RL algorithms",
                value: "03",
                detail: "Learning strategies",
                icon: BrainCircuit,
                color: "text-sky-300",
                bg: "bg-sky-400/10",
              },
              {
                label: "Baselines",
                value: "03",
                detail: "Random · Always-Roll-6 · BFS oracle",
                icon: Target,
                color: "text-emerald-300",
                bg: "bg-emerald-400/10",
              },
              {
                label: "Historical runs",
                value: overview ? overview.runs.toLocaleString("en-US") : "—",
                detail: "Stored notebook experiments",
                icon: Activity,
                color: "text-amber-300",
                bg: "bg-amber-400/10",
              },
            ].map((item, index) => {
              const Icon = item.icon;

              return (
                <motion.div
                  key={item.label}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.08, duration: 0.4 }}
                  className="rounded-2xl border border-[#222a3d] bg-[#111624] p-5 transition hover:border-violet-400/20"
                >
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-medium text-slate-400">
                      {item.label}
                    </p>
                    <div className={`rounded-lg p-2 ${item.bg}`}>
                      <Icon size={17} className={item.color} />
                    </div>
                  </div>
                  <p className="mt-5 text-2xl font-bold tracking-tight text-white">
                    {item.value}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {item.detail}
                  </p>
                </motion.div>
              );
            })}
          </section>

          <section id="explore" className="space-y-5 scroll-mt-24">
            <div className="flex items-end justify-between gap-4">
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-violet-300">
                  Explore
                </p>
                <h2 className="mt-2 text-xl font-bold text-white">
                  The laboratory
                </h2>
                <p className="mt-1 text-xs text-slate-400">
                  Your tools for experimentation and discovery.
                </p>
              </div>
              <span className="hidden text-[11px] text-slate-400 sm:block">
                04 modules
              </span>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              {features.map((feature, index) => {
                const Icon = feature.icon;

                return (
                  <motion.div
                    key={feature.number}
                    initial={{ opacity: 0, y: 15 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.15 + index * 0.08 }}
                    className="group rounded-2xl border border-[#222a3d] bg-[#111624] p-5 sm:p-6"
                  >
                    <div className="flex items-start justify-between">
                      <div className={`rounded-xl p-3 ${feature.background}`}>
                        <Icon size={21} className={feature.color} />
                      </div>
                      <span className="font-mono text-xs text-slate-400">
                        {feature.number}
                      </span>
                    </div>

                    <h3 className="mt-5 text-base font-semibold text-slate-100">
                      {feature.title}
                    </h3>
                    <p className="mt-2 max-w-md text-xs leading-6 text-slate-400">
                      {feature.description}
                    </p>

                    <Link href={feature.href} className="mt-5 inline-flex items-center gap-2 text-xs font-semibold text-violet-300 underline-offset-4 hover:underline">
                      Open {feature.title}
                      <ArrowRight size={14} />
                    </Link>
                  </motion.div>
                );
              })}
            </div>
          </section>

          <section
            id="research-status"
            className="rounded-2xl border border-[#222a3d] bg-[#111624] p-5 sm:p-6"
          >
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <ShieldCheck size={18} className="text-amber-300" />
                  <h2 className="text-sm font-semibold text-white">
                    Research integrity
                  </h2>
                </div>
                <p className="mt-2 max-w-2xl text-xs leading-6 text-slate-400">
                  The stored notebook results are connected through the
                  read-only Historical Research dashboard. The notebook’s
                  algorithm implementations have not yet been independently
                  audited, and the 1,350 experiments were not rerun.
                </p>
              </div>

              <span role="status" className={`rounded-full border px-3 py-1.5 text-[10px] font-semibold ${dataState === "ok" ? "border-emerald-400/20 bg-emerald-400/[0.07] text-emerald-300" : dataState === "failed" ? "border-red-400/30 bg-red-400/[0.07] text-red-300" : "border-amber-400/30 text-amber-300"}`}>
                {dataState === "ok" ? "Historical data connected" : dataState === "failed" ? "Historical data unavailable" : "Checking historical data"}
              </span>
            </div>

            <div className="mt-5 grid gap-3 border-t border-[#222a3d] pt-5 sm:grid-cols-3">
              <StatusItem state={apiState} label="Backend API" />
              <StatusItem state={dataState} label="Historical dataset (hash-verified on load)" />
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <ShieldCheck size={15} className="text-amber-300" aria-hidden />
                <span>Notebook algorithm audit: <span className="text-amber-300">{overview ? overview.provenance.algorithm_audit : "pending"}</span></span>
              </div>
            </div>
          </section>

          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-[#222a3d] py-5 text-[10px] text-slate-400">
            <span>SMART DICE RL · Reinforcement Learning Laboratory</span>
            <span>Interactive research project · v0.1.0</span>
          </footer>
        </div>
    </AppShell>
  );
}
