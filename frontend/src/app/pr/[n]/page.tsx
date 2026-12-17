"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertTriangle,
  Brain,
  Clock,
  Columns2,
  GitPullRequest,
  ShieldAlert,
  ThumbsDown,
  ThumbsUp,
  UserCheck,
  Wrench,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { DiffViewer } from "@/components/DiffViewer";
import { useMemoryMode } from "@/components/MemoryContext";
import { MemoryPanelDrawer } from "@/components/MemoryPanelDrawer";
import { Navbar } from "@/components/Navbar";
import { RiskBadge } from "@/components/RiskBadge";
import { analyzePR, fetchPR, submitFeedback } from "@/lib/api";
import type { PRDetailResponse, RiskReport } from "@/lib/types";

function ReportCard({
  title,
  report,
  onOpenWhy,
  onFeedback,
  feedbackStatus,
}: {
  title?: string;
  report: RiskReport;
  onOpenWhy?: () => void;
  onFeedback?: (warningId: string, verdict: "relevant" | "not_relevant", reason: string) => Promise<void>;
  feedbackStatus?: Record<string, string>;
}) {
  const [reasonDrafts, setReasonDrafts] = useState<Record<string, string>>({});
  const [openReasonFor, setOpenReasonFor] = useState<string | null>(null);

  const gaugeColor =
    report.risk_score >= 85
      ? "bg-rose-500"
      : report.risk_score >= 60
      ? "bg-orange-500"
      : report.risk_score >= 30
      ? "bg-amber-500"
      : "bg-emerald-500";

  return (
    <div className="space-y-4 rounded-2xl border border-gray-800 bg-gray-900/70 p-5">
      {title && <div className="text-xs font-semibold uppercase tracking-wider text-gray-400">{title}</div>}

      {report.status === "degraded" && report.degraded_reason && (
        <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
          <span>Degraded mode: {report.degraded_reason}</span>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <RiskBadge level={report.risk_level} score={report.risk_score} />
          <span className="text-xs text-gray-400">
            {report.memory_used ? `${report.memories_consulted} memories consulted` : "Memory OFF baseline"}
          </span>
        </div>

        {onOpenWhy && report.memory_used && (
          <button
            type="button"
            onClick={onOpenWhy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/20"
          >
            <Brain className="h-3.5 w-3.5" />
            Why? ({report.memories_consulted})
          </button>
        )}
      </div>

      {/* Score gauge */}
      <div className="h-2 w-full overflow-hidden rounded-full bg-gray-800">
        <div className={`h-full transition-all duration-500 ${gaugeColor}`} style={{ width: `${report.risk_score}%` }} />
      </div>

      <p className="text-sm leading-relaxed text-gray-200">{report.summary}</p>

      {/* Similar Incidents & Reviewers */}
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-gray-800 bg-[#090d16] p-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-400">
            <ShieldAlert className="h-3.5 w-3.5 text-rose-400" />
            Similar Incidents
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {report.similar_incidents.length === 0 ? (
              <span className="text-xs text-gray-500">None cited</span>
            ) : (
              report.similar_incidents.map((inc) => (
                <Link
                  key={inc}
                  href={`/incidents?q=${inc}`}
                  className="rounded-md border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 font-mono text-xs text-rose-300 hover:bg-rose-500/20"
                >
                  {inc}
                </Link>
              ))
            )}
          </div>
        </div>

        <div className="rounded-xl border border-gray-800 bg-[#090d16] p-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-400">
            <UserCheck className="h-3.5 w-3.5 text-sky-400" />
            Suggested Reviewers
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {report.suggested_reviewers.length === 0 ? (
              <span className="text-xs text-gray-500">None suggested</span>
            ) : (
              report.suggested_reviewers.map((rev) => (
                <span
                  key={rev}
                  className="inline-flex items-center gap-1.5 rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 text-xs text-sky-200"
                >
                  <span className="flex h-4 w-4 items-center justify-center rounded-full bg-sky-500/30 text-[10px] font-bold uppercase">
                    {rev[0]}
                  </span>
                  @{rev}
                </span>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Deploy window advice */}
      <div className="flex items-start gap-2.5 rounded-xl border border-gray-800 bg-[#090d16] p-3 text-xs text-gray-300">
        <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
        <div>
          <span className="font-semibold text-gray-200">Deploy window advice: </span>
          {report.deploy_window_advice}
        </div>
      </div>

      {/* Warnings */}
      <div className="space-y-3">
        <div className="text-xs font-semibold uppercase tracking-wider text-gray-400">
          Warnings ({report.warnings.length})
        </div>
        {report.warnings.length === 0 ? (
          <div className="rounded-xl border border-gray-800 bg-[#090d16] p-4 text-xs text-gray-400">
            No risk warnings raised.
          </div>
        ) : (
          report.warnings.map((w) => {
            const fbNote = feedbackStatus?.[w.id];
            return (
              <div
                key={w.id}
                className={`rounded-xl border p-4 ${
                  w.suppressed
                    ? "border-gray-800 bg-gray-900/30 opacity-75"
                    : "border-gray-800 bg-[#090d16]"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-white">
                    {w.title}
                    {w.suppressed && (
                      <span className="ml-2 rounded bg-gray-800 px-2 py-0.5 text-[10px] text-gray-400">
                        SUPPRESSED BY FEEDBACK
                      </span>
                    )}
                  </span>
                  <span className="rounded bg-gray-800 px-2 py-0.5 text-[10px] font-semibold uppercase text-gray-300">
                    {w.severity}
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-gray-300">{w.detail}</p>

                {w.suggested_fix && (
                  <div className="mt-2.5 flex items-start gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-2.5 text-xs text-emerald-200">
                    <Wrench className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    <span>{w.suggested_fix}</span>
                  </div>
                )}

                {onFeedback && report.analysis_id && (
                  <div className="mt-3 border-t border-gray-800/80 pt-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onFeedback(w.id, "relevant", "Confirmed valid warning")}
                        className="inline-flex items-center gap-1 rounded-md border border-gray-700 px-2.5 py-1 text-[11px] text-gray-300 hover:border-emerald-500/50 hover:text-emerald-300"
                      >
                        <ThumbsUp className="h-3 w-3" /> Relevant
                      </button>
                      <button
                        type="button"
                        onClick={() => setOpenReasonFor(openReasonFor === w.id ? null : w.id)}
                        className="inline-flex items-center gap-1 rounded-md border border-gray-700 px-2.5 py-1 text-[11px] text-gray-300 hover:border-rose-500/50 hover:text-rose-300"
                      >
                        <ThumbsDown className="h-3 w-3" /> Not relevant
                      </button>
                      {fbNote && <span className="text-[11px] text-emerald-400">{fbNote}</span>}
                    </div>

                    {openReasonFor === w.id && (
                      <div className="mt-2 flex gap-2">
                        <input
                          type="text"
                          value={reasonDrafts[w.id] || ""}
                          onChange={(e) => setReasonDrafts((p) => ({ ...p, [w.id]: e.target.value }))}
                          placeholder="Reason (e.g. Safeguard already enabled in this PR)"
                          className="flex-1 rounded-lg border border-gray-700 bg-gray-900 px-3 py-1.5 text-xs text-white focus:border-emerald-500 focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={async () => {
                            await onFeedback(w.id, "not_relevant", reasonDrafts[w.id] || "Marked not relevant");
                            setOpenReasonFor(null);
                          }}
                          className="rounded-lg bg-rose-500/20 px-3 py-1.5 text-xs font-semibold text-rose-200 hover:bg-rose-500/30"
                        >
                          Submit
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}

export default function PRReviewPage() {
  const params = useParams();
  const prNumber = Number(params.n);
  const { memoryEnabled } = useMemoryMode();

  const [detail, setDetail] = useState<PRDetailResponse | null>(null);
  const [report, setReport] = useState<RiskReport | null>(null);
  const [compareMode, setCompareMode] = useState(false);
  const [compareOff, setCompareOff] = useState<RiskReport | null>(null);
  const [compareOn, setCompareOn] = useState<RiskReport | null>(null);
  const [whyOpen, setWhyOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [feedbackStatus, setFeedbackStatus] = useState<Record<string, string>>({});

  const loadPR = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchPR(prNumber);
      setDetail(data);
      setCompareOff(data.latest_analysis_off);
      setCompareOn(data.latest_analysis_on);
      setReport(memoryEnabled ? data.latest_analysis_on : data.latest_analysis_off);
    } finally {
      setLoading(false);
    }
  }, [prNumber, memoryEnabled]);

  useEffect(() => {
    loadPR();
  }, [loadPR]);

  const handleAnalyze = async () => {
    setAnalyzing(true);
    setCompareMode(false);
    try {
      const rep = await analyzePR(prNumber, memoryEnabled);
      setReport(rep);
      if (memoryEnabled) setCompareOn(rep);
      else setCompareOff(rep);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleCompare = async () => {
    setAnalyzing(true);
    setCompareMode(true);
    try {
      const [offRep, onRep] = await Promise.all([analyzePR(prNumber, false), analyzePR(prNumber, true)]);
      setCompareOff(offRep);
      setCompareOn(onRep);
      setReport(onRep);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleFeedback = async (warningId: string, verdict: "relevant" | "not_relevant", reason: string) => {
    if (!report?.analysis_id) return;
    await submitFeedback(report.analysis_id, {
      warning_id: warningId,
      verdict,
      reason,
      reviewer: "ravi.k",
    });
    setFeedbackStatus((prev) => ({
      ...prev,
      [warningId]: `Saved '${verdict}' to Hindsight — re-analyze to see learned behavior`,
    }));
  };

  return (
    <div className="min-h-screen bg-[#090d16]">
      <Navbar />
      <main className="mx-auto max-w-7xl space-y-6 px-6 py-8">
        {loading || !detail ? (
          <div className="h-64 animate-pulse rounded-2xl border border-gray-800 bg-gray-900/50" />
        ) : (
          <>
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-gray-800 bg-gray-900/60 p-6">
              <div>
                <div className="flex items-center gap-2 text-xs text-gray-400">
                  <GitPullRequest className="h-4 w-4 text-emerald-400" />
                  <span className="font-mono font-semibold text-white">PR #{detail.pr.pr_number}</span>
                  <span>•</span>
                  <Link href={`/services/${detail.pr.service}`} className="text-sky-300 hover:underline">
                    {detail.pr.service}
                  </Link>
                  <span>•</span>
                  <span>@{detail.pr.author}</span>
                </div>
                <h1 className="mt-2 text-xl font-bold text-white">{detail.pr.title}</h1>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={handleAnalyze}
                  disabled={analyzing}
                  className="rounded-xl bg-emerald-500 px-4 py-2 text-xs font-semibold text-gray-950 hover:bg-emerald-400 disabled:opacity-50"
                >
                  {analyzing ? "Analyzing..." : `Analyze (Memory ${memoryEnabled ? "ON" : "OFF"})`}
                </button>
                <button
                  type="button"
                  onClick={handleCompare}
                  disabled={analyzing}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-gray-700 bg-gray-800 px-4 py-2 text-xs font-semibold text-white hover:bg-gray-700 disabled:opacity-50"
                >
                  <Columns2 className="h-3.5 w-3.5" />
                  Compare OFF vs ON
                </button>
              </div>
            </div>

            {compareMode && compareOff && compareOn ? (
              <div className="grid gap-6 lg:grid-cols-2">
                <ReportCard title="Memory OFF (Generic Baseline)" report={compareOff} />
                <ReportCard
                  title="Memory ON (Hindsight Learned)"
                  report={compareOn}
                  onOpenWhy={() => setWhyOpen(true)}
                  onFeedback={handleFeedback}
                  feedbackStatus={feedbackStatus}
                />
              </div>
            ) : (
              <div className="grid gap-6 lg:grid-cols-12">
                <div className="lg:col-span-6">
                  <DiffViewer
                    diff={detail.pr.unified_diff}
                    configKeys={detail.parsed_diff.config_keys_changed}
                  />
                </div>
                <div className="lg:col-span-6">
                  {report ? (
                    <ReportCard
                      report={report}
                      onOpenWhy={() => setWhyOpen(true)}
                      onFeedback={handleFeedback}
                      feedbackStatus={feedbackStatus}
                    />
                  ) : (
                    <div className="rounded-2xl border border-dashed border-gray-800 bg-gray-900/30 p-10 text-center">
                      <Brain className="mx-auto h-8 w-8 text-gray-600" />
                      <p className="mt-3 text-sm text-gray-300">
                        Click <strong>Analyze</strong> to run DéjàDeploy with Memory{" "}
                        {memoryEnabled ? "ON" : "OFF"}, or click <strong>Compare OFF vs ON</strong>.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </main>

      <MemoryPanelDrawer
        open={whyOpen}
        onClose={() => setWhyOpen(false)}
        report={report}
        configKeys={detail?.parsed_diff.config_keys_changed || []}
      />
    </div>
  );
}
