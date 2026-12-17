import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile } from "remotion";
import { C } from "./ui";
import { TIMELINE, type SceneProps } from "./timeline";
import { EndScene, TitleScene } from "./scenes/Bookends";
import { PrFootageScene } from "./scenes/PrFootage";
import { MemoryOffScene } from "./scenes/MemoryOff";
import { ReplayScene } from "./scenes/Replay";
import { MemoryOnScene } from "./scenes/MemoryOn";
import { WhyScene } from "./scenes/Why";

// Scene lengths and line timings come from src/timeline.json (voice-over driven).
const COMPONENTS: Record<string, React.FC<SceneProps>> = {
  title: TitleScene,
  pr: PrFootageScene,
  off: MemoryOffScene,
  replay: ReplayScene,
  on: MemoryOnScene,
  why: WhyScene,
  end: EndScene,
};

export const TOTAL_FRAMES = TIMELINE.total;

export const DejaDeployDemo: React.FC = () => (
  <AbsoluteFill style={{ background: C.bg }}>
    {/* Music bed + UI cues (scripts/make_audio.py), already ducked under the voice. */}
    <Audio src={staticFile("audio/soundtrack.wav")} />
    {TIMELINE.scenes.map((s) => {
      const Scene = COMPONENTS[s.id];
      const lines = Object.fromEntries(s.lines.map((l) => [l.id, l]));
      return (
        <Sequence key={s.id} from={s.from} durationInFrames={s.len} name={s.id}>
          <Scene duration={s.len} lines={lines} />
          {s.lines.map((l) => (
            <Sequence key={l.id} from={l.start} name={`voice ${l.id}`}>
              <Audio src={staticFile(`voice/${l.id}.wav`)} />
            </Sequence>
          ))}
        </Sequence>
      );
    })}
  </AbsoluteFill>
);
