import type { FC } from "react";
import { useMemo } from "react";
import { staticFile } from "remotion";
import { useGLTF } from "@react-three/drei";
import * as THREE from "three";

/**
 * GlbProp — deterministic .glb loader (staticFile path, e.g. "props/x.glb").
 * System v2.2 strict framing: THREE.Box3 recentering — X/Z centered exactly
 * on 0, min.y seated cleanly at y=0 — uniform max-dimension normalization,
 * and safe bounds guards (empty/non-finite boxes or invalid targetSize fall
 * back to the magenta placeholder instead of erratic scaling/clipping).
 * Missing/invalid props surface a clean console error + magenta placeholder
 * cube (never a silent blank frame). No useFrame needed: transforms are
 * props of the parent group, animated by useCurrentFrame.
 */
export const GlbProp: FC<{
  src: string;
  targetSize?: number;
  position?: [number, number, number];
  rotationY?: number;
}> = ({ src, targetSize = 3, position = [0, 0, 0], rotationY = 0 }) => {
  const url = staticFile(src);
  let gltf: ReturnType<typeof useGLTF> | null = null;
  let failed = false;
  try {
    // eslint-disable-next-line react-hooks/rules-of-hooks
    gltf = useGLTF(url);
  } catch (err) {
    failed = true;
    // eslint-disable-next-line no-console
    console.error(`[GlbProp] failed to load "${src}":`, err);
  }

  const { node, offset } = useMemo((): {
    node: THREE.Object3D | null;
    offset: [number, number, number];
  } => {
    const safeTarget =
      Number.isFinite(targetSize) && targetSize > 0 ? targetSize : 3;
    if (!gltf?.scene) return { node: null, offset: [0, 0, 0] };
    const scene = gltf.scene.clone(true);
    const box = new THREE.Box3().setFromObject(scene);
    if (box.isEmpty()) return { node: null, offset: [0, 0, 0] };
    const size = new THREE.Vector3();
    box.getSize(size);
    const maxDim = Math.max(size.x, size.y, size.z);
    if (!Number.isFinite(maxDim) || maxDim <= 0) return { node: null, offset: [0, 0, 0] };
    const s = safeTarget / maxDim;
    scene.scale.setScalar(s);
    const box2 = new THREE.Box3().setFromObject(scene);
    if (box2.isEmpty()) return { node: null, offset: [0, 0, 0] };
    const center = new THREE.Vector3();
    box2.getCenter(center);
    if (![center.x, center.y, center.z, box2.min.y].every(Number.isFinite)) {
      return { node: null, offset: [0, 0, 0] };
    }
    scene.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) {
        (o as THREE.Mesh).castShadow = true;
        (o as THREE.Mesh).receiveShadow = true;
      }
    });
    // Strict seat: X/Z centered on 0, min.y exactly at y=0.
    return { node: scene, offset: [-center.x, -box2.min.y, -center.z] };
  }, [gltf, targetSize]);

  if (failed || !node) {
    return (
      <group position={position} rotation={[0, rotationY, 0]}>
        <mesh castShadow receiveShadow>
          <boxGeometry args={[targetSize, targetSize, targetSize]} />
          <meshStandardMaterial color="#ff00aa" />
        </mesh>
      </group>
    );
  }
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      <primitive object={node} position={offset} />
    </group>
  );
};
