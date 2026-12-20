"use client";

import Link from "next/link";
import { MotionConfig } from "framer-motion";
import { useEffect, useState, type ReactNode } from "react";
import { BrainCircuit, BookOpen, Compass, Microscope, FlaskConical, Gamepad2, LayoutDashboard } from "lucide-react";
import { api } from "@/lib/api";

const links = [
  { href: "/", name: "Overview", icon: LayoutDashboard },
  { href: "/playground", name: "Game Playground", icon: Gamepad2 },
  { href: "/arena", name: "Algorithm Arena", icon: FlaskConical },
  { href: "/policy", name: "Policy Explorer", icon: Compass },
  { href: "/research", name: "Historical Research", icon: Microscope },
  { href: "/about", name: "About", icon: BookOpen },
];

export default function AppShell({ title, active, children }: { title: string; active: string; children: ReactNode }) {
  const [status, setStatus] = useState("Checking API");
  useEffect(() => {
    api.health().then(() => setStatus("API connected"), () => setStatus("API offline"));
  }, []);
  const dot = status === "API connected" ? "bg-emerald-400" : status === "API offline" ? "bg-red-400" : "bg-amber-400";

  return (
    <div className="flex min-h-screen flex-col text-slate-100 lg:flex-row">
      <aside className="border-b border-[#222a3d] bg-[#0e1320] p-3 lg:sticky lg:top-0 lg:h-screen lg:w-60 lg:shrink-0 lg:border-b-0 lg:border-r lg:p-4">
        <div className="mb-3 flex items-center gap-3 px-2 lg:mb-8 lg:mt-2">
          <span className="rounded-xl bg-violet-500 p-2"><BrainCircuit size={20} /></span>
          <span className="text-sm font-bold">Smart Dice RL Lab</span>
        </div>
        <nav aria-label="Main" className="flex flex-wrap gap-1 lg:flex-col">
          {links.map(({ href, name, icon: Icon }) => (
            <Link key={href} href={href} aria-current={active === href ? "page" : undefined}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-[13px] ${active === href ? "bg-violet-500/15 font-semibold text-violet-200" : "text-slate-400 hover:bg-white/5 hover:text-white"}`}>
              <Icon size={17} />{name}
            </Link>
          ))}
        </nav>
      </aside>
      <main className="min-w-0 flex-1">
        <header className="flex h-16 items-center justify-between border-b border-[#222a3d] px-5 sm:px-8">
          <h1 className="text-sm font-semibold">{title}</h1>
          <p role="status" className="flex items-center gap-2 text-xs text-slate-300">
            <span className={`h-2 w-2 rounded-full ${dot}`} />{status}
          </p>
        </header>
        <MotionConfig reducedMotion="user">{children}</MotionConfig>
      </main>
    </div>
  );
}
