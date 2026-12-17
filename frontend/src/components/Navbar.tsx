"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Brain, Database, Flame, GitPullRequest, RotateCcw, Server } from "lucide-react";
import { useState } from "react";
import { useMemoryMode } from "./MemoryContext";
import { resetDemo } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: GitPullRequest },
  { href: "/incidents", label: "Incidents", icon: Flame },
  { href: "/services/payments-service", label: "Services", icon: Server },
  { href: "/memory", label: "Memory Explorer", icon: Database },
];

export function Navbar({ onReset }: { onReset?: () => void }) {
  const pathname = usePathname();
  const { memoryEnabled, toggleMemory } = useMemoryMode();
  const [resetting, setResetting] = useState(false);

  const handleReset = async () => {
    setResetting(true);
    try {
      await resetDemo();
      onReset?.();
    } finally {
      setResetting(false);
    }
  };

  return (
    <header className="sticky top-0 z-40 border-b border-gray-800/80 bg-[#090d16]/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/15 ring-1 ring-emerald-500/40">
              <Brain className="h-4 w-4 text-emerald-400" />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-white">DéjàDeploy</span>
              <span className="ml-2 rounded bg-gray-800 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-gray-400">
                PayKaro SRE
              </span>
            </div>
          </Link>

          <nav className="flex items-center gap-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active =
                item.href === "/" ? pathname === "/" : pathname.startsWith(item.href.split("/").slice(0, 2).join("/"));
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                    active
                      ? "bg-gray-800 text-white"
                      : "text-gray-400 hover:bg-gray-800/50 hover:text-gray-200"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={toggleMemory}
            data-testid="memory-toggle"
            className={`flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
              memoryEnabled
                ? "border-emerald-500/50 bg-emerald-500/15 text-emerald-300 shadow-[0_0_16px_-4px_rgba(16,185,129,0.4)]"
                : "border-gray-700 bg-gray-800/80 text-gray-400"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                memoryEnabled ? "bg-emerald-400 animate-pulse" : "bg-gray-500"
              }`}
            />
            Memory {memoryEnabled ? "ON" : "OFF"}
          </button>

          <button
            type="button"
            onClick={handleReset}
            disabled={resetting}
            className="flex items-center gap-1.5 rounded-lg border border-gray-800 bg-gray-900 px-3 py-1.5 text-xs font-medium text-gray-300 transition hover:border-gray-700 hover:bg-gray-800 disabled:opacity-50"
          >
            <RotateCcw className={`h-3.5 w-3.5 ${resetting ? "animate-spin" : ""}`} />
            {resetting ? "Resetting..." : "Reset Memory"}
          </button>
        </div>
      </div>
    </header>
  );
}
