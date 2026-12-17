import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

// Palette taken from the DéjàDeploy console (Tailwind classes used in frontend/src).
export const C = {
  bg: "#090d16",
  panel: "#0c1220",
  card: "rgba(17,24,39,0.78)", // gray-900/70
  inset: "#090d16",
  border: "#1f2937", // gray-800
  border2: "#374151", // gray-700
  white: "#ffffff",
  g200: "#e5e7eb",
  g300: "#d1d5db",
  g400: "#9ca3af",
  g500: "#6b7280",
  g600: "#4b5563",
  emerald: "#10b981",
  emerald400: "#34d399",
  emerald300: "#6ee7b7",
  emerald200: "#a7f3d0",
  rose: "#f43f5e",
  rose400: "#fb7185",
  rose300: "#fda4af",
  orange: "#f97316",
  orange400: "#fb923c",
  amber400: "#fbbf24",
  amber300: "#fcd34d",
  sky400: "#38bdf8",
  sky300: "#7dd3fc",
  sky200: "#bae6fd",
  purple300: "#d8b4fe",
};

export const SANS = '"Segoe UI", Inter, system-ui, -apple-system, sans-serif';
export const MONO = 'Consolas, "Cascadia Mono", ui-monospace, monospace';

export const alpha = (hex: string, a: number) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};

/** 0→1 spring starting at `delay` frames. */
export const useEnter = (delay = 0, damping = 18) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - delay, fps, config: { damping, mass: 0.8 } });
};

/** Scene-level fade in/out wrapper. */
export const SceneFade: React.FC<{ duration: number; children: React.ReactNode; fadeIn?: number; fadeOut?: number }> = ({
  duration,
  children,
  fadeIn = 10,
  fadeOut = 10,
}) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, fadeIn, duration - fadeOut, duration], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return <div style={{ position: "absolute", inset: 0, opacity }}>{children}</div>;
};

export const Background: React.FC<{ glow?: string }> = ({ glow = C.emerald }) => (
  <div
    style={{
      position: "absolute",
      inset: 0,
      background: `radial-gradient(1200px 700px at 50% 35%, ${alpha(glow, 0.08)}, transparent 70%), ${C.bg}`,
    }}
  />
);

/** Timed captions: each entry shows from `from` until the next entry's `from`. */
export const Captions: React.FC<{ items: { from: number; text: React.ReactNode }[]; end: number }> = ({ items, end }) => {
  const frame = useCurrentFrame();
  const idx = items.reduce((acc, it, i) => (frame >= it.from ? i : acc), -1);
  if (idx < 0) return null;
  const cur = items[idx];
  const until = items[idx + 1]?.from ?? end;
  const local = frame - cur.from;
  const inP = interpolate(local, [0, 8], [0, 1], { extrapolateRight: "clamp" });
  const outP = interpolate(frame, [until - 6, until], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const o = Math.min(inP, outP);
  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 64,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          opacity: o,
          transform: `translateY(${(1 - inP) * 14}px)`,
          maxWidth: 1500,
          padding: "18px 34px",
          borderRadius: 18,
          background: "rgba(9,13,22,0.92)",
          border: `1px solid ${C.border2}`,
          boxShadow: "0 18px 50px rgba(0,0,0,0.55)",
          color: C.white,
          fontFamily: SANS,
          fontSize: 38,
          fontWeight: 600,
          lineHeight: 1.3,
          textAlign: "center",
        }}
      >
        {cur.text}
      </div>
    </div>
  );
};

/** Corner tag that tells viewers whether a shot is real app capture or an illustration. */
export const SourceTag: React.FC<{ kind: "capture" | "illustration" }> = ({ kind }) => {
  const isCap = kind === "capture";
  const col = isCap ? C.emerald300 : C.amber300;
  return (
    <div
      style={{
        position: "absolute",
        top: 34,
        left: 40,
        display: "flex",
        alignItems: "center",
        gap: 10,
        padding: "8px 16px",
        borderRadius: 999,
        border: `1px solid ${alpha(col, 0.4)}`,
        background: "rgba(9,13,22,0.88)",
        color: col,
        fontFamily: SANS,
        fontSize: 20,
        fontWeight: 600,
        letterSpacing: 0.3,
      }}
    >
      <span style={{ width: 9, height: 9, borderRadius: 9, background: col }} />
      {isCap ? "Live app capture" : "Illustration · built from PayKaro demo data"}
    </div>
  );
};

export const Code: React.FC<{ children: React.ReactNode; color?: string }> = ({ children, color = C.amber300 }) => (
  <span style={{ fontFamily: MONO, color, fontWeight: 600 }}>{children}</span>
);

const LEVEL: Record<string, string> = {
  LOW: C.emerald400,
  MEDIUM: C.amber400,
  HIGH: C.orange400,
  CRITICAL: C.rose400,
};

export const RiskBadge: React.FC<{ level: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL"; size?: number }> = ({ level, size = 24 }) => {
  const col = LEVEL[level];
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        padding: `${size * 0.18}px ${size * 0.6}px`,
        borderRadius: 999,
        border: `1.5px solid ${alpha(col, 0.5)}`,
        background: alpha(col, 0.14),
        color: col,
        fontFamily: SANS,
        fontSize: size,
        fontWeight: 700,
        letterSpacing: 1,
      }}
    >
      {level}
    </span>
  );
};

/** Wraps an element with an animated highlight ring when `on` > 0 (0..1). */
export const Highlight: React.FC<{ on: number; color?: string; radius?: number; children: React.ReactNode; style?: React.CSSProperties }> = ({
  on,
  color = C.emerald400,
  radius = 16,
  children,
  style,
}) => (
  <div
    style={{
      position: "relative",
      borderRadius: radius,
      boxShadow: `0 0 0 ${3 * on}px ${alpha(color, 0.9 * on)}, 0 0 ${40 * on}px ${alpha(color, 0.35 * on)}`,
      transform: `scale(${1 + 0.015 * on})`,
      ...style,
    }}
  >
    {children}
  </div>
);

/** 0..1 envelope that is 1 between [a, b] with short ramps. */
export const window01 = (frame: number, a: number, b: number, ramp = 8) =>
  interpolate(frame, [a, a + ramp, b - ramp, b], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
