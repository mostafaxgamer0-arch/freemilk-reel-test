import type { FC } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { easeInOut, lerp, seg } from "./math";

/**
 * RigCamera — applies position/lookAt/fov to the default camera on every
 * render. (drei <PerspectiveCamera> props were NOT applied under
 * @remotion/three frameloop="never" stills capture in v2.2 QA — items sat
 * below frame. Setting the camera during render is a pure function of the
 * current Remotion frame: deterministic, no useFrame/effects lag.)
 */
const RigCamera: FC<{
  position: [number, number, number];
  target: [number, number, number];
  fov: number;
}> = ({ position, target, fov }) => {
  const camera = useThree((s) => s.camera);
  camera.position.set(position[0], position[1], position[2]);
  camera.lookAt(target[0], target[1], target[2]);
  const pc = camera as THREE.PerspectiveCamera;
  if (pc.isPerspectiveCamera) {
    if (pc.fov !== fov) pc.fov = fov;
    pc.updateProjectionMatrix();
  }
  return null;
};

/**
 * CameraRig — deterministic keyframed 3D camera (Remotion frame-driven).
 * Moves: iso (3/4 maquette fly-in), push (dolly-in), orbit, drone (high
 * sweep), crash (fast zoom). Plus declarative pose keyframes
 * [t0, t1, target, yaw, pitch, dist, roll, ease] (kit4 pose format) and a
 * zero-blur debugView mode (full/hero/macro) for prop grounding/lighting
 * inspection. System v2.2: debugView is ONLY active when explicitly passed
 * (via inputProps in `render_reel.py --mode debug`) — NEVER hardcode it in
 * stills/draft/final compositions. Default lens 35deg (32-38 range); moves
 * calibrated for 1080x1920 so the hero commands the center-lower/mid zone
 * (35-60% of frame height) with top-third editorial headroom.
 * One lens per reel; never reverse a move.
 */
export type CameraMove = "iso" | "push" | "orbit" | "drone" | "crash";
export type DebugView = "full" | "hero" | "macro";

/** Compact pose: [t0s, t1s, target xyz, yawDeg, pitchDeg, dist, rollDeg, ease]. */
export type CameraPose = [
  number,
  number,
  [number, number, number],
  number,
  number,
  number,
  number,
  "snap" | "easeInOut" | "easeOut",
];

const easeFor = (name: CameraPose[7]) =>
  name === "snap" ? (k: number) => Math.min(1, k * 3) : name === "easeOut" ? (k: number) => 1 - Math.pow(1 - k, 3) : easeInOut;

export const CameraRig: FC<{
  move?: CameraMove;
  durationFrames?: number;
  fov?: number;
  lookAtY?: number;
  /** Shot start frame (absolute) so move progress is per-beat local time. */
  startFrame?: number;
  poses?: CameraPose[];
  debugView?: DebugView;
  /** Turntable yaw (deg, --mode prop-check only): rotates the debug camera
   *  around the look-at axis so a prop can be inspected from 4 angles. */
  yawDeg?: number;
}> = ({ move = "iso", durationFrames = 90, fov = 35, lookAtY = -0.6, startFrame = 0, poses, debugView, yawDeg }) => {
  const frame = useCurrentFrame();
  const fpsNow = 30;
  const tSec = frame / fpsNow; // pose keyframes stay on absolute timeline time
  const localFrame = frame - startFrame;
  void localFrame;
  const t = interpolate(frame - startFrame, [0, Math.max(1, durationFrames)], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });

  // Debug views: locked, blur-free framing for prop/scale/lighting checks.
  // ONLY reachable via explicit inputProps (--mode debug); never hardcoded.
  if (debugView) {
    const dbg: Record<DebugView, { pos: [number, number, number]; fov: number }> = {
      full: { pos: [0, 3.2, 15], fov: 35 },
      hero: { pos: [3.0, 1.6, 6.5], fov: 34 },
      macro: { pos: [1.2, 0.8, 3.4], fov: 32 },
    };
    const d = dbg[debugView];
    if (yawDeg !== undefined) {
      const th = (yawDeg * Math.PI) / 180;
      const [x, y, z] = d.pos;
      const rx = x * Math.cos(th) + z * Math.sin(th);
      const rz = -x * Math.sin(th) + z * Math.cos(th);
      return <RigCamera fov={d.fov} position={[rx, y, rz]} target={[0, lookAtY, 0]} />;
    }
    return <RigCamera fov={d.fov} position={d.pos} target={[0, lookAtY, 0]} />;
  }

  // Declarative pose keyframes (kit4 format): interpolate within the active pose.
  if (poses && poses.length) {
    const active =
      poses.find((p) => tSec >= p[0] && tSec <= p[1]) ??
      (tSec < poses[0][0] ? poses[0] : poses[poses.length - 1]);
    const k = easeFor(active[7])(seg(tSec, active[0], active[1]));
    const yaw = (active[3] * Math.PI) / 180;
    const pitch = (active[4] * Math.PI) / 180;
    const dist = active[5];
    const [tx, ty, tz] = active[2];
    const pos: [number, number, number] = [
      tx + Math.sin(yaw) * Math.cos(pitch) * dist,
      ty + Math.sin(pitch) * dist,
      tz + Math.cos(yaw) * Math.cos(pitch) * dist,
    ];
    void k;
    return <RigCamera fov={fov} position={pos} target={active[2]} />;
  }

  // v2.2 9:16 calibration: end distances ~12-13 units at fov 35-38 put a
  // ~4-5 unit hero at 35-60% of frame height, centered on lookAtY with
  // top-third headroom for editorial titles (never bottom-left void).
  let pos: [number, number, number] = [0, 5, 13];
  switch (move) {
    case "iso":
      // 3/4 isometric maquette fly-in: high/wide -> settled 3/4 hero framing
      pos = [lerp(-10.5, 5.6, t), lerp(8.8, 3.9, t), lerp(17, 14.4, t)];
      break;
    case "push":
      pos = [lerp(6.6, 4.1, t), lerp(5.5, 3.4, t), lerp(17.4, 13.8, t)];
      break;
    case "orbit": {
      const ang = lerp(-0.55, 0.55, t);
      pos = [Math.sin(ang) * 15, lerp(5.2, 3.6, t), Math.cos(ang) * 15];
      break;
    }
    case "drone":
      // top-down parcel reveal sweeping to a high 3/4
      pos = [lerp(-7, 7.8, t), lerp(13, 6.2, t), lerp(10.5, 13.2, t)];
      break;
    case "crash":
      pos = [lerp(3.1, 1.8, t), lerp(3.3, 2.3, t), lerp(13.8, 9.6, t)];
      break;
  }
  // v2.4 continuous full-beat drift (kill dead mid-beat holds): linear
  // progress over the WHOLE beat adds a subtle +8% dolly-in and a 5deg
  // non-reversing orbit around the target on top of the eased entrance
  // move, so the camera never settles static before the beat ends.
  {
    const tDrift = Math.min(1, Math.max(0, (frame - startFrame) / Math.max(1, durationFrames)));
    const ang = (5 * Math.PI) / 180 * tDrift;
    const dx = (pos[0] - 0) * (1 - 0.08 * tDrift);
    const dz = (pos[2] - 0) * (1 - 0.08 * tDrift);
    const rx = dx * Math.cos(ang) + dz * Math.sin(ang);
    const rz = -dx * Math.sin(ang) + dz * Math.cos(ang);
    pos = [rx, pos[1], rz];
  }
  return <RigCamera fov={fov} position={pos} target={[0, lookAtY, 0]} />;
};
