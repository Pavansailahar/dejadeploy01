import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { ArrowRight, Brain, FileWarning, GitCommit, X } from "lucide-react";
import { Background, C, Captions, MONO, SANS, SceneFade, SourceTag, alpha, useEnter } from "../ui";
import { ReportCard } from "../ReportCard";
import { captionItems, type SceneProps } from "../timeline";

// 0:44–0:52 — "Why?" drawer, mirroring frontend/src/components/MemoryPanelDrawer.tsx.
// Memory item text is each incident's root_cause_summary from data/paykaro/incidents.json;
// bank id follows the <org>-svc-<service> naming in backend/app/memory/banks.py.
const TYPE = {
  world: C.sky300,
  observation: C.amber300,
  experience: C.purple300,
};

const Chain: React.FC<{ o: number; col: string; icon?: React.ReactNode; children: React.ReactNode }> = ({ o, col, icon, children }) => (
  <span
    style={{
      opacity: o,
      transform: `translateY(${(1 - o) * 10}px)`,
      display: "inline-flex",
      alignItems: "center",
      gap: 10,
      padding: "10px 16px",
      borderRadius: 12,
      border: `1px solid ${alpha(col, 0.35)}`,
      background: alpha(col, 0.1),
      color: col,
      fontFamily: MONO,
      fontSize: 22,
      fontWeight: 600,
    }}
  >
    {icon}
    {children}
  </span>
);

const Mem: React.FC<{ o: number; id: string; text: string }> = ({ o, id, text }) => (
  <div
    style={{
      opacity: o,
      transform: `translateY(${(1 - o) * 14}px)`,
      borderRadius: 14,
      border: `1px solid ${C.border}`,
      background: C.bg,
      padding: 18,
    }}
  >
    <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
      <span
        style={{
          padding: "3px 12px",
          borderRadius: 999,
          border: `1px solid ${alpha(TYPE.world, 0.35)}`,
          background: alpha(TYPE.world, 0.1),
          color: TYPE.world,
          fontSize: 16,
          fontWeight: 700,
          letterSpacing: 1,
          textTransform: "uppercase",
        }}
      >
        world
      </span>
      <span style={{ fontFamily: MONO, fontSize: 19, color: C.g200, background: "#1f2937", padding: "2px 10px", borderRadius: 6 }}>{id}</span>
      <span style={{ fontSize: 18, color: C.g500 }}>paykaro-svc-payments-service</span>
    </div>
    <p style={{ margin: "12px 0 0", fontSize: 21, lineHeight: 1.45, color: C.g200 }}>{text}</p>
  </div>
);

export const WhyScene: React.FC<SceneProps> = ({ duration, lines }) => {
  const frame = useCurrentFrame();
  const drawer = useEnter(6, 22);
  const dim = interpolate(frame, [0, 14], [0, 1], { extrapolateRight: "clamp" });
  const c1 = useEnter(26);
  const c2 = useEnter(40);
  const c3 = useEnter(54);
  const m1 = useEnter(Math.min(90, lines.w2.start - 20));
  const m2 = useEnter(Math.min(104, lines.w2.start - 6));
  const legend = useEnter(lines.w2.start + 20);

  return (
    <SceneFade duration={duration}>
      <Background />
      {/* Memory ON card behind the drawer, as on the PR page. */}
      <div style={{ position: "absolute", left: 90, top: 40, height: 840, display: "flex", alignItems: "center", filter: `blur(${3 * dim}px)` }}>
        <ReportCard variant="on" width={980} />
      </div>
      <div style={{ position: "absolute", inset: 0, background: `rgba(0,0,0,${0.7 * dim})` }} />

      <div
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          right: 0,
          width: 1060,
          transform: `translateX(${(1 - drawer) * 1080}px)`,
          background: C.panel,
          borderLeft: `1px solid ${C.border}`,
          boxShadow: "-30px 0 80px rgba(0,0,0,0.6)",
          fontFamily: SANS,
          display: "flex",
          flexDirection: "column",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "26px 40px",
            borderBottom: `1px solid ${C.border}`,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <Brain size={34} color={C.emerald400} />
            <div>
              <div style={{ fontSize: 30, fontWeight: 700, color: C.white }}>Why? — Hindsight Memory Panel</div>
              <div style={{ fontSize: 20, color: C.g400, marginTop: 2 }}>Recalled memories across service, org &amp; feedback banks</div>
            </div>
          </div>
          <X size={32} color={C.g400} />
        </div>

        <div style={{ padding: "30px 40px", display: "flex", flexDirection: "column", gap: 24 }}>
          <div style={{ borderRadius: 16, border: `1px solid ${C.border}`, background: C.card, padding: 24 }}>
            <div style={{ fontSize: 18, fontWeight: 700, letterSpacing: 2, textTransform: "uppercase", color: C.g400 }}>
              Causal Evidence Chain
            </div>
            <div style={{ marginTop: 18, display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
              <Chain o={c1} col={C.rose300} icon={<FileWarning size={22} />}>
                INC-2041
              </Chain>
              <ArrowRight size={24} color={C.g600} style={{ opacity: c2 }} />
              <Chain o={c2} col={C.amber300} icon={<GitCommit size={22} />}>
                DB_POOL_MAX
              </Chain>
              <ArrowRight size={24} color={C.g600} style={{ opacity: c3 }} />
              <Chain o={c3} col={C.emerald300}>PR #412 (payments-service)</Chain>
            </div>
          </div>

          <Mem
            o={m1}
            id="INC-2041"
            text="DB_POOL_MAX increased from 80 to 150 without matching PgBouncer max_client_conn and Postgres superuser slot headroom, exhausting DB connections across 4 pods."
          />
          <Mem
            o={m2}
            id="INC-1987"
            text="Raised DB_POOL_MAX from 50 to 100 in config/payments.yaml without raising PgBouncer max_client_conn (120) or Postgres max_connections across 3 replicas."
          />

          <div style={{ opacity: legend, display: "flex", alignItems: "center", gap: 14, fontSize: 19, color: C.g400 }}>
            Memory types:
            {(Object.keys(TYPE) as (keyof typeof TYPE)[]).map((k) => (
              <span
                key={k}
                style={{
                  padding: "3px 12px",
                  borderRadius: 999,
                  border: `1px solid ${alpha(TYPE[k], 0.35)}`,
                  background: alpha(TYPE[k], 0.1),
                  color: TYPE[k],
                  fontSize: 16,
                  fontWeight: 700,
                  letterSpacing: 1,
                  textTransform: "uppercase",
                }}
              >
                {k}
              </span>
            ))}
          </div>
        </div>
      </div>

      <SourceTag kind="illustration" />
      <Captions end={duration} items={captionItems(lines)} />
    </SceneFade>
  );
};
