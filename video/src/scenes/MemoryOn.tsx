import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { Background, C, Captions, Code, MONO, SANS, SceneFade, SourceTag, alpha, useEnter, window01 } from "../ui";
import { ReportCard } from "../ReportCard";
import { captionItems, type SceneProps } from "../timeline";

// 0:28–0:44 — same PR with Memory ON. Side facts come straight from data/paykaro
// (incidents.json and deploys.json).

const Side: React.FC<{ o: number; title: string; children: React.ReactNode }> = ({ o, title, children }) => (
  <div
    style={{
      position: "absolute",
      inset: 0,
      opacity: o,
      transform: `translateX(${(1 - o) * -24}px)`,
      display: "flex",
      flexDirection: "column",
      justifyContent: "center",
      gap: 18,
      fontFamily: SANS,
    }}
  >
    <div style={{ fontSize: 20, fontWeight: 700, letterSpacing: 2, textTransform: "uppercase", color: C.g400 }}>{title}</div>
    {children}
  </div>
);

const IncCard: React.FC<{ id: string; date: string; dur: string; impact: string; cause: React.ReactNode }> = ({ id, date, dur, impact, cause }) => (
  <div style={{ borderRadius: 16, border: `1px solid ${alpha(C.rose, 0.3)}`, background: alpha(C.rose, 0.06), padding: 20 }}>
    <div style={{ display: "flex", alignItems: "center", gap: 12, fontSize: 22 }}>
      <span style={{ fontFamily: MONO, fontWeight: 700, color: C.rose300 }}>{id}</span>
      <span style={{ color: C.g400 }}>SEV1 · {date} · {dur}</span>
    </div>
    <div style={{ marginTop: 8, fontSize: 22, color: C.g200, lineHeight: 1.4 }}>{impact}</div>
    <div style={{ marginTop: 6, fontSize: 20, color: C.g400, lineHeight: 1.4 }}>{cause}</div>
  </div>
);

const LogLine: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div
    style={{
      fontFamily: MONO,
      fontSize: 16.5,
      color: C.amber300,
      padding: "10px 14px",
      borderRadius: 10,
      background: C.bg,
      border: `1px solid ${C.border}`,
      whiteSpace: "nowrap",
    }}
  >
    {children}
  </div>
);

export const MemoryOnScene: React.FC<SceneProps> = ({ duration, lines }) => {
  const frame = useCurrentFrame();
  const PH = {
    incidents: [lines.n2.start, lines.n3.start],
    fix: [lines.n3.start, lines.n4.start],
    reviewer: [lines.n4.start, lines.n5.start],
    deploy: [lines.n5.start, duration],
  };
  const on = useEnter(6);
  const reveal = [useEnter(10), useEnter(16), useEnter(22), useEnter(28), useEnter(34), 1];
  const offO = interpolate(frame, [0, 10, PH.incidents[0] - 10, PH.incidents[0]], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const hl = {
    incidents: window01(frame, PH.incidents[0], PH.incidents[1]),
    fix: window01(frame, PH.fix[0], PH.fix[1]),
    reviewer: window01(frame, PH.reviewer[0], PH.reviewer[1]),
    deploy: window01(frame, PH.deploy[0], PH.deploy[1] + 20),
  };

  return (
    <SceneFade duration={duration}>
      <Background />
      {/* Left column: contrast with OFF, then supporting facts per highlight. */}
      <div style={{ position: "absolute", left: 90, top: 80, width: 700, height: 780 }}>
        <div
          style={{
            position: "absolute",
            inset: 0,
            display: "flex",
            alignItems: "center",
            opacity: offO * 0.85,
          }}
        >
          <div style={{ transform: "scale(0.59)", transformOrigin: "left center" }}>
            <ReportCard variant="off" width={1180} />
          </div>
        </div>

        <Side o={hl.incidents} title="Recalled from incident memory">
          <IncCard
            id="INC-2041"
            date="Oct 20"
            dur="47 min"
            impact="Diwali sale: ~1.2 lakh failed UPI transactions"
            cause={<>DB_POOL_MAX 80 → 150 without matching PgBouncer max_client_conn</>}
          />
          <IncCard
            id="INC-1987"
            date="Aug 15"
            dur="31 min"
            impact="Independence Day sale: 38,400 UPI requests failed"
            cause={<>DB_POOL_MAX 50 → 100 without raising PgBouncer max_client_conn</>}
          />
        </Side>

        <Side o={hl.fix} title="How INC-2041 was resolved">
          <div
            style={{
              borderRadius: 16,
              border: `1px solid ${alpha(C.emerald, 0.3)}`,
              background: alpha(C.emerald, 0.06),
              padding: 24,
              fontSize: 25,
              lineHeight: 1.5,
              color: C.g200,
            }}
          >
            Reverted <Code>DB_POOL_MAX</Code> to 80 and paired future increases with PgBouncer{" "}
            <Code color={C.emerald300}>max_client_conn=450</Code> plus connection budget validation in staging.
          </div>
        </Side>

        <Side o={hl.reviewer} title="Who fixed it before">
          {[
            ["INC-1987", "Aug 15"],
            ["INC-2041", "Oct 20"],
          ].map(([id, d]) => (
            <div
              key={id}
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                borderRadius: 16,
                border: `1px solid ${C.border}`,
                background: C.card,
                padding: "18px 24px",
                fontSize: 25,
              }}
            >
              <span>
                <span style={{ fontFamily: MONO, color: C.rose300, fontWeight: 700 }}>{id}</span>
                <span style={{ color: C.g400 }}> · {d}</span>
              </span>
              <span style={{ color: C.g400 }}>
                resolved by <span style={{ color: C.sky200, fontWeight: 700 }}>@ravi.k</span>
              </span>
            </div>
          ))}
        </Side>

        <Side o={hl.deploy} title="From deploy history">
          <LogLine>[Oct 2026] DEPLOY DEP-1018: payments-service Friday 18:00 -&gt; rolled_back</LogLine>
          <LogLine>[Nov 2026] DEPLOY DEP-1021: payments-service Friday 19:00 -&gt; rolled_back</LogLine>
          <LogLine>[Nov 2026] DEPLOY DEP-1024: payments-service Friday 18:00 -&gt; rolled_back</LogLine>
          <div style={{ fontSize: 24, color: C.g300, marginTop: 6 }}>
            PR #412 was opened <span style={{ color: C.amber300, fontWeight: 700 }}>Friday 18:30 IST</span>.
          </div>
        </Side>
      </div>

      {/* Right column: Memory ON report card. */}
      <div
        style={{
          position: "absolute",
          right: 90,
          top: 40,
          height: 840,
          display: "flex",
          alignItems: "center",
          opacity: on,
          transform: `translateX(${(1 - on) * 40}px)`,
        }}
      >
        <ReportCard variant="on" width={980} reveal={reveal} hl={hl} />
      </div>

      <SourceTag kind="illustration" />
      <Captions end={duration} items={captionItems(lines)} />
    </SceneFade>
  );
};
