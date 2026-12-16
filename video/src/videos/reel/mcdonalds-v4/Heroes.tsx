import { useMemo, type FC, type ReactNode } from "react";
import { getStaticFiles } from "remotion";
import * as THREE from "three";
import { GlbProp } from "../../../engine";
import { Billet, Seat, brass, enamel, iron, metal, rail, type Finish } from "./parts";

const griddle = { file: "hero_griddle_press.glb", width: 1.35 };
const restaurant = { file: "hero_restaurant_module.glb", width: 1.15 };
const pos = { file: "hero_pos_terminal.glb", width: 0.85 };
const burger = { file: "hero_burger_clamshell.glb", width: 0.75 };
export const HEROES = [griddle, restaurant, pos, burger] as const;

const OverrideOrBlockout: FC<{ hero: (typeof HEROES)[number]; children: ReactNode }> = ({ hero, children }) => {
  const src = `props/mcdonalds-v4/${hero.file}`;
  return getStaticFiles().some(({ name }) => name === src)
    ? <GlbProp src={src} targetSize={hero.width} />
    : <>{children}</>;
};

const Turned: FC<{ profile: [number, number][]; at: [number, number, number]; finish: Finish; sideways?: boolean }> = ({ profile, at, finish, sideways }) => {
  const geometry = useMemo(() => new THREE.LatheGeometry(profile.map(([x, y]) => new THREE.Vector2(x, y)), 32), [profile]);
  return <mesh position={at} geometry={geometry} rotation={sideways ? [0, 0, -Math.PI / 2] : [0, 0, 0]} castShadow receiveShadow><meshStandardMaterial {...finish} /></mesh>;
};
const handle: [number, number][] = [[0,-0.35],[0.043,-0.35],[0.057,-0.32],[0.057,-0.25],[0.066,-0.22],[0.058,0],[0.066,0.22],[0.057,0.25],[0.057,0.32],[0.043,0.35],[0,0.35]];
const bun: [number, number][] = [[0,0],[0.235,0],[0.251,0.022],[0.24,0.061],[0.196,0.11],[0.125,0.145],[0,0.15]];
const glassDark = { color: "#15252C", metalness: 0.23, roughness: 0.16 };
const warmWindow = { color: "#F1BB72", emissive: "#FFC780", emissiveIntensity: 0.56, roughness: 0.27 };
const paper = { color: "#EDE1CA", roughness: 0.79 };

export const GriddlePress: FC = () => (
  <OverrideOrBlockout hero={griddle}>
    <Seat size={[1.30,0.11,0.82]} finish={iron} />
    <Seat y={0.11} size={[1.35,0.32,0.79]} finish={metal} bevel={0.076} />
    {Array.from({length: 8}, (_, i) => <Seat key={i} x={-0.49 + i * 0.14} y={0.43} size={[0.048,0.06,0.56]} finish={iron} />)}
    <Billet at={[0,0.263,0.399]} size={[1.13,0.061,0.031]} finish={enamel} />
    {[-0.34,0.34].map((x) => <Seat key={x} x={x} y={0.31} z={0.32} size={[0.065,0.19,0.26]} finish={metal} />)}
    <Turned profile={handle} at={[0,0.491,0.48]} finish={iron} sideways />
  </OverrideOrBlockout>
);

export const MiniRestaurant: FC = () => (
  <>
    <Seat size={[1.02,0.065,0.65]} finish={rail} />
    <Seat y={0.065} size={[1.04,0.39,0.63]} finish={metal} bevel={0.041} />
    {[-0.33,0,0.33].map((x) => (
      <group key={x} position={[x,0.228,0.311]}>
        <Billet at={[0,0,0]} size={[0.269,0.241,0.034]} finish={iron} />
        <Billet at={[0,0,0.018]} size={[0.218,0.175,0.022]} finish={warmWindow} />
        <Billet at={[0,0,0.031]} size={[0.018,0.177,0.014]} finish={iron} />
      </group>
    ))}
    <Seat y={0.455} z={0.016} size={[1.15,0.104,0.72]} finish={iron} bevel={0.028} />
    <Seat x={0.22} y={0.398} z={0.312} size={[0.67,0.053,0.24]} finish={brass} />
  </>
);
export const RestaurantModule: FC = () => <OverrideOrBlockout hero={restaurant}><MiniRestaurant /></OverrideOrBlockout>;

export const PosTerminal: FC = () => (
  <OverrideOrBlockout hero={pos}>
    <Seat size={[0.85,0.078,0.57]} finish={iron} />
    <Billet at={[0,0.14,-0.01]} size={[0.77,0.17,0.53]} finish={metal} bevel={0.046} rotation={[-0.19,0,0]} />
    <group position={[0,0.238,-0.106]} rotation={[0.31,0,0]}>
      <Billet at={[0,0,0]} size={[0.655,0.047,0.255]} finish={iron} />
      <Billet at={[0,0.025,0]} size={[0.587,0.015,0.202]} finish={glassDark} />
      <Billet at={[-0.12,0.034,0.022]} size={[0.244,0.005,0.025]} finish={{color:"#77CCAA",emissive:"#68B594",emissiveIntensity:0.55}} />
    </group>
    <Seat x={-0.13} y={0.195} z={0.12} size={[0.44,0.047,0.21]} finish={rail} />
    {Array.from({length: 9}, (_, i) => <Seat key={i} x={-0.25 + i % 3 * 0.12} y={0.242} z={0.062 + Math.floor(i / 3) * 0.053} size={[0.079,0.018,0.036]} finish={iron} />)}
    <Seat x={0.23} y={0.217} z={0.12} size={[0.205,0.032,0.143]} finish={brass} />
  </OverrideOrBlockout>
);

export const BurgerClamshell: FC = () => (
  <OverrideOrBlockout hero={burger}>
    <Seat size={[0.75,0.07,0.59]} finish={paper} bevel={0.032} />
    <Seat y={0.07} size={[0.70,0.073,0.53]} finish={{color:"#E6CFAB",roughness:0.84}} />
    <Seat y={0.143} size={[0.47,0.051,0.432]} finish={{color:"#B87630",roughness:0.75}} />
    <Seat y={0.194} size={[0.482,0.059,0.44]} finish={{color:"#653B22",roughness:0.79}} />
    <Billet at={[0.012,0.254,0.002]} size={[0.385,0.019,0.376]} finish={{color:"#F1AB29",roughness:0.49}} rotation={[0,0.4,0]} />
    <Turned at={[0,0.259,0]} profile={bun} finish={{color:"#DDA45B",roughness:0.67}} />
    <group position={[0,0.16,-0.28]} rotation={[1.81,0,0]}>
      <Seat size={[0.73,0.059,0.56]} z={0.27} finish={paper} />
      <Billet at={[0,0.051,0.27]} size={[0.68,0.052,0.5]} finish={paper} />
      <Billet at={[0,0.079,0.27]} size={[0.56,0.012,0.31]} finish={{color:"#E7D3AF",roughness:0.8}} />
    </group>
  </OverrideOrBlockout>
);

export const HeroTurntable = [GriddlePress, RestaurantModule, PosTerminal, BurgerClamshell] as const;
