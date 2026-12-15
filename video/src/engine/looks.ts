import * as THREE from "three";

/**
 * LookRegistry — tactile material/lighting worlds ported from the
 * 3d-animator style system (kit/styles.js LOOK presets + kit4 FAM families).
 * Each reel's art_direction.json picks a distinct physical world instead of
 * default flat Three.js shading. Pure lookups only (no per-frame state).
 * System v2.3: families carry `envMapIntensity` for the offline
 * RoomEnvironment PMREM reflections (see StudioStage `EnvRoom`) — brass/
 * chrome reflective, clay/plaster soft matte (roughness 0.78-0.88), glass
 * crisp highlights. No HDRI downloads, ever.
 */

export type PartFamily =
  | "body"
  | "accent"
  | "dark"
  | "brass"
  | "metal"
  | "glass"
  | "lamp"
  | "ground"
  | "cream"
  | "red"
  | "steel";

export type LookPreset = {
  id: string;
  key: number; // key light multiplier
  keyColor: [number, number, number];
  fill: number;
  fillColor: [number, number, number];
  bloom: number | null;
  families: Partial<Record<PartFamily, { roughness: number; metalness: number; color?: string; emissiveIntensity?: number; envMapIntensity?: number }>>;
};

/** Semantic part -> family table (kit4 FAM, trimmed to engine families). */
export const FAM: Record<string, PartFamily> = {
  boiler: "body", cab: "body", tender: "body", cylinder: "body", coach: "body",
  smokebox: "dark", chimney: "dark", frame: "dark", roof: "dark", lampbox: "dark",
  trim: "brass", dome: "brass",
  tyre: "steel", hub: "steel", rod: "steel", buffer: "steel", rail: "steel",
  window: "glass",
  beam: "red", wheel: "red", spoke: "red",
  lamp: "lamp",
  lining: "cream", panel: "cream",
  ground: "ground", ballast: "ground", sleeper: "ground",
};

export const famOf = (part: string): PartFamily => FAM[part] ?? "body";

/** Real-world metric size helper (kit4 metric): surface size in metres
 *  [circumference round u, length along v] for surf() meshes, else null. */
export function metric(o: THREE.Object3D): [number, number] | null {
  const d = (o as unknown as { userData: Record<string, unknown> }).userData;
  if (d.met !== undefined) return d.met as [number, number] | null;
  const mesh = o as THREE.Mesh;
  const surf = (mesh.geometry as THREE.BufferGeometry & { userData?: { surf?: { f: (u: number, v: number, p: THREE.Vector3) => void } } })?.userData?.surf;
  if (!surf) return (d.met = null) as unknown as [number, number] | null;
  const P = new THREE.Vector3();
  const Q = new THREE.Vector3();
  let circ = 0;
  for (const v of [0.2, 0.5, 0.8]) {
    let s = 0;
    surf.f(0, v, P);
    for (let i = 1; i <= 40; i++) {
      surf.f(i / 40, v, Q);
      s += P.distanceTo(Q);
      P.copy(Q);
    }
    circ = Math.max(circ, s);
  }
  let len = 0;
  for (const u of [0.1, 0.35, 0.6]) {
    let s = 0;
    surf.f(u, 0, P);
    for (let i = 1; i <= 40; i++) {
      surf.f(u, i / 40, Q);
      s += P.distanceTo(Q);
      P.copy(Q);
    }
    len = Math.max(len, s);
  }
  const m: [number, number] = [Math.max(circ, 1e-3), Math.max(len, 1e-3)];
  d.met = m;
  return m;
}

const base = (roughness: number, metalness = 0): LookPreset["families"][PartFamily] => ({ roughness, metalness });

/** Curated look worlds. `lit` = as-authored; others re-dress every family. */
export const LOOK_REGISTRY: Record<string, LookPreset> = {
  lit: {
    id: "lit", key: 1, keyColor: [1, 1, 1], fill: 1, fillColor: [1, 1, 1], bloom: null,
    families: {},
  },
  clay: {
    id: "clay", key: 0.62, keyColor: [1.0, 0.88, 0.74], fill: 1.5, fillColor: [0.9, 0.92, 1.0], bloom: 0.12,
    families: {
      body: { roughness: 0.85, metalness: 0, color: "#e8e2d4", envMapIntensity: 0.55 },
      accent: { roughness: 0.82, metalness: 0, color: "#d8cbb2", envMapIntensity: 0.55 },
      dark: { roughness: 0.88, metalness: 0, color: "#b9ac93", envMapIntensity: 0.5 },
      brass: { roughness: 0.38, metalness: 0.9, color: "#c9a227", envMapIntensity: 1.15 },
      metal: { roughness: 0.45, metalness: 0.85, color: "#cfc8b8", envMapIntensity: 1.0 },
      glass: { roughness: 0.12, metalness: 0.1, color: "#dfe8e8", envMapIntensity: 1.3 },
      lamp: { roughness: 0.8, metalness: 0, color: "#e8ddc0", emissiveIntensity: 0.15, envMapIntensity: 0.7 },
      ground: { roughness: 0.95, metalness: 0, color: "#ddd3bc", envMapIntensity: 0.45 },
      cream: { roughness: 0.85, metalness: 0, color: "#efe6d2", envMapIntensity: 0.55 },
      red: { roughness: 0.6, metalness: 0.05, color: "#c8102e", envMapIntensity: 0.7 },
      steel: { roughness: 0.35, metalness: 0.9, color: "#c4c4c2", envMapIntensity: 1.1 },
    },
  },
  blueprint: {
    id: "blueprint", key: 0.7, keyColor: [0.86, 0.92, 1.0], fill: 1.2, fillColor: [0.7, 0.8, 1.0], bloom: 0.2,
    families: {
      body: { roughness: 0.6, metalness: 0.1, color: "#0b2a66" },
      accent: { roughness: 0.6, metalness: 0.1, color: "#16397e" },
      dark: { roughness: 0.7, metalness: 0, color: "#071a45" },
      brass: { roughness: 0.5, metalness: 0.3, color: "#dcebff" },
      metal: { roughness: 0.5, metalness: 0.2, color: "#3d64b8" },
      glass: { roughness: 0.3, metalness: 0.1, color: "#9fc4ff" },
      lamp: { roughness: 0.5, metalness: 0, color: "#dcebff", emissiveIntensity: 1.2 },
      ground: { roughness: 0.85, metalness: 0, color: "#0a2457" },
      cream: { roughness: 0.7, metalness: 0, color: "#dcefff" },
      red: { roughness: 0.65, metalness: 0.1, color: "#5b8fe0" },
      steel: { roughness: 0.55, metalness: 0.2, color: "#3d64b8" },
    },
  },
  synth: {
    id: "synth", key: 0.35, keyColor: [1.0, 0.3, 0.64], fill: 0.4, fillColor: [0.39, 0.21, 0.78], bloom: 0.45,
    families: {
      body: { roughness: 0.45, metalness: 0.2, color: "#2a1458" },
      accent: { roughness: 0.4, metalness: 0.2, color: "#3a1a70" },
      dark: { roughness: 0.6, metalness: 0.1, color: "#16072d" },
      brass: { roughness: 0.3, metalness: 0.6, color: "#36efff", emissiveIntensity: 0.8 },
      metal: { roughness: 0.35, metalness: 0.5, color: "#36efff" },
      glass: { roughness: 0.2, metalness: 0.1, color: "#7df9ff" },
      lamp: { roughness: 0.4, metalness: 0, color: "#ff43db", emissiveIntensity: 1.6 },
      ground: { roughness: 0.7, metalness: 0, color: "#16072d" },
      cream: { roughness: 0.5, metalness: 0.1, color: "#ffd36a" },
      red: { roughness: 0.45, metalness: 0.2, color: "#ff487d" },
      steel: { roughness: 0.4, metalness: 0.4, color: "#36efff" },
    },
  },
  chrome: {
    id: "chrome", key: 0.22, keyColor: [0.85, 0.96, 1.0], fill: 0.5, fillColor: [0.8, 0.85, 1.0], bloom: 0.1,
    families: {
      body: { roughness: 0.12, metalness: 1, color: "#f2f0ff" },
      accent: { roughness: 0.15, metalness: 1, color: "#e6e2ff" },
      dark: { roughness: 0.2, metalness: 0.9, color: "#dcd3f6" },
      brass: { roughness: 0.08, metalness: 1, color: "#ffe9b0" },
      metal: { roughness: 0.12, metalness: 1, color: "#f2f0ff" },
      glass: { roughness: 0.05, metalness: 0.2, color: "#cfeaff" },
      lamp: { roughness: 0.15, metalness: 0.5, color: "#ffffff", emissiveIntensity: 0.6 },
      ground: { roughness: 0.55, metalness: 0, color: "#bdb0e6" },
      cream: { roughness: 0.2, metalness: 0.8, color: "#ffffff" },
      red: { roughness: 0.15, metalness: 1, color: "#ffb0c8" },
      steel: { roughness: 0.12, metalness: 1, color: "#f2f0ff" },
    },
  },
  neon: {
    id: "neon", key: 0.1, keyColor: [0.42, 0.55, 1.0], fill: 0.35, fillColor: [0.2, 0.26, 0.6], bloom: 0.5,
    families: {
      body: base(0.5, 0.2), accent: base(0.5, 0.2),
      dark: { roughness: 0.7, metalness: 0.1, color: "#0a0d26" },
      brass: base(0.3, 0.6),
      metal: base(0.4, 0.4),
      glass: { roughness: 0.2, metalness: 0.1, color: "#7df9ff" },
      lamp: { roughness: 0.4, metalness: 0, color: "#ff5747", emissiveIntensity: 2.2 },
      ground: base(0.85, 0),
      cream: base(0.6, 0),
      red: base(0.5, 0.2),
      steel: base(0.4, 0.4),
    },
  },
};

export const LOOK_NAMES = Object.keys(LOOK_REGISTRY);

/** Renderer grade recipe (from kit/film.js): linear HDR in, one ACES grade out.
 *  Graphic looks skip tone-curve mixing to keep colours exact. */
export const GRADE_ACES = {
  toneMapping: "ACESFilmicToneMapping",
  exposure: 1.0,
  shadowMap: "PCFSoftShadowMap",
  outputColorSpace: "SRGBColorSpace",
} as const;

/**
 * makeMicroGrainTexture (System v2.4) — deterministic procedural canvas
 * micro-roughness / architectural grain map for matte plaster, asphalt,
 * parcel tiles and roofs. Seeded speckle (mulberry32) — identical every
 * render, zero downloads. Pair with RoomEnvironment IBL so surfaces catch
 * realistic light rolloff instead of reading as uniform smooth plastic.
 * Use as `roughnessMap` (and optionally bumpMap at low bumpScale).
 */
export const makeMicroGrainTexture = (
  size = 256,
  base = 205,
  spread = 42,
  seed = 7,
): THREE.CanvasTexture => {
  const c = document.createElement("canvas");
  c.width = size;
  c.height = size;
  const g = c.getContext("2d")!;
  const img = g.createImageData(size, size);
  let s = seed >>> 0;
  const rnd = () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  for (let i = 0; i < size * size; i++) {
    const v = Math.max(0, Math.min(255, base + (rnd() - 0.5) * 2 * spread));
    img.data[i * 4] = v;
    img.data[i * 4 + 1] = v;
    img.data[i * 4 + 2] = v;
    img.data[i * 4 + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  // faint horizontal tooling streaks (plaster/asphalt lay lines)
  g.fillStyle = "rgba(0,0,0,0.05)";
  for (let y = 0; y < size; y += 7) g.fillRect(0, y, size, 1);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3, 3);
  return tex;
};

/** Apply a look preset's light multipliers to named key/fill lights. */
export function applyLookLights(
  look: LookPreset,
  key: THREE.DirectionalLight | null,
  fill: THREE.DirectionalLight | null,
  baseKey = 5.5,
  baseFill = 0.55,
): void {
  if (key) {
    key.intensity = baseKey * look.key;
    key.color.setRGB(...look.keyColor);
  }
  if (fill) {
    fill.intensity = baseFill * look.fill;
    fill.color.setRGB(...look.fillColor);
  }
}
