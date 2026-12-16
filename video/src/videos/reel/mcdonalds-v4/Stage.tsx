import { useMemo, type FC } from "react";
import { useThree } from "@react-three/fiber";
import { useCurrentFrame } from "remotion";
import * as THREE from "three";
import { CameraRig, EnvRoom, GroundedShadow, NoToneMappingGrade, StudioStage, lerp, makeMicroGrainTexture, seg, spring, type DebugView } from "../../../engine";
import { atFrame, contact, palette as p, type Beat } from "./beats";
import { Billet, Seat, glass, iron, metal, rail } from "./parts";

// Two real environments, not a palette swap: warm upright kitchen tiles vs.
// cool low-profile precision bed with co-planar machine scribing.
export const Bench: FC<{ beat: Beat }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const assay = beat.stage === "data";
  const frosted = beat.stage === "studio_glass";
  const brushed = useMemo(() => makeMicroGrainTexture(128, 200, 18, 181), []);
  const satin = { ...metal, roughnessMap: brushed };
  let sweep = 0;
  for (const sub of beat.subBeats) {
    if (!sub.carryMotion) continue;
    const t = (frame - atFrame(sub.atSec)) / 30;
    if (t >= 0 && t < 1.8) sweep += Math.pow(0.5 + 0.5 * Math.sin(t * Math.PI * 2 / 0.55), 2);
  }
  const progress = seg(frame, beat.startFrame, beat.endFrame);
  return (
    <>
      {assay ? (
        <>
          <NoToneMappingGrade /><EnvRoom />
          <color attach="background" args={[p.ceramic]} />
          <fog attach="fog" args={[p.ceramic, 15, 38]} />
          <mesh position={[0,-0.84,0]} rotation={[-Math.PI/2,0,0]} receiveShadow>
            <planeGeometry args={[40,40]} /><meshStandardMaterial color="#D6DCDF" roughness={0.88} />
          </mesh>
          <hemisphereLight args={["#F3FAFF","#C6CFD3",0.85]} />
        </>
      ) : (
        <>
          <StudioStage variant="white" floorY={-0.86} gridColor={p.tileSeam} />
          <group position={[0,1.53,-2.35]}>
            <Billet at={[0,0,-0.03]} size={[14,4.5,0.08]} finish={{color:p.tileSeam,roughness:0.94}} />
            {Array.from({length:45}, (_,i) => {
              const row = Math.floor(i / 9);
              return <Billet key={i} at={[(i % 9 - 4) * 1.18 + (row % 2) * 0.59, (row - 2) * 0.55, 0.028]} size={[1.16,0.532,0.06]} finish={{color:p.ceramic,roughness:0.83}} bevel={0.012} />;
            })}
          </group>
        </>
      )}
      <directionalLight position={[4,7,4]} color={p.hoodKey} intensity={assay ? 2.25 : 0.62} castShadow={assay} shadow-mapSize={[2048,2048]} shadow-camera-left={-4} shadow-camera-right={4} shadow-camera-bottom={-4} shadow-camera-top={4} shadow-bias={-0.0002} shadow-normalBias={0.016} />
      <directionalLight position={[-5,4,-2]} color={p.fluorescentRim} intensity={assay ? 1.45 : 0.68} />
      <pointLight position={[lerp(-2.8, 3.5, progress),1.6,1]} distance={5} intensity={(beat.id === "b18" ? 7 : 2.7) + sweep * 3} color={p.hoodKey} />
      <GroundedShadow size={[5.7,3.5]} position={[0,-0.825,0]} opacity={0.55} />
      {frosted ? (
        <>
          <Billet at={[0,-0.045,-0.374]} size={[3.55,0.09,0.84]} finish={glass} />
          <Billet at={[0,-0.045,0.52]} size={[3.55,0.09,0.67]} finish={glass} />
          {[-1.52,1.52].map((x) => <Seat key={x} x={x} y={-0.83} z={-0.45} size={[0.115,0.83,0.13]} finish={iron} />)}
          <Billet at={[0,-0.087,0.854]} size={[3.59,0.06,0.06]} finish={satin} />
          <Billet at={[0,-0.60,-0.04]} size={[3.3,0.09,0.56]} finish={iron} />
        </>
      ) : (
        <>
          <Seat y={-0.19} size={[assay ? 3.45 : 3.68,0.19,2.45]} finish={assay ? rail : satin} bevel={0.06} />
          {[-1,1].map((side) => <Seat key={side} x={side * 1.32} y={-0.83} z={-0.24} size={[0.22,0.64,1.4]} finish={iron} />)}
          <Billet at={[0,-0.118,1.226]} size={[assay ? 3.43 : 3.66,0.047,0.019]} finish={iron} bevel={0.006} />
          {assay && Array.from({length:25}, (_,i) => <Billet key={i} at={[(i - 12) * 0.12,0.002,1.104]} size={[0.008,0.004,i % 5 === 0 ? 0.135 : 0.058]} finish={iron} bevel={0.001} />)}
        </>
      )}
    </>
  );
};

const CameraRail: FC<{ beat: Beat }> = ({ beat }) => {
  const frame = useCurrentFrame();
  const camera = useThree((state) => state.camera);
  const t = seg(frame, beat.startFrame, beat.endFrame);
  const q = t * (1.24 - 0.24 * t); // strictly positive velocity through the end
  const { fromPos, toPos, lookAt, fov, roll } = beat.camera;
  const target = new THREE.Vector3(lookAt[0], lookAt[1], lookAt[2]);
  const widthFactor = beat.id === "b02" || beat.id === "b12" ? 1.55 : beat.id === "b04" ? 1.42 : 1.83;
  const recoil = beat.id === "b11" ? 0.09 * spring(frame / 30, contact("b11.slam") / 30, 2.8, 8) : 0;
  const x = lerp(fromPos[0], toPos[0], q);
  const z = lerp(fromPos[2], toPos[2], q) + recoil;
  const arc = beat.id === "b18" ? -Math.PI / 36 * t : 0;
  camera.position.set((x * Math.cos(arc) + z * Math.sin(arc)) * widthFactor - 0.18,
    target.y + (lerp(fromPos[1], toPos[1], q) - target.y) * widthFactor,
    (z * Math.cos(arc) - x * Math.sin(arc)) * widthFactor);
  camera.lookAt(target);
  if (roll) camera.rotateZ(-roll * Math.PI / 180 * t);
  const pc = camera as THREE.PerspectiveCamera;
  if (pc.isPerspectiveCamera) { pc.fov = fov; pc.updateProjectionMatrix(); }
  return null;
};

export const V4Camera: FC<{ beat: Beat; debugView?: DebugView; turntableYaw?: number }> = ({ beat, debugView, turntableYaw }) =>
  debugView ? <CameraRig debugView={debugView} yawDeg={turntableYaw} lookAtY={0.28} /> : <CameraRail beat={beat} />;
