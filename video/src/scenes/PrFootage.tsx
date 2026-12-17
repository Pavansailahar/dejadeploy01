import React from "react";
import { Easing, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import { C, Captions, SceneFade, SourceTag, alpha } from "../ui";
import { captionItems, type SceneProps } from "../timeline";

// Real 2x stills of http://localhost:3000/pr/412 captured by scripts/record.mjs.
// Coordinates below are in the 1920x1080 page space of those captures.
type Cam = { x: number; y: number; s: number };
const FULL: Cam = { x: 960, y: 540, s: 1.0 };
const HEADER: Cam = { x: 960, y: 420, s: 1.12 }; // header + diff
const DIFF: Cam = { x: 700, y: 420, s: 1.9 }; // diff lines 8–9
const DIFF2: Cam = { x: 700, y: 440, s: 2.1 };
const PILL: Cam = { x: 1330, y: 110, s: 2.2 }; // Memory OFF pill + Analyze button
const PILL2: Cam = { x: 1330, y: 115, s: 2.3 };

const camAt = (f: number, keys: { f: number; cam: Cam }[]): Cam => {
  const ease = { easing: Easing.inOut(Easing.cubic), extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
  const pick = (key: keyof Cam) => interpolate(f, keys.map((k) => k.f), keys.map((k) => k.cam[key]), ease);
  return { x: pick("x"), y: pick("y"), s: pick("s") };
};

const Ring: React.FC<{ x: number; y: number; w: number; h: number; o: number; col: string }> = ({ x, y, w, h, o, col }) => (
  <div
    style={{
      position: "absolute",
      left: x,
      top: y,
      width: w,
      height: h,
      borderRadius: 8,
      border: `2px solid ${alpha(col, o)}`,
      boxShadow: `0 0 24px ${alpha(col, 0.5 * o)}`,
    }}
  />
);

export const PrFootageScene: React.FC<SceneProps> = ({ duration, lines }) => {
  const frame = useCurrentFrame();
  const d = lines.p2.start; // "It raises DB_POOL_MAX…"
  const p = lines.p3.start; // "…with Memory OFF."
  const { x, y, s } = camAt(frame, [
    { f: 0, cam: FULL },
    { f: Math.max(40, d - 40), cam: HEADER },
    { f: d, cam: DIFF },
    { f: p - 30, cam: DIFF2 },
    { f: p, cam: PILL },
    { f: duration, cam: PILL2 },
  ]);
  const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
  const hoverSwap = interpolate(frame, [p - 5, p + 5], [0, 1], clamp);
  const diffRing = interpolate(frame, [d + 3, d + 13, p - 25, p - 15], [0, 1, 1, 0], clamp);
  const pillRing = interpolate(frame, [p + 5, p + 15], [0, 1], clamp);

  return (
    <SceneFade duration={duration}>
      <div style={{ position: "absolute", inset: 0, background: C.bg, overflow: "hidden" }}>
        <div
          style={{
            position: "absolute",
            left: 0,
            top: 0,
            width: 1920,
            height: 1080,
            transformOrigin: "0 0",
            transform: `translate(${960 - x * s}px, ${540 - y * s}px) scale(${s})`,
          }}
        >
          <Img src={staticFile("footage/pr412-memory-off.png")} style={{ position: "absolute", width: 1920, height: 1080 }} />
          <Img
            src={staticFile("footage/pr412-analyze-hover.png")}
            style={{ position: "absolute", width: 1920, height: 1080, opacity: hoverSwap }}
          />
          {/* diff lines 8–9: "- DB_POOL_MAX: 120" / "+ DB_POOL_MAX: 200" */}
          <Ring x={346} y={427} w={600} h={49} o={diffRing} col={C.amber400} />
          {/* navbar "Memory OFF" pill */}
          <Ring x={1322} y={14} w={118} h={33} o={pillRing} col={C.g300} />
        </div>
      </div>
      <SourceTag kind="capture" />
      <Captions end={duration} items={captionItems(lines)} />
    </SceneFade>
  );
};
