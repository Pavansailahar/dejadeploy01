import React from "react";
import { Background, C, Captions, SceneFade, SourceTag, useEnter } from "../ui";
import { ReportCard } from "../ReportCard";
import { captionItems, type SceneProps } from "../timeline";

// 0:11–0:18 — Memory OFF baseline. All card strings are the app's real Memory-OFF output.
export const MemoryOffScene: React.FC<SceneProps> = ({ duration, lines }) => {
  const card = useEnter(2);
  const reveal = [useEnter(6), useEnter(14), useEnter(22), useEnter(30), 1, 1];
  return (
    <SceneFade duration={duration}>
      <Background glow={C.g500} />
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          paddingBottom: 90,
        }}
      >
        <div style={{ opacity: card, transform: `scale(${0.96 + 0.04 * card})` }}>
          <ReportCard variant="off" width={1180} reveal={reveal} />
        </div>
      </div>
      <SourceTag kind="illustration" />
      <Captions end={duration} items={captionItems(lines)} />
    </SceneFade>
  );
};
