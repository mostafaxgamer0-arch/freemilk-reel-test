import { useMemo, type FC } from "react";
import * as THREE from "three";
import { lerp, seg, smooth } from "../../../engine";
import { palette as p } from "./beats";

export const metal = { color: p.stainless, metalness: 0.78, roughness: 0.28 };
export const rail = { color: p.calibrationRail, metalness: 0.62, roughness: 0.32 };
export const iron = { color: p.castIron, metalness: 0.46, roughness: 0.42 };
export const brass = { color: p.brass, metalness: 0.72, roughness: 0.26 };
export const emerald = { color: p.emerald, metalness: 0.35, roughness: 0.34 };
export const enamel = { color: p.ketchup, metalness: 0.15, roughness: 0.38 };
export const glass = { color: "#B9D1D6", metalness: 0.1, roughness: 0.27, transparent: true, opacity: 0.36, depthWrite: false };
export type V3 = [number, number, number];
export type Finish = THREE.MeshStandardMaterialParameters;

// The geometry is centered; its actual bevel bounds equal w × h × d.
// A piece placed at surfaceY + h/2 will seat, without bevel penetration.
export const makeBillet = (w: number, h: number, d: number, bevel: number) => {
  const b = Math.min(bevel, w * 0.23, h * 0.23, d * 0.23);
  const x = w / 2 - b;
  const y = h / 2 - b;
  const s = new THREE.Shape();
  s.moveTo(-x, -y); s.lineTo(x, -y); s.lineTo(x, y); s.lineTo(-x, y); s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: d - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelSegments: 2, steps: 1, curveSegments: 1 });
  return g.translate(0, 0, -d / 2 + b);
};

export const Billet: FC<{ at: V3; size: V3; finish?: Finish; bevel?: number; rotation?: V3 }> = ({ at, size: [w, h, d], finish = metal, bevel = 0.034, rotation }) => {
  const g = useMemo(() => makeBillet(w, h, d, bevel), [w, h, d, bevel]);
  return <mesh geometry={g} position={at} rotation={rotation} castShadow receiveShadow><meshStandardMaterial {...finish} /></mesh>;
};

export const Seat: FC<{ x?: number; y?: number; z?: number; size: V3; finish?: Finish; bevel?: number }> = ({ x = 0, y = 0, z = 0, size, finish, bevel }) =>
  <Billet at={[x, y + size[1] / 2, z]} size={size} finish={finish} bevel={bevel} />;

export const move = (frame: number, start: number, end: number) => smooth(seg(frame, start, end));
export const land = (frame: number, contact: number, lead: number, height: number) => height * (1 - move(frame, contact - lead, contact));
export const slide = (from: number, to: number, frame: number, a: number, b: number) => lerp(from, to, move(frame, a, b));
