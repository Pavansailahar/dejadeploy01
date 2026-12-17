"use client";

import { Flame, Plus, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { fetchIncidents, submitIncident } from "@/lib/api";
import type { IncidentItem } from "@/lib/types";

const SAMPLE_POSTMORTEM = `# INC-2145: Redis eviction storm on auth-service after TTL misconfiguration

- **Severity:** SEV1
- **Service:** \`auth-service\`
- **Resolved By:** \`@priya.r\`

## Impact
32,000 user login OTP tokens expired prematurely for 18 minutes.

## Root Cause
Lowered REDIS_MAXCONN and changed OTP_RATE_LIMIT window without adjusting maxmemory policy.

## Resolution
Restored REDIS_MAXCONN=200 and switched eviction policy to volatile-ttl.`;

export default function IncidentsPage() {
  const [incidents, setIncidents] = useState<IncidentItem[]>([]);
  const [markdown, setMarkdown] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [extractedResult, setExtractedResult] = useState<{
    incident: IncidentItem;
    extracted_facts: string;
    retained_to_hindsight: boolean;
  } | null>(null);
  const [selected, setSelected] = useState<IncidentItem | null>(null);

  const load = async () => {
    const data = await fetchIncidents().catch(() => []);
    setIncidents(data);
  };

  useEffect(() => {
    load();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!markdown.trim()) return;
    setSubmitting(true);
    try {
      const res = await submitIncident(markdown);
      setExtractedResult(res);
      setMarkdown("");
      await load();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#090d16]">
      <Navbar />
      <main className="mx-auto max-w-7xl space-y-8 px-6 py-8">
        <div>
          <h1 className="text-2xl font-bold text-white">Incidents &amp; Incident Scribe</h1>
          <p className="mt-1 text-sm text-gray-400">
            Paste a Markdown postmortem to extract structured facts and retain them directly into Hindsight.
          </p>
        </div>

        <section className="grid gap-6 lg:grid-cols-12">
          <form
            onSubmit={handleSubmit}
            className="space-y-4 rounded-2xl border border-gray-800 bg-gray-900/60 p-6 lg:col-span-6"
          >
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
                <Plus className="h-4 w-4 text-emerald-400" />
                Add Postmortem (Incident Scribe)
              </h2>
              <button
                type="button"
                onClick={() => setMarkdown(SAMPLE_POSTMORTEM)}
                className="text-xs text-sky-400 hover:underline"
              >
                Load sample postmortem
              </button>
            </div>
            <textarea
              rows={9}
              value={markdown}
              onChange={(e) => setMarkdown(e.target.value)}
              placeholder="# INC-xxxx: Title&#10;Paste incident postmortem markdown..."
              className="w-full rounded-xl border border-gray-800 bg-[#090d16] p-3 font-mono text-xs text-gray-100 focus:border-emerald-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={submitting || !markdown.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-gray-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {submitting ? "Extracting & Retaining..." : "Extract Facts & Retain to Hindsight"}
            </button>
          </form>

          <div className="rounded-2xl border border-gray-800 bg-gray-900/60 p-6 lg:col-span-6">
            <h2 className="text-sm font-semibold text-white">Extracted Facts Preview</h2>
            {extractedResult ? (
              <div className="mt-4 space-y-3 text-xs">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-rose-500/15 px-2 py-0.5 font-mono text-rose-300">
                    {extractedResult.incident.incident_id}
                  </span>
                  <span className="rounded bg-sky-500/15 px-2 py-0.5 text-sky-300">
                    {extractedResult.incident.service}
                  </span>
                  <span className="text-emerald-400">
                    {extractedResult.retained_to_hindsight
                      ? "Retained to Hindsight ✓"
                      : "Stored locally (Hindsight offline)"}
                  </span>
                </div>
                <pre className="max-h-60 overflow-auto whitespace-pre-wrap rounded-xl border border-gray-800 bg-[#090d16] p-3 text-gray-300">
                  {extractedResult.extracted_facts}
                </pre>
              </div>
            ) : (
              <p className="mt-4 text-xs text-gray-500">
                Submit a postmortem on the left to inspect the facts extracted by Incident Scribe.
              </p>
            )}
          </div>
        </section>

        <section className="overflow-hidden rounded-2xl border border-gray-800 bg-gray-900/60">
          <div className="border-b border-gray-800 px-6 py-4">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-white">
              <Flame className="h-4 w-4 text-rose-400" />
              Historical Incidents ({incidents.length})
            </h2>
          </div>
          <div className="divide-y divide-gray-800/80">
            {incidents.map((inc) => {
              const expanded = selected?.incident_id === inc.incident_id;
              return (
                <div key={inc.incident_id} className="p-4 hover:bg-gray-900/80">
                  <button
                    type="button"
                    onClick={() => setSelected(expanded ? null : inc)}
                    className="flex w-full flex-wrap items-center justify-between gap-3 text-left"
                  >
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span className="font-mono text-xs font-semibold text-rose-300">{inc.incident_id}</span>
                      <span className="rounded bg-gray-800 px-2 py-0.5 text-[11px] text-amber-300">
                        {inc.severity}
                      </span>
                      <span className="rounded bg-sky-500/10 px-2 py-0.5 text-[11px] text-sky-300">
                        {inc.service}
                      </span>
                      <span className="text-sm font-medium text-white">{inc.title}</span>
                    </div>
                    <span className="text-xs text-gray-400">
                      @{inc.resolved_by} • {inc.duration_min}m
                    </span>
                  </button>
                  {expanded && (
                    <div className="mt-3 space-y-2 rounded-xl border border-gray-800 bg-[#090d16] p-4 text-xs text-gray-300">
                      <div>
                        <strong className="text-gray-200">Root Cause:</strong> {inc.root_cause_summary}
                      </div>
                      <div>
                        <strong className="text-gray-200">Resolution:</strong> {inc.resolution}
                      </div>
                      {inc.error_logs?.length > 0 && (
                        <pre className="overflow-x-auto rounded bg-black/50 p-2 font-mono text-[11px] text-rose-300">
                          {inc.error_logs.join("\n")}
                        </pre>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      </main>
    </div>
  );
}
