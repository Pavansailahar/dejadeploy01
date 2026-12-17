import { Composition } from "remotion";
import { DejaDeployDemo, TOTAL_FRAMES } from "./Video";

export const RemotionRoot: React.FC = () => (
  <Composition
    id="DejaDeployDemo"
    component={DejaDeployDemo}
    durationInFrames={TOTAL_FRAMES}
    fps={30}
    width={1920}
    height={1080}
  />
);
