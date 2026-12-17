import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { Play } from "lucide-react";
import { Background, C, Captions, MONO, SANS, SceneFade, SourceTag, alpha, useEnter } from "../ui";
import { captionItems, type SceneProps } from "../timeline";

// 0:18–0:28 — 6-month replay, mirroring the dashboard timeline (frontend/src/app/page.tsx).
// Totals are the dataset sizes in data/paykaro (300 commits, 180 deploys, 25 incidents).
// Log lines use the dashboard's real format: [<month_label>] <TYPE> <id>: <summary>.
const MONTHS = ["Jun", "Jul", "Aug", "Sep", "Oct", "Nov"];
// Log entries are placed at fractions (0..1) of the replay run.
const LOG: { f: number; line: string; hot?: boolean }[] = [
  { f: 0.07, line: "[Jun 2026] INCIDENT INC-1912: Month-end UPI autopay slowdown after DB_POOL_MAX bump" },
  { f: 0.22, line: "[Jul 2026] DEPLOY DEP-1006: payments-service Friday 18:00 -> rolled_back" },
  { f: 0.4, line: "[Aug 2026] INCIDENT INC-1987: UPI collect failures during Independence Day flash sale due to DB connection exhaustion", hot: true },
  { f: 0.58, line: "[Sep 2026] INCIDENT INC-2028: Internal mTLS certificate expiry broke payments->ledger webhook verification" },
  { f: 0.73, line: "[Oct 2026] INCIDENT INC-2041: Diwali sale UPI outage after DB_POOL_MAX bumped without PgBouncer tuning", hot: true },
  { f: 0.92, line: "[Nov 2026] DEPLOY DEP-1024: payments-service Friday 18:00 -> rolled_back" },
];

const Pill: React.FC<{ on: number }> = ({ on }) => (
  <div
    style={{
      display: "flex",
      alignItems: "center",
      gap: 12,
      padding: "10px 22px",
      borderRadius: 999,
      fontFamily: SANS,
      fontSize: 24,
      fontWeight: 700,
      border: `1.5px solid ${on > 0.5 ? alpha(C.emerald, 0.5) : C.border2}`,
      background: on > 0.5 ? alpha(C.emerald, 0.15) : "rgba(31,41,55,0.8)",
      color: on > 0.5 ? C.emerald300 : C.g400,
      boxShadow: on > 0.5 ? `0 0 26px -4px ${alpha(C.emerald, 0.5)}` : "none",
      transform: `scale(${1 + 0.08 * Math.sin(Math.PI * on)})`,
    }}
  >
    <span style={{ width: 12, height: 12, borderRadius: 12, background: on > 0.5 ? C.emerald400 : C.g500 }} />
    Memory {on > 0.5 ? "ON" : "OFF"}
  </div>
);

export const ReplayScene: React.FC<SceneProps> = ({ duration, lines }) => {
  const frame = useCurrentFrame();
  const enter = useEnter(0);
  const t = lines.r1.start + 12; // "…turn Memory ON."
  const START = lines.r2.start - 6; // replay click as "Then replay…" begins
  const END = lines.r2.start + lines.r2.dur - 20;
  const PER = (END - START) / 6;
  const toggle = interpolate(frame, [t, t + 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const press = interpolate(frame, [START - 6, START, START + 6], [1, 0.94, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const p = interpolate(frame, [START, END], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const done = frame >= END;
  const count = (n: number) => Math.round(n * p);
  const activeIdx = done || frame < START ? -1 : Math.min(5, Math.floor((frame - START) / PER));

  const stats = [
    { label: "Commits", v: count(300) },
    { label: "Deploys", v: count(180) },
    { label: "Incidents", v: count(25) },
    { label: "Memory banks", v: 7 },
  ];
  const logAt = (l: { f: number }) => START + l.f * (END - START);
  const visibleLog = LOG.filter((l) => frame >= logAt(l)).reverse().slice(0, 5);

  return (
    <SceneFade duration={duration}>
      <Background />
      <div style={{ position: "absolute", top: 34, right: 40 }}>
        <Pill on={toggle} />
      </div>
      <div
        style={{
          position: "absolute",
          left: 160,
          right: 160,
          top: 120,
          opacity: enter,
          fontFamily: SANS,
          display: "flex",
          flexDirection: "column",
          gap: 26,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div>
            <div style={{ fontSize: 34, fontWeight: 700, color: C.white }}>6-Month History Replay Timeline</div>
            <div style={{ fontSize: 22, color: C.g400, marginTop: 6 }}>PayKaro · Jun → Nov 2026</div>
          </div>
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 12,
              padding: "16px 28px",
              borderRadius: 16,
              background: C.emerald,
              color: "#030712",
              fontSize: 24,
              fontWeight: 700,
              transform: `scale(${press})`,
              opacity: frame >= START && !done ? 0.7 : 1,
              boxShadow: `0 12px 40px -10px ${alpha(C.emerald, 0.6)}`,
            }}
          >
            <Play size={24} fill="#030712" />
            {frame >= START && !done ? "Replaying 6 months..." : "Replay 6 months of history"}
          </div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 16 }}>
          {MONTHS.map((m, i) => {
            const isActive = i === activeIdx;
            const isDone = done || (activeIdx > i && frame >= START);
            const col = isActive ? C.emerald300 : isDone ? C.emerald300 : C.g500;
            return (
              <div
                key={m}
                style={{
                  borderRadius: 16,
                  padding: "18px 10px",
                  textAlign: "center",
                  border: `1.5px solid ${isActive ? C.emerald400 : isDone ? alpha(C.emerald, 0.3) : C.border}`,
                  background: isActive ? alpha(C.emerald, 0.15) : isDone ? alpha(C.emerald, 0.05) : C.bg,
                  color: col,
                  transform: `scale(${isActive ? 1.04 : 1})`,
                }}
              >
                <div style={{ fontSize: 24, fontWeight: 700 }}>{m} 2026</div>
                <div style={{ fontSize: 19, marginTop: 6 }}>{isActive ? "Ingesting..." : isDone ? "Learned ✓" : "Pending"}</div>
              </div>
            );
          })}
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16 }}>
          {stats.map((s) => (
            <div key={s.label} style={{ borderRadius: 16, border: `1px solid ${C.border}`, background: C.card, padding: "16px 22px" }}>
              <div style={{ fontSize: 20, color: C.g400 }}>{s.label}</div>
              <div style={{ fontFamily: MONO, fontSize: 46, fontWeight: 700, color: C.white, marginTop: 4 }}>{s.v}</div>
            </div>
          ))}
        </div>

        <div
          style={{
            height: 236,
            borderRadius: 16,
            border: `1px solid ${C.border}`,
            background: C.bg,
            padding: "16px 22px",
            fontFamily: MONO,
            fontSize: 20,
            display: "flex",
            flexDirection: "column",
            gap: 10,
            overflow: "hidden",
          }}
        >
          {visibleLog.map((l) => {
            const a = interpolate(frame, [logAt(l), logAt(l) + 8], [0, 1], { extrapolateRight: "clamp" });
            return (
              <div
                key={l.line}
                style={{
                  opacity: a,
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  color: l.hot ? C.rose300 : C.g300,
                  fontWeight: l.hot ? 700 : 400,
                }}
              >
                {l.line}
              </div>
            );
          })}
        </div>
      </div>
      <SourceTag kind="illustration" />
      <Captions end={duration} items={captionItems(lines)} />
    </SceneFade>
  );
};
