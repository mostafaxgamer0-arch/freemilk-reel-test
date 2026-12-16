import { useMemo, type FC } from "react";
import * as THREE from "three";
import { hash, lerp, seg, spring } from "../../../engine";
import { atFrame, contact, type Beat } from "./beats";
import { BurgerClamshell, GriddlePress, MiniRestaurant, PosTerminal, RestaurantModule } from "./Heroes";
import { AssayLotMatrix, AssayPodiums, AssaySplitFlap, PlateLabel } from "./DataSetpieces";
import { Billet, Seat, brass, emerald, enamel, glass, iron, land, metal, move, rail, slide } from "./parts";

const Conveyor: FC<{ frame: number; gate?: boolean }> = ({ frame, gate }) => (
  <group position={[0,-0.415,-0.035]}>
    {Array.from({length:13}, (_,i) => <mesh key={i} position={[(i-6)*0.244,0,0]} rotation={[Math.PI/2,frame * -0.075,0]} castShadow receiveShadow>
      <cylinderGeometry args={[0.058,0.058,0.68,20]} /><meshStandardMaterial {...metal} />
    </mesh>)}
    {Array.from({length:10}, (_,i) => {
      const x = ((frame * 0.036 + i * 0.291) % 2.98) - 1.49;
      return <Seat key={i} x={x} y={0.058} z={i % 2 ? -0.115 : 0.135} size={[0.235,0.09,0.22]} finish={brass} />;
    })}
    {gate && <Seat y={0.43} size={[0.115,0.09,0.63]} finish={metal} />}
  </group>
);

const PlateStack: FC<{ fee: boolean; frame: number }> = ({ fee, frame }) => {
  const hit = contact(fee ? "b08.ingot" : "b03.chime");
  return (
    <group position={[0,0,0.45]}>
      <Seat size={[2.06,0.075,1.02]} finish={metal} />
      {[-1,1].map((s) => <group key={s}>
        <Seat z={s*0.5} y={0.075} size={[2.06,0.16,0.04]} finish={glass} />
        <Seat x={s*1.01} y={0.075} size={[0.04,0.16,0.985]} finish={glass} />
      </group>)}
      {Array.from({length:fee ? 5 : 24}, (_,i) => {
        const t = fee ? hit - (4-i)*9 : hit - (23-i)*2.2;
        const base = fee ? 0.075 + i*0.086 : 0.075 + Math.floor(i / 12)*0.065;
        const x = fee ? 0 : ((i % 6) - 2.5)*0.281;
        const z = fee ? 0 : (Math.floor(i / 6) % 2 ? 0.205 : -0.205) + (hash(i)-0.5)*0.045;
        if (frame < t - 14) return null;
        return fee
          ? <Seat key={i} x={x} z={z} y={base + land(frame,t,14,0.54)} size={[0.63 - i*0.048,0.086,0.44 - i*0.038]} finish={brass} />
          : <mesh key={i} position={[x,base+0.0325+land(frame,t,14,0.62),z]} rotation={[0,i*0.3,0]} castShadow receiveShadow><cylinderGeometry args={[0.101,0.101,0.065,24]} /><meshStandardMaterial {...brass} /></mesh>;
      })}
    </group>
  );
};

const Caliper: FC<{ frame: number; final?: boolean }> = ({ frame, final }) => {
  const hit = contact(final ? "b16.clamp" : "b01.snap");
  const label = final ? contact("b16.bass") : hit;
  const jaw = final ? slide(0.97,0.528,frame,hit-8,hit) : slide(0.24,0.43,frame,hit-10,hit);
  return (
    <group position={final ? [0,0,0.06] : [0.80,0,0.36]} scale={final ? 1 : 0.62}>
      <Seat size={[2.23,0.105,1.06]} finish={metal} />
      <Seat y={0.105} z={-0.397} size={[2.22,0.079,0.082]} finish={rail} />
      {Array.from({length:15}, (_,i) => <Billet key={i} at={[(i-7)*0.12,0.186,-0.397]} size={[0.01,0.004,i%5===2?0.064:0.03]} finish={iron} bevel={0.001} />)}
      <Seat y={0.105} size={[0.954,final?0.36:0.20,0.53]} finish={emerald} />
      {[-1,1].map((s) => <Seat key={s} x={s*jaw} y={0.105} size={[0.102,0.35,0.76]} finish={final?metal:brass} />)}
      {final && <>
        <Seat y={0.105 + land(frame,label,8,0.10)} z={0.437} size={[0.79,0.24,0.09]} finish={rail} />
        <PlateLabel text="46.1%" at={[0,0.225,0.488]} width={0.73} height={0.185} opacity={move(frame,label,label+5)} />
      </>}
    </group>
  );
};

const FeeGate: FC<{ frame: number }> = ({ frame }) => {
  const t = contact("b07.gate");
  const y = -0.365 + land(frame,t,12,0.38);
  return (
    <>
      <Conveyor frame={frame} gate />
      <group position={[-0.81,0,-0.32]}><PosTerminal /></group>
      <Seat x={0.40} z={0.24} size={[0.24,0.72,0.18]} finish={metal} />
      <Seat x={1.24} z={0.24} size={[0.20,0.72,0.18]} finish={metal} />
      <Seat x={0.82} y={y} z={0.24} size={[0.68,0.085,0.36]} finish={brass} />
      <Billet at={[0.84,0.19,-0.12]} size={[1.11,0.078,0.147]} finish={metal} rotation={[0,0,0.49]} />
      {frame >= t && Array.from({length:6}, (_,i) => {
        const q = ((frame-t)*0.036+i/6)%1;
        return <Billet key={i} at={[0.36+q*0.98,-0.015+q*0.50,-0.12]} size={[0.13,0.094,0.10]} finish={brass} rotation={[0,0,0.49]} />;
      })}
    </>
  );
};

const FilingSet: FC<{ frame: number; income: boolean }> = ({ frame, income }) => {
  const hit = contact(income ? "b15.ingot" : "b09.shave");
  return (
    <>
      <Seat x={-0.53} z={-0.44} size={[1.65,0.09,0.47]} finish={metal} />
      <Seat x={-0.53} y={0.09} z={-0.53} size={[1.55,0.08,0.1]} finish={rail} />
      <Seat x={income ? slide(0.19,0.72,frame,hit-30,hit) : 0.72} z={0.43} size={[1.10,income?0.48:0.63,0.66]} finish={emerald} />
      {!income && <>
        <Seat x={slide(0.72,1.42,frame,hit-9,hit+18)} y={0.63} z={0.43} size={[1.10,0.065,0.65]} finish={brass} />
        <Seat x={slide(0.12,1.58,frame,hit-21,hit+16)} y={0.63} z={0.78} size={[0.16,0.045,0.45]} finish={metal} />
      </>}
    </>
  );
};


const AccountingStack: FC<{ frame: number; costs?: boolean }> = ({ frame, costs }) => {
  const cap = contact("b13.cap");
  const settle = contact("b13.spring");
  const y = costs ? 0.64 : 0.64 + land(frame,cap,9,0.49) + Math.max(0,spring(frame/30,settle/30,5,10))*0.018;
  return (
    <>
      <Seat y={0} size={[2.1,0.1,1.34]} finish={metal} />
      <Seat y={0.1} size={[1.45,0.54,0.87]} finish={emerald} />
      {!costs ? <Seat y={y} size={[1.12,0.14,0.70]} finish={brass} /> : <>
        {[-1,1].map((s,i) => {
          const t = contact(i ? "b14.tray" : "b14.shear");
          const k = move(frame,t,t+19);
          const x = s*(0.355+k*0.83);
          return <group key={s}>
            <Seat x={s*1.15} z={0.01} y={0.58} size={[0.81,0.06,0.86]} finish={rail} />
            <Seat x={x} y={0.64} size={[0.71,0.132,0.73]} finish={enamel} />
            <Seat x={x+s*(0.374+0.22*(1-move(frame,t-7,t)))} y={0.64} size={[0.072,0.17,0.94]} finish={metal} />
            <Seat x={s*1.31} z={-0.49} size={[0.08,0.64,0.08]} finish={iron} />
          </group>;
        })}
      </>}
    </>
  );
};

const PaymentCallback: FC<{ frame: number; beat: Beat }> = ({ frame, beat }) => {
  const pack = contact("b17.pack"), tap = contact("b17.tap"), glide = contact("b17.glide");
  const path = useMemo(() => new THREE.CatmullRomCurve3([
    new THREE.Vector3(0.72,0.17,0.21),new THREE.Vector3(0.74,0.06,0.013),
    new THREE.Vector3(0.65,-0.33,-0.007),new THREE.Vector3(0.21,-0.44,0.01),
    new THREE.Vector3(-0.25,-0.37,0.012),new THREE.Vector3(-0.82,-0.10,0.014),
    new THREE.Vector3(-1.11,0.23,0.018),new THREE.Vector3(-1.31,0.59,0.022),
  ]), []);
  const end = seg(frame,tap,glide+30);
  return (
    <>
      <group position={[-0.57,land(frame,pack,8,0.23),0.40]}><BurgerClamshell /></group>
      <group position={[0.66,land(frame,beat.startFrame+8,8,0.18),0.49]}><PosTerminal /></group>
      <Seat x={-1.32} y={0} z={-0.27} size={[0.14,0.66,0.19]} finish={iron} />
      <Seat x={-1.32} y={0.57} z={-0.10} size={[0.38,0.12,0.37]} finish={metal} />
      <pointLight color="#FFCB6E" intensity={2.2 * Math.exp(-Math.abs(frame-tap)/3.8)} distance={0.75} position={[0.75,0.30,0.40]} />
      {Array.from({length:26}, (_,i) => {
        const q = i/26;
        if (q > end) return null;
        const a = path.getPoint(q), b = path.getPoint(Math.min(end, (i+1)/26));
        const len = a.distanceTo(b);
        if (len < 0.002) return null;
        const mid = a.clone().lerp(b,0.5);
        const angle = Math.atan2(b.y-a.y,b.x-a.x);
        const color = Math.max(0,1-Math.abs(q-((frame-glide)*0.042%1))*12);
        return <Billet key={i} at={[mid.x,mid.y,mid.z]} size={[len+0.006,0.032,0.08]} rotation={[0,0,angle]} finish={{...brass,emissive:"#EDA833",emissiveIntensity:color*0.43}} bevel={0.006} />;
      })}
    </>
  );
};

const Monument: FC<{ frame: number }> = ({ frame }) => {
  const stop = contact("b18.lock");
  const start = contact("b18.tray");
  const rise = move(frame,stop-48,stop);
  return (
    <>
      <Seat size={[2.38,0.12,1.73]} finish={metal} />
      <Seat y={0.12} size={[1.94,0.09,0.85]} finish={iron} />
      <group position={[0.55,0.12,slide(0.43,0.71,frame,start-3,stop-4)]} rotation={[0,-0.34,0]}><BurgerClamshell /></group>
      {[-1,1].map((s,i) => {
        const h = lerp(0.14,i?1.24:0.98,rise);
        return <group key={s} position={[s*0.58,0.21,-0.27]}>
          <Seat size={[0.70,h,0.54]} finish={i?emerald:brass} bevel={0.057} />
          <Seat y={h} size={[0.79,0.12,0.68]} finish={metal} />
          <Billet at={[0,h*0.60,0.282]} size={[0.43,h*0.57,0.014]} finish={iron} bevel={0.007} />
          {Array.from({length:4},(_,j)=><Billet key={j} at={[(j-1.5)*0.105,h*0.60,0.299]} size={[0.034,h*0.53,0.023]} finish={i?brass:rail} />)}
        </group>;
      })}
      <Seat y={0.29 + 0.54*rise} z={-0.28} size={[1.52,0.16,0.45]} finish={metal} />
      <PlateLabel text="TWO-ENGINE ASSAY" at={[0,0.369+0.54*rise,-0.047]} width={0.94} height={0.122} />
    </>
  );
};

export const ShotScene: FC<{ beat: Beat; frame: number }> = ({ beat, frame }) => {
  switch (beat.id) {
    case "b01": return <><group position={[-0.46,0,0.02]}><GriddlePress /></group><Caliper frame={frame} /></>;
    case "b02": case "b12": return <AssayLotMatrix beat={beat} frame={frame} />;
    case "b03": case "b08": return <><AssaySplitFlap beat={beat} frame={frame} text={beat.id === "b03" ? "$139.4B" : "$16.55B"} title={beat.flapLabels?.[0] ?? ""} /><PlateStack frame={frame} fee={beat.id === "b08"} /></>;
    case "b04": return <>
      <group position={[0,land(frame,contact("b04.land"),4,0.35),-0.12]}><RestaurantModule /></group>
      {Array.from({length:19}, (_,i) => {
        const outer = i >= 7;
        const a = (i - (outer ? 7 : 0)) / (outer ? 12 : 7) * Math.PI * 2;
        const t = (outer ? contact("b04.ripple") : beat.startFrame+6) + ((i*7)%12);
        const lift = land(frame,t,9,0.26);
        return frame < t-9 ? null : <group key={i} position={[Math.sin(a)*(outer?1.29:0.87),lift,Math.cos(a)*(outer?0.98:0.60)-0.03]} scale={outer?0.23:0.29} rotation={[0,a*0.43,0]}><MiniRestaurant /></group>;
      })}
    </>;
    case "b05": case "b11": return <AssayPodiums frame={frame} press={beat.id === "b11"} />;
    case "b06": return <><group position={[0,0,-0.34]}><RestaurantModule /></group><Conveyor frame={frame} /></>;
    case "b07": return <FeeGate frame={frame} />;
    case "b09": case "b15": return <FilingSet frame={frame} income={beat.id === "b15"} />;
    case "b10": {
      const hit = contact("b10.ratchet");
      return <>
        <Seat size={[2.15,0.11,1.31]} finish={iron} />
        <Seat y={0.11} size={[1.24,0.39,0.82]} finish={enamel} />
        {[-0.69,0.69].map((x)=><Seat key={x} x={x} y={0.11} z={-0.34} size={[0.10,1.38,0.10]} finish={rail} />)}
        <group position={[0,0.57+land(frame,hit,39,0.30),0]}><GriddlePress /></group>
      </>;
    }
    case "b13": case "b14": return <AccountingStack frame={frame} costs={beat.id === "b14"} />;
    case "b16": return <Caliper frame={frame} final />;
    case "b17": return <PaymentCallback frame={frame} beat={beat} />;
    case "b18": return <Monument frame={frame} />;
    default: throw new Error(`Unknown v4 scene ${beat.id} at ${atFrame(beat.startSec)}`);
  }
};
