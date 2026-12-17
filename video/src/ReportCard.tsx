import React from "react";
import { Brain, Clock, ShieldAlert, UserCheck, Wrench } from "lucide-react";
import { C, Code, Highlight, MONO, RiskBadge, SANS, alpha } from "./ui";

// Text sources:
//  OFF — real Memory-OFF baseline strings from backend/app/agents/risk_reviewer.py and the
//        ReportCard empty states in frontend/src/app/pr/[n]/page.tsx.
//  ON  — README "With Hindsight Memory" example output; fix text from key_fixes.DB_POOL_MAX and
//        deploy advice from risky_deploy_windows in backend/config/orgs/paykaro.yaml.

export type Hl = { incidents?: number; fix?: number; reviewer?: number; deploy?: number };

const Box: React.FC<{ children: React.ReactNode; style?: React.CSSProperties }> = ({ children, style }) => (
  <div
    style={{
      borderRadius: 16,
      border: `1px solid ${C.border}`,
      background: C.inset,
      padding: 20,
      ...style,
    }}
  >
    {children}
  </div>
);

const Label: React.FC<{ icon: React.ReactNode; children: React.ReactNode }> = ({ icon, children }) => (
  <div style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 20, fontWeight: 600, color: C.g400 }}>
    {icon}
    {children}
  </div>
);

const Chip: React.FC<{ children: React.ReactNode; col: string; mono?: boolean }> = ({ children, col, mono }) => (
  <span
    style={{
      display: "inline-flex",
      alignItems: "center",
      gap: 8,
      padding: "4px 14px",
      borderRadius: mono ? 8 : 999,
      border: `1px solid ${alpha(col, 0.35)}`,
      background: alpha(col, 0.12),
      color: col,
      fontFamily: mono ? MONO : SANS,
      fontSize: 22,
      fontWeight: 600,
    }}
  >
    {children}
  </span>
);

export const ReportCard: React.FC<{
  variant: "off" | "on";
  width: number;
  reveal?: number[]; // per-row 0..1 entrance values
  hl?: Hl;
}> = ({ variant, width, reveal = [1, 1, 1, 1, 1, 1], hl = {} }) => {
  const on = variant === "on";
  const row = (i: number): React.CSSProperties => ({
    opacity: reveal[i] ?? 1,
    transform: `translateY(${(1 - (reveal[i] ?? 1)) * 18}px)`,
  });

  return (
    <div
      style={{
        width,
        borderRadius: 26,
        border: `1px solid ${on ? alpha(C.emerald, 0.35) : C.border}`,
        background: C.card,
        boxShadow: on ? `0 0 80px -20px ${alpha(C.emerald, 0.35)}` : "0 30px 80px rgba(0,0,0,0.45)",
        padding: 30,
        display: "flex",
        flexDirection: "column",
        gap: 20,
        fontFamily: SANS,
        color: C.g200,
      }}
    >
      <div style={{ ...row(0), fontSize: 19, fontWeight: 700, letterSpacing: 2, textTransform: "uppercase", color: C.g400 }}>
        {on ? "Memory ON (Hindsight Learned)" : "Memory OFF (Generic Baseline)"}
      </div>

      <div style={{ ...row(0), display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <RiskBadge level={on ? "HIGH" : "LOW"} size={28} />
          {!on && <span style={{ fontSize: 22, color: C.g400 }}>Memory OFF baseline</span>}
        </div>
        {on && (
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 8,
              padding: "8px 16px",
              borderRadius: 12,
              border: `1px solid ${alpha(C.emerald, 0.4)}`,
              background: alpha(C.emerald, 0.1),
              color: C.emerald300,
              fontSize: 21,
              fontWeight: 700,
            }}
          >
            <Brain size={22} /> Why?
          </span>
        )}
      </div>

      <p style={{ ...row(1), margin: 0, fontSize: 25, lineHeight: 1.5, color: C.g200 }}>
        {on ? (
          <>
            Raises <Code>DB_POOL_MAX</Code> in <Code color={C.sky300}>payments-service</Code>. Matches{" "}
            <Code color={C.rose300}>INC-2041</Code> (Diwali sale, 47 min UPI outage) and{" "}
            <Code color={C.rose300}>INC-1987</Code>.
          </>
        ) : (
          <>Code structure looks reasonable; consider adding unit tests and verifying staging metrics.</>
        )}
      </p>

      <div style={{ ...row(2), display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        <Highlight on={hl.incidents ?? 0} color={C.rose400}>
          <Box>
            <Label icon={<ShieldAlert size={22} color={C.rose400} />}>Similar Incidents</Label>
            <div style={{ marginTop: 14, display: "flex", gap: 10, flexWrap: "wrap" }}>
              {on ? (
                <>
                  <Chip col={C.rose300} mono>INC-2041</Chip>
                  <Chip col={C.rose300} mono>INC-1987</Chip>
                </>
              ) : (
                <span style={{ fontSize: 22, color: C.g500 }}>None cited</span>
              )}
            </div>
          </Box>
        </Highlight>
        <Highlight on={hl.reviewer ?? 0} color={C.sky400}>
          <Box>
            <Label icon={<UserCheck size={22} color={C.sky400} />}>Suggested Reviewers</Label>
            <div style={{ marginTop: 14, display: "flex", gap: 10 }}>
              {on ? (
                <Chip col={C.sky200}>
                  <span
                    style={{
                      width: 26,
                      height: 26,
                      borderRadius: 26,
                      background: alpha(C.sky400, 0.3),
                      display: "inline-flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontSize: 15,
                      fontWeight: 800,
                    }}
                  >
                    R
                  </span>
                  @ravi.k
                </Chip>
              ) : (
                <span style={{ fontSize: 22, color: C.g500 }}>None suggested</span>
              )}
            </div>
          </Box>
        </Highlight>
      </div>

      <div style={row(3)}>
        <Highlight on={hl.deploy ?? 0} color={C.amber400}>
          <Box style={{ display: "flex", gap: 14, alignItems: "flex-start", fontSize: 22, lineHeight: 1.45, color: C.g300 }}>
            <Clock size={26} color={C.amber400} style={{ flexShrink: 0, marginTop: 2 }} />
            <div>
              <span style={{ fontWeight: 700, color: C.g200 }}>Deploy window advice: </span>
              {on
                ? "Avoid Friday evening deploy — historical payments-service deploys after 17:00 on Fridays have high rollback rates; schedule Monday 11:00 IST."
                : "No historical deploy-window constraints available (Memory OFF)."}
            </div>
          </Box>
        </Highlight>
      </div>

      {on && (
        <div style={row(4)}>
          <Highlight on={hl.fix ?? 0} color={C.emerald400}>
            <Box>
              <div style={{ fontSize: 24, fontWeight: 700, color: C.white }}>
                Raises <Code>DB_POOL_MAX</Code> without PgBouncer headroom
              </div>
              <div
                style={{
                  marginTop: 14,
                  display: "flex",
                  gap: 12,
                  alignItems: "flex-start",
                  padding: 14,
                  borderRadius: 12,
                  border: `1px solid ${alpha(C.emerald, 0.25)}`,
                  background: alpha(C.emerald, 0.06),
                  color: C.emerald200,
                  fontSize: 22,
                  lineHeight: 1.45,
                }}
              >
                <Wrench size={22} color={C.emerald400} style={{ flexShrink: 0, marginTop: 3 }} />
                <span>
                  Also raise PgBouncer <Code color={C.emerald300}>max_client_conn</Code> proportionally and validate
                  Postgres <Code color={C.emerald300}>max_connections</Code>.
                </span>
              </div>
            </Box>
          </Highlight>
        </div>
      )}
    </div>
  );
};
