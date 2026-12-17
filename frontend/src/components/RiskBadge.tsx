import type { RiskLevel } from "@/lib/types";

const LEVEL_STYLES: Record<RiskLevel, string> = {
  LOW: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
  MEDIUM: "border-amber-500/30 bg-amber-500/10 text-amber-400",
  HIGH: "border-orange-500/40 bg-orange-500/15 text-orange-400",
  CRITICAL: "border-rose-500/50 bg-rose-500/15 text-rose-400",
};

export function RiskBadge({ level, score }: { level: RiskLevel; score?: number }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${LEVEL_STYLES[level]}`}
    >
      {level}
      {typeof score === "number" && <span className="font-mono opacity-80">({score}/100)</span>}
    </span>
  );
}
