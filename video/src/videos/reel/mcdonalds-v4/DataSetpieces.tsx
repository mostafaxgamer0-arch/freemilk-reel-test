import { useMemo, type FC } from "react";
import * as THREE from "three";
import { makeLabelTexture, seg } from "../../../engine";
import { atFrame, contact, palette as p, type Beat } from "./beats";
import { Billet, Seat, brass, emerald, enamel, iron, metal, rail, makeBillet, move, slide, land, type V3 } from "./parts";

export const PlateLabel: FC<{ text: string; at: V3; width: number; height?: number; opacity?: number; accent?: string }> = ({ text, at, width, height = width / 4, opacity = 1, accent = p.brass }) => {
  const map = useMemo(() => makeLabelTexture(text, accent), [text, accent]);
  return <mesh position={at}><planeGeometry args={[width,height]} /><meshBasicMaterial map={map} transparent opacity={opacity} depthWrite={false} /></mesh>;
};

// V4 equivalent of LotMatrix3D, with independent visual count and finishes.
export const AssayLotMatrix: FC<{ beat: Beat; frame: number }> = ({ beat, frame }) => {
  const margin = beat.id === "b12";
  const geom = useMemo(() => makeBillet(0.211, 1, 0.192, 0.014), []);
  const roof = useMemo(() => makeBillet(0.224, 0.044, 0.204, 0.009), []);
  const kick = contact(margin ? "b12.divider" : "b02.lift");
  const lock = contact(margin ? "b12.matrix" : "b02.rail");
  const pitch = 0.23;
  return (
    <group position={[0,0,-0.08]}>
      <Seat size={[2.50,0.11,2.46]} finish={metal} />
      {Array.from({length:10}, (_,i) => <Seat key={i} x={(i - 4.5) * pitch} y={0.11} size={[0.05,0.036,2.30]} finish={brass} />)}
      {Array.from({length:100}, (_,i) => {
        const row = Math.floor(i / 10), col = i % 10;
        const red = margin ? col === 9 : row === 9 && col >= 5;
        const delay = Math.floor((row + col) * (lock - kick - 7) / 18);
        const k = red ? 0 : move(frame, kick + delay, kick + delay + 7);
        const base = red && !margin ? 0.11 : 0.146;
        const h = margin ? 0.14 + k * 0.48 : 0.105;
        const lift = margin ? 0 : k * 0.31;
        return (
          <group key={i} position={[(col - 4.5) * pitch,base,(row - 4.5) * pitch]}>
            {!margin && k > 0 && <mesh position={[0,lift / 2,0]} geometry={geom} scale={[0.4,lift,0.4]} castShadow receiveShadow><meshStandardMaterial {...rail} /></mesh>}
            <mesh position={[0,lift + h / 2,0]} geometry={geom} scale={[1,h,1]} castShadow receiveShadow>
              <meshStandardMaterial {...(red ? enamel : margin ? emerald : iron)} />
            </mesh>
            {!margin && <mesh position={[0,lift + h + 0.022,0]} geometry={roof} castShadow receiveShadow><meshStandardMaterial {...(red ? enamel : brass)} /></mesh>}
          </group>
        );
      })}
      {margin && <Seat x={0.92} y={0.11 + land(frame,kick,5,0.3)} size={[0.031,0.09,2.39]} finish={brass} />}
    </group>
  );
};

const drumSigns = "0123456789";
// Single in-world split-flap face. Every channel is clocked by the same roll
// window as the scheduler, with hinged upper faces and a shared center seam.
export const AssaySplitFlap: FC<{ beat: Beat; frame: number; text: string; title: string }> = ({ beat, frame, text, title }) => {
  const roll = beat.roll;
  if (!roll) throw new Error(`Missing roll for ${beat.id}`);
  const start = atFrame(roll.start), end = atFrame(roll.end);
  const ready = frame >= end;
  return (
    <group position={[0,0,-0.46]}>
      {[-1.10,1.10].map((x) => <Seat key={x} x={x} y={0.0} size={[0.105,0.86,0.25]} finish={metal} />)}
      <Seat y={0.75} size={[2.43,0.58,0.265]} finish={metal} />
      <Billet at={[0,1.05,0.143]} size={[2.26,0.49,0.03]} finish={iron} />
      {[...text].map((ch, i) => {
        const x = (i - (text.length - 1) / 2) * 0.278;
        const digit = /\d/.test(ch);
        const pos = seg(frame,start + i,end - (text.length - i)) * 22;
        const seen = ready || pos >= 22 ? ch : digit ? drumSigns[(Math.floor(pos) + i * 3) % 10] : ch;
        const glyph = frame < start && digit ? "—" : seen;
        const spin = ready || !digit ? 0 : (pos - Math.floor(pos)) * -0.8;
        return <group key={i} position={[x,1.056,0.167]} rotation={[spin,0,0]}>
          <Billet at={[0,0,0]} size={[0.244,0.36,0.042]} finish={iron} bevel={0.018} />
          <PlateLabel text={glyph} at={[0,0,0.024]} width={0.236} height={0.31} />
          <Billet at={[0,0,0.028]} size={[0.227,0.008,0.008]} finish={rail} bevel={0.002} />
        </group>;
      })}
      <PlateLabel text={title} at={[0,0.817,0.164]} width={0.95} height={0.12} />
    </group>
  );
};

export const AssayPodiums: FC<{ frame: number; press: boolean }> = ({ frame, press }) => {
  const hit = contact(press ? "b11.slam" : "b05.book");
  const base = 0.13;
  const h0 = 1.23;
  const h1 = press ? slide(h0, h0 * 0.147, frame, hit - 9, hit) : h0 * (26.885 / 139.4);
  const shortOffset = press ? 0 : land(frame, hit, 13, 0.76);
  const top = base + h1 + shortOffset;
  const label = move(frame, hit + 4, hit + 11);
  const release = press ? contact("b11.release") : hit;
  return (
    <>
      {[-0.95,0.95].map((x,i) => <group key={x} position={[x,0,-0.21]}>
        <Seat size={[0.92,base,0.83]} finish={rail} />
        <Seat y={base + (i ? shortOffset : 0)} size={[0.83,i ? h1 : h0,0.70]} finish={i ? emerald : press ? enamel : metal} />
        <PlateLabel at={[0,base + (i ? 0.057 + h1 * 0.12 : 0.24),0.354]} text={i ? press ? "$1.42B" : "$26.9B" : press ? "STORE SALES" : "SYSTEMWIDE"} width={0.73} height={0.129} opacity={label} />
      </group>)}
      {press ? <>
        {[-0.54,0.54].map((x) => <Seat key={x} x={0.95+x} y={0} z={-0.51} size={[0.065,1.60,0.065]} finish={rail} />)}
        <Seat x={0.95} z={-0.21} y={top + land(frame,hit,13,0.31) + slide(0,0.65,frame,release,release+12)} size={[1.02,0.12,0.77]} finish={iron} />
        {Array.from({length:6}, (_,i) => {
          const q = move(frame, hit + i, hit + 14 + i);
          return frame < hit + i ? null : <Billet key={i} at={[0.86 + (i - 2.5) * q * 0.25,lerp(0.23,0.038,q) + Math.sin(q * Math.PI)*0.13,0.18 + q * (0.61 + i * 0.02)]} size={[0.12,0.075,0.086]} finish={enamel} rotation={[0,q * i * 0.22,0]} />;
        })}
        <Seat x={0.87} z={0.65} size={[1.71,0.027,0.62]} finish={rail} />
      </> : <Seat x={slide(-1.66,0.21,frame,contact("b05.slice") - 10,contact("b05.slice") + 18)} y={0.53} z={0.29} size={[0.78,0.09,0.12]} finish={metal} />}
    </>
  );
};
