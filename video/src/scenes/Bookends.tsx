import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { Brain } from "lucide-react";
import { Background, C, SANS, SceneFade, alpha, useEnter } from "../ui";
import type { SceneProps } from "../timeline";

const Logo: React.FC<{ size: number }> = ({ size }) => (
  <div style={{ display: "flex", alignItems: "center", gap: size * 0.4 }}>
    <div
      style={{
        width: size * 1.6,
        height: size * 1.6,
        borderRadius: size * 0.4,
        background: alpha(C.emerald, 0.15),
        boxShadow: `inset 0 0 0 2px ${alpha(C.emerald, 0.4)}, 0 0 60px -10px ${alpha(C.emerald, 0.5)}`,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <Brain size={size * 0.85} color={C.emerald400} />
    </div>
    <span style={{ fontFamily: SANS, fontSize: size * 1.25, fontWeight: 800, color: C.white, letterSpacing: -1 }}>
      DéjàDeploy
    </span>
  </div>
);

// 0:00–0:04 — tagline from README.md.
export const TitleScene: React.FC<SceneProps> = ({ duration, lines }) => {
  const logo = useEnter(4);
  const line = useEnter(lines.t1.start);
  return (
    <SceneFade duration={duration} fadeIn={1}>
      <Background />
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: 56,
        }}
      >
        <div style={{ opacity: logo, transform: `scale(${0.9 + 0.1 * logo})` }}>
          <Logo size={72} />
        </div>
        <div
          style={{
            opacity: line,
            transform: `translateY(${(1 - line) * 20}px)`,
            maxWidth: 1400,
            textAlign: "center",
            fontFamily: SANS,
            fontSize: 52,
            fontWeight: 600,
            lineHeight: 1.3,
            color: C.g200,
          }}
        >
          Every outage teaches your team a lesson —<br />
          <span style={{ color: C.emerald300 }}>and then they forget it.</span>
        </div>
      </div>
    </SceneFade>
  );
};

// 0:52–1:00 — closing message; subline is the dashboard hero headline.
export const EndScene: React.FC<SceneProps> = ({ duration, lines }) => {
  const frame = useCurrentFrame();
  const logo = useEnter(4);
  const msg = useEnter(lines.e1.start);
  const sub = useEnter(lines.e2.start);
  const glow = interpolate(frame, [0, duration], [0.9, 1.1]);
  return (
    <SceneFade duration={duration} fadeOut={20}>
      <Background />
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: 48,
        }}
      >
        <div style={{ opacity: logo, transform: `scale(${glow * (0.92 + 0.08 * logo)})` }}>
          <Logo size={64} />
        </div>
        <div
          style={{
            opacity: msg,
            transform: `translateY(${(1 - msg) * 20}px)`,
            fontFamily: SANS,
            fontSize: 62,
            fontWeight: 700,
            color: C.white,
            textAlign: "center",
            maxWidth: 1500,
            lineHeight: 1.2,
          }}
        >
          DéjàDeploy helps teams avoid repeating outages.
        </div>
        <div
          style={{
            opacity: sub,
            fontFamily: SANS,
            fontSize: 34,
            color: C.emerald300,
            padding: "12px 28px",
            borderRadius: 999,
            border: `1px solid ${alpha(C.emerald, 0.3)}`,
            background: alpha(C.emerald, 0.08),
          }}
        >
          Your team never ships the same outage twice.
        </div>
      </div>
    </SceneFade>
  );
};
