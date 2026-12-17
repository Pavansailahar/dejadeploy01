"use client";

import { ArrowRight, Brain, Database, FileWarning, GitCommit, X } from "lucide-react";
import type { RecalledMemoryItem, RiskReport } from "@/lib/types";

const TYPE_BADGES: Record<string, string> = {
  world: "border-sky-500/30 bg-sky-500/10 text-sky-300",
  experience: "border-purple-500/30 bg-purple-500/10 text-purple-300",
  observation: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  mental_model: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
};

export function MemoryPanelDrawer({
  open,
  onClose,
  report,
  configKeys,
}: {
  open: boolean;
  onClose: () => void;
  report: RiskReport | null;
  configKeys: string[];
}) {
  if (!open || !report) return null;

  const grouped = report.recalled_memories.reduce<Record<string, RecalledMemoryItem[]>>((acc, item) => {
    const k = item.query || "General recall";
    acc[k] = acc[k] || [];
    acc[k].push(item);
    return acc;
  }, {});

  const primaryInc = report.similar_incidents[0] || "Past Incident";
  const primaryKey = configKeys[0] || "config change";

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-2xl flex-col border-l border-gray-800 bg-[#0c1220] shadow-2xl">
        <div className="flex items-center justify-between border-b border-gray-800 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Brain className="h-5 w-5 text-emerald-400" />
            <div>
              <h2 className="text-base font-semibold text-white">Why? — Hindsight Memory Panel</h2>
              <p className="text-xs text-gray-400">
                {report.memories_consulted} recalled memories across service, org &amp; feedback banks
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-gray-400 hover:bg-gray-800 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {/* Evidence chain graphic */}
          <div className="rounded-xl border border-gray-800 bg-gray-900/70 p-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-gray-400">
              Causal Evidence Chain
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 font-mono text-rose-300">
                <FileWarning className="h-3.5 w-3.5" />
                {primaryInc}
              </span>
              <ArrowRight className="h-3.5 w-3.5 text-gray-600" />
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/30 bg-amber-500/10 px-2.5 py-1.5 font-mono text-amber-300">
                <GitCommit className="h-3.5 w-3.5" />
                {primaryKey}
              </span>
              <ArrowRight className="h-3.5 w-3.5 text-gray-600" />
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1.5 font-mono text-emerald-300">
                PR #{report.pr_number} ({report.service})
              </span>
            </div>
          </div>

          {report.reflect_summary && (
            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
              <div className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
                Hindsight Reflect Synthesis
              </div>
              <p className="mt-2 text-sm leading-relaxed text-gray-200">{report.reflect_summary}</p>
            </div>
          )}

          {Object.keys(grouped).length === 0 ? (
            <div className="rounded-xl border border-gray-800 bg-gray-900/40 p-6 text-center text-sm text-gray-400">
              No Hindsight memories were recalled for this run (either Memory is OFF or the bank is empty).
            </div>
          ) : (
            <div className="space-y-4">
              {Object.entries(grouped).map(([query, items]) => (
                <div key={query} className="rounded-xl border border-gray-800 bg-gray-900/60 p-4">
                  <div className="flex items-center gap-2 text-xs font-medium text-gray-400">
                    <Database className="h-3.5 w-3.5 text-sky-400" />
                    <span>Query: &ldquo;{query}&rdquo;</span>
                  </div>
                  <div className="mt-3 space-y-2.5">
                    {items.map((m, idx) => (
                      <div key={idx} className="rounded-lg border border-gray-800/80 bg-[#090d16] p-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                              TYPE_BADGES[m.memory_type] || TYPE_BADGES.world
                            }`}
                          >
                            {m.memory_type}
                          </span>
                          {m.source_id && (
                            <span className="rounded bg-gray-800 px-2 py-0.5 font-mono text-[11px] text-gray-200">
                              {m.source_id}
                            </span>
                          )}
                          <span className="text-[11px] text-gray-500">{m.bank_id}</span>
                        </div>
                        <p className="mt-2 text-xs leading-relaxed text-gray-200">{m.text}</p>
                        {m.chunk_text && (
                          <p className="mt-1.5 border-l-2 border-gray-700 pl-2 text-[11px] text-gray-400">
                            {m.chunk_text}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
