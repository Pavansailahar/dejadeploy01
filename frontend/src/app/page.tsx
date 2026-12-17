"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Brain,
  Database,
  Flame,
  GitPullRequest,
  Play,
  Sparkles,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { RiskBadge } from "@/components/RiskBadge";
import { useMemoryMode } from "@/components/MemoryContext";
import {
  analyzePR,
  fetchHealth,
  fetchMemoryStats,
  fetchPRs,
  getReplaySSEUrl,
} from "@/lib/api";
import type { HealthResponse, MemoryStatsResponse, PullRequest, RiskReport } from "@/lib/types";

const MONTHS = [
  { key: "2026-06", label: "Jun" },
  { key: "2026-07", label: "Jul" },
  { key: "2026-08", label: "Aug" },
  { key: "2026-09", label: "Sep" },
  { key: "2026-10", label: "Oct" },
  { key: "2026-11", label: "Nov" },
];

export default function DashboardPage() {
  const { memoryEnabled } = useMemoryMode();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [stats, setStats] = useState<MemoryStatsResponse | null>(null);
  const [prs, setPrs] = useState<PullRequest[]>([]);
  const [reports, setReports] = useState<Record<number, RiskReport>>({});
  const [analyzingPr, setAnalyzingPr] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);

  // Replay SSE state
  const [replaying, setReplaying] = useState(false);
  const [activeMonth, setActiveMonth] = useState<string | null>(null);
  const [completedMonths, setCompletedMonths] = useState<string[]>([]);
  const [replayTotals, setReplayTotals] = useState({
    commits: 0,
    deploys: 0,
    incidents: 0,
    memories_retained: 0,
    observations: 0,
    banks: 7,
  });
  const [replayLog, setReplayLog] = useState<string[]>([]);
  const [replayStatus, setReplayStatus] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [h, s, p] = await Promise.all([
        fetchHealth().catch(() => null),
        fetchMemoryStats().catch(() => null),
        fetchPRs().catch(() => []),
      ]);
      setHealth(h);
      setStats(s);
      setPrs(p);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAnalyze = async (prNumber: number) => {
    setAnalyzingPr(prNumber);
    try {
      const rep = await analyzePR(prNumber, memoryEnabled);
      setReports((prev) => ({ ...prev, [prNumber]: rep }));
    } finally {
      setAnalyzingPr(null);
    }
  };

  const handleReplay = () => {
    if (replaying) return;
    setReplaying(true);
    setReplayStatus(null);
    setCompletedMonths([]);
    setReplayLog([]);
    setActiveMonth("2026-06");

    const es = new EventSource(getReplaySSEUrl());

    es.addEventListener("warning", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      setReplayStatus(data.message);
    });

    es.addEventListener("item", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      setActiveMonth((prev) => {
        if (prev && prev !== data.month) {
          setCompletedMonths((c) => (c.includes(prev) ? c : [...c, prev]));
        }
        return data.month;
      });
      if (data.totals) setReplayTotals(data.totals);
      if (data.item_type === "incident" || data.outcome === "rolled_back") {
        setReplayLog((prev) => [
          `[${data.month_label}] ${data.item_type.toUpperCase()} ${data.item_id}: ${data.summary}`,
          ...prev.slice(0, 5),
        ]);
      }
    });

    es.addEventListener("complete", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      if (data.totals) setReplayTotals(data.totals);
      setCompletedMonths(MONTHS.map((m) => m.key));
      setActiveMonth(null);
      setReplaying(false);
      setReplayStatus(
        data.hindsight_ok
          ? "6 months of PayKaro history retained & mental models refreshed."
          : "Replay streamed locally (Hindsight Cloud unreachable — check .env keys)."
      );
      es.close();
      loadData();
    });

    es.onerror = () => {
      setReplaying(false);
      setReplayStatus("Replay connection closed.");
      es.close();
    };
  };

  const memoriesCount = Math.max(stats?.totals?.total ?? 0, replayTotals.memories_retained);
  const observationsCount = Math.max(stats?.totals?.observation ?? 0, replayTotals.observations);
  const incidentsLearned = replayTotals.incidents || (memoriesCount > 0 ? 25 : 0);

  return (
    <div className="min-h-screen bg-[#090d16]">
      <Navbar
        onReset={() => {
          setReports({});
          setReplayTotals({ commits: 0, deploys: 0, incidents: 0, memories_retained: 0, observations: 0, banks: 7 });
          setCompletedMonths([]);
          setReplayLog([]);
          setReplayStatus("Memory banks reset to empty state.");
          loadData();
        }}
      />

      <main className="mx-auto max-w-7xl space-y-8 px-6 py-8">
        {/* Hero Header */}
        <section className="flex flex-col justify-between gap-6 rounded-2xl border border-gray-800 bg-gradient-to-br from-gray-900/90 via-[#0e1526] to-gray-900/60 p-7 md:flex-row md:items-center">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" />
              Hindsight-Powered Pre-Merge SRE Agent
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight text-white md:text-3xl">
              DéjàDeploy — your team never ships the same outage twice
            </h1>
            <p className="mt-2 max-w-2xl text-sm text-gray-400">
              Toggle Memory ON/OFF, replay 6 months of PayKaro incidents &amp; deploys, and compare
              generic static reviews against memory-grounded risk intelligence.
            </p>
          </div>

          <button
            type="button"
            onClick={handleReplay}
            disabled={replaying}
            className="inline-flex shrink-0 items-center gap-2.5 rounded-xl bg-emerald-500 px-5 py-3 text-sm font-semibold text-gray-950 shadow-lg shadow-emerald-500/20 transition hover:bg-emerald-400 disabled:opacity-60"
          >
            <Play className={`h-4 w-4 ${replaying ? "animate-pulse" : ""}`} />
            {replaying ? "Replaying 6 months..." : "Replay 6 months of history"}
          </button>
        </section>

        {/* Degraded Health Banner */}
        {health && (!health.hindsight_reachable || !health.llm_configured) && (
          <div className="flex items-center gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
            <span>
              {!health.hindsight_reachable
                ? "Hindsight Cloud is currently unreachable or unauthorized — analyses will gracefully fall back where needed. Check HINDSIGHT_API_KEY in .env."
                : "LLM API key not configured — deterministic fallback mode active."}
            </span>
          </div>
        )}

        {/* Stats Cards */}
        <section className="grid grid-cols-2 gap-4 md:grid-cols-4">
          {[
            { label: "Memories Stored", value: memoriesCount, icon: Database, color: "text-sky-400" },
            { label: "Observations", value: observationsCount, icon: Brain, color: "text-emerald-400" },
            { label: "Incidents Learned", value: incidentsLearned, icon: Flame, color: "text-rose-400" },
            { label: "Active Banks", value: stats?.banks_count ?? 7, icon: Activity, color: "text-amber-400" },
          ].map((card) => {
            const Icon = card.icon;
            return (
              <div key={card.label} className="rounded-xl border border-gray-800 bg-gray-900/60 p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-gray-400">{card.label}</span>
                  <Icon className={`h-4 w-4 ${card.color}`} />
                </div>
                <div className="mt-2 font-mono text-3xl font-bold text-white">{card.value}</div>
              </div>
            );
          })}
        </section>

        {/* Animated Jun -> Nov Timeline */}
        <section className="rounded-2xl border border-gray-800 bg-gray-900/50 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-white">6-Month History Replay Timeline</h2>
              <p className="text-xs text-gray-400">
                Commits: {replayTotals.commits} • Deploys: {replayTotals.deploys} • Incidents:{" "}
                {replayTotals.incidents}
              </p>
            </div>
            {replayStatus && <span className="text-xs text-emerald-300">{replayStatus}</span>}
          </div>

          <div className="mt-5 grid grid-cols-6 gap-3">
            {MONTHS.map((m) => {
              const isActive = activeMonth === m.key;
              const isDone = completedMonths.includes(m.key);
              return (
                <motion.div
                  key={m.key}
                  animate={{ scale: isActive ? 1.04 : 1 }}
                  className={`rounded-xl border p-3 text-center transition ${
                    isActive
                      ? "border-emerald-400 bg-emerald-500/15 text-emerald-200"
                      : isDone
                      ? "border-emerald-500/30 bg-emerald-500/5 text-emerald-300"
                      : "border-gray-800 bg-[#090d16] text-gray-500"
                  }`}
                >
                  <div className="text-xs font-semibold">{m.label} 2026</div>
                  <div className="mt-1 text-[11px]">
                    {isActive ? "Ingesting..." : isDone ? "Learned ✓" : "Pending"}
                  </div>
                </motion.div>
              );
            })}
          </div>

          {replayLog.length > 0 && (
            <div className="mt-4 space-y-1.5 rounded-xl border border-gray-800 bg-[#090d16] p-3 font-mono text-xs">
              {replayLog.map((line, i) => (
                <div key={i} className="truncate text-gray-300">
                  {line}
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Open Pull Requests */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold text-white">Open Pull Requests (PayKaro)</h2>
            <span className="text-xs text-gray-400">
              Active review mode:{" "}
              <strong className={memoryEnabled ? "text-emerald-400" : "text-gray-300"}>
                Memory {memoryEnabled ? "ON" : "OFF"}
              </strong>
            </span>
          </div>

          {loading ? (
            <div className="grid gap-4 md:grid-cols-2">
              {[1, 2, 3, 4].map((n) => (
                <div key={n} className="h-36 animate-pulse rounded-xl border border-gray-800 bg-gray-900/50" />
              ))}
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {prs.map((pr) => {
                const rep = reports[pr.pr_number];
                return (
                  <div
                    key={pr.pr_number}
                    className="flex flex-col justify-between rounded-xl border border-gray-800 bg-gray-900/60 p-5 transition hover:border-gray-700"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-xs text-gray-400">
                          <GitPullRequest className="h-4 w-4 text-emerald-400" />
                          <span className="font-mono font-semibold text-gray-200">#{pr.pr_number}</span>
                          <span>•</span>
                          <span className="rounded bg-gray-800 px-2 py-0.5 text-sky-300">{pr.service}</span>
                          <span>by @{pr.author}</span>
                        </div>
                        {rep && <RiskBadge level={rep.risk_level} score={rep.risk_score} />}
                      </div>

                      <h3 className="mt-2.5 text-base font-semibold text-white">{pr.title}</h3>
                      {rep && <p className="mt-2 line-clamp-2 text-xs text-gray-300">{rep.summary}</p>}
                    </div>

                    <div className="mt-5 flex items-center justify-between gap-3 border-t border-gray-800/80 pt-4">
                      <button
                        type="button"
                        onClick={() => handleAnalyze(pr.pr_number)}
                        disabled={analyzingPr === pr.pr_number}
                        className="rounded-lg bg-gray-800 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-gray-700 disabled:opacity-50"
                      >
                        {analyzingPr === pr.pr_number
                          ? "Analyzing..."
                          : `Analyze (${memoryEnabled ? "Memory ON" : "Memory OFF"})`}
                      </button>

                      <Link
                        href={`/pr/${pr.pr_number}`}
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-400 hover:text-emerald-300"
                      >
                        Open PR Review
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
