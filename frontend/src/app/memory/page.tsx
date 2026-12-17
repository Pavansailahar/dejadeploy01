"use client";

import { Database, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { fetchMemories } from "@/lib/api";

export default function MemoryExplorerPage() {
  const [bank, setBank] = useState("");
  const [memType, setMemType] = useState("");
  const [query, setQuery] = useState("");
  const [banks, setBanks] = useState<string[]>([]);
  const [items, setItems] = useState<Record<string, unknown>[]>([]);
  const [status, setStatus] = useState("ok");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchMemories({ bank, type: memType, q: query });
      setBanks(res.banks || []);
      setItems(res.items || []);
      setStatus(res.status || "ok");
    } finally {
      setLoading(false);
    }
  }, [bank, memType, query]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="min-h-screen bg-[#090d16]">
      <Navbar onReset={load} />
      <main className="mx-auto max-w-7xl space-y-6 px-6 py-8">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
            <Database className="h-6 w-6 text-sky-400" />
            Hindsight Memory Explorer
          </h1>
          <p className="mt-1 text-sm text-gray-400">
            Inspect world facts, agent experience, and consolidated observations stored across banks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-gray-800 bg-gray-900/60 p-4">
          <select
            value={bank}
            onChange={(e) => setBank(e.target.value)}
            className="rounded-xl border border-gray-700 bg-[#090d16] px-3 py-2 text-xs text-white"
          >
            <option value="">All Banks</option>
            {banks.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>

          <select
            value={memType}
            onChange={(e) => setMemType(e.target.value)}
            className="rounded-xl border border-gray-700 bg-[#090d16] px-3 py-2 text-xs text-white"
          >
            <option value="">All Types</option>
            <option value="world">world</option>
            <option value="experience">experience</option>
            <option value="observation">observation</option>
          </select>

          <div className="relative flex-1 min-w-[220px]">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-gray-500" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter memories (e.g. DB_POOL_MAX, INC-2041, ravi.k)..."
              className="w-full rounded-xl border border-gray-700 bg-[#090d16] py-2 pl-9 pr-3 text-xs text-white focus:border-emerald-500 focus:outline-none"
            />
          </div>

          <button
            type="button"
            onClick={load}
            className="rounded-xl bg-gray-800 px-4 py-2 text-xs font-semibold text-white hover:bg-gray-700"
          >
            Search
          </button>
        </div>

        {status === "degraded" && (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200">
            Hindsight Cloud returned an error or is unreachable. Verify HINDSIGHT_API_KEY in .env and replay history.
          </div>
        )}

        {loading ? (
          <div className="h-40 animate-pulse rounded-2xl border border-gray-800 bg-gray-900/40" />
        ) : items.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-gray-800 bg-gray-900/30 p-10 text-center text-sm text-gray-400">
            No memories found matching the current filters. Run &ldquo;Replay 6 months of history&rdquo; on the Dashboard.
          </div>
        ) : (
          <div className="space-y-3">
            {items.map((item, idx) => (
              <div key={String(item.id || idx)} className="rounded-xl border border-gray-800 bg-gray-900/60 p-4">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase text-sky-300">
                    {String(item.type || "world")}
                  </span>
                  <span className="rounded bg-gray-800 px-2 py-0.5 font-mono text-[11px] text-gray-300">
                    {String(item.bank_id || "")}
                  </span>
                  {item.document_id ? (
                    <span className="rounded bg-rose-500/10 px-2 py-0.5 font-mono text-[11px] text-rose-300">
                      {String(item.document_id)}
                    </span>
                  ) : null}
                </div>
                <p className="mt-2 text-xs leading-relaxed text-gray-200">{String(item.text || "")}</p>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
