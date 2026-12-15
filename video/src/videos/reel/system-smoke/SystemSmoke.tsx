import type { FC } from "react";
import { AbsoluteFill } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { StudioStage, DataStage, CameraRig, GlbProp, PunchSuper, FilmGrain, Vignette } from "../../../engine";

export const SystemSmokeReel: FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#070a12" }}>
      <ThreeCanvas width={1080} height={1920}>
        <CameraRig move="iso" durationFrames={90} fov={38} />
        <StudioStage tone="dark" />
        <DataStage columns={[{ value: 0.8, color: "#ffc72c" }, { value: 0.55, color: "#37d6c2" }]} />
        <GlbProp src="props/smoke-missing.glb" targetSize={2.4} position={[3.4, -2.2, 1.5]} />
      </ThreeCanvas>
      <div style={{ position: "absolute", top: 240, left: 90, right: 90 }}>
        <PunchSuper text="SYSTEM V2" atFrame={8} size={92} />
      </div>
      <FilmGrain />
      <Vignette />
    </AbsoluteFill>
  );
};
