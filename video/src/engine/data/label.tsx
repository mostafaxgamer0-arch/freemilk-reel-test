import type { FC } from "react";
import { useMemo } from "react";
import * as THREE from "three";

/**
 * Shared canvas label sprites for the v2.3 data archetypes: dark matte chip,
 * accent border, white bold text auto-fit to the chip. Deterministic —
 * texture is a pure function of (text, color).
 */
export const makeLabelTexture = (text: string, color: string): THREE.CanvasTexture => {
  const c = document.createElement("canvas");
  c.width = 640;
  c.height = 160;
  const g = c.getContext("2d")!;
  g.clearRect(0, 0, 640, 160);
  g.fillStyle = "rgba(10,14,24,0.78)";
  g.beginPath();
  g.roundRect(6, 6, 628, 148, 22);
  g.fill();
  g.strokeStyle = color;
  g.lineWidth = 5;
  g.stroke();
  g.fillStyle = "#FFFFFF";
  g.textAlign = "center";
  g.textBaseline = "middle";
  let size = 58;
  g.font = `800 ${size}px Inter, Arial, sans-serif`;
  while (g.measureText(text).width > 590 && size > 26) {
    size -= 4;
    g.font = `800 ${size}px Inter, Arial, sans-serif`;
  }
  g.fillText(text, 320, 82);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
};

export const LabelSprite: FC<{
  text: string;
  color: string;
  position: [number, number, number];
  scale?: [number, number];
  opacity?: number;
}> = ({ text, color, position, scale = [2.1, 0.52], opacity = 1 }) => {
  const tex = useMemo(() => makeLabelTexture(text, color), [text, color]);
  return (
    <sprite position={position} scale={[scale[0], scale[1], 1]}>
      <spriteMaterial map={tex} transparent depthWrite={false} opacity={opacity} />
    </sprite>
  );
};
