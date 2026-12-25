import { OrbitControls, RoundedBox } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useCallback, useEffect, useMemo, useRef, useState, type ComponentRef } from "react";
import * as THREE from "three";

import { inkFor, resolveCssColour } from "../../lib/colour";
import { clamp, isShaftRaised, type MatrixData } from "../../lib/matrix";
import {
  fabricRowColour,
  sampleIndices,
  type LoomVisualModel,
} from "./loomModel";

export type CameraPreset = "default" | "front" | "top" | "side" | "zoom-in" | "zoom-out";

export interface LoomViewRequest {
  id: number;
  preset: CameraPreset;
}

export interface LoomSceneProps {
  model: LoomVisualModel;
  matrix: MatrixData | null;
  rows: number;
  columns: number;
  reducedMotion: boolean;
  viewRequest: LoomViewRequest;
  onContextLost?: () => void;
}

const WARP_HALF = 1.55;
const WARP_SPAN = WARP_HALF * 2;
const MAX_VISIBLE_ENDS = 48;
const SHAFT_COLOURS = ["#c9b6ff", "#a7dcff", "#b1ecd0", "#ffe391", "#ffc7a8", "#bfe2ff"];

/**
 * Software WebGL (SwiftShader, llvmpipe) can render the clay scene at a usable
 * frame rate with reduced detail, while hardware GPUs keep the full-quality
 * path. D-12 explicitly allows reduced detail for the 30 FPS degraded floor.
 */
function isSoftwareWebGL(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const probe = document.createElement("canvas");
    const gl = probe.getContext("webgl2") ?? probe.getContext("webgl");
    if (!gl) return false;
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    const renderer = String(
      ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    );
    gl.getExtension("WEBGL_lose_context")?.loseContext();
    return /swiftshader|llvmpipe|software|basic render/i.test(renderer);
  } catch {
    return false;
  }
}

const UP = new THREE.Vector3(0, 1, 0);
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _mid = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _tempColour = new THREE.Color();

function setCylinderMatrix(
  target: THREE.Matrix4,
  ax: number,
  ay: number,
  az: number,
  bx: number,
  by: number,
  bz: number,
): void {
  _a.set(ax, ay, az);
  _b.set(bx, by, bz);
  _dir.subVectors(_b, _a);
  const length = Math.max(0.001, _dir.length());
  _mid.addVectors(_a, _b).multiplyScalar(0.5);
  _quat.setFromUnitVectors(UP, _dir.normalize());
  _scale.set(1, length, 1);
  target.compose(_mid, _quat, _scale);
}

function endX(endIndex: number, columns: number): number {
  if (columns <= 1) return 0;
  return -WARP_HALF + (endIndex / (columns - 1)) * WARP_SPAN;
}

function endShaft(model: LoomVisualModel, endIndex: number): number {
  const raw = model.threading[endIndex];
  const count = Math.max(1, model.shaftCount);
  if (Number.isFinite(raw) && raw >= 1) return Math.min(count, Math.max(1, Math.round(raw)));
  return (endIndex % count) + 1;
}

function warpColour(matrix: MatrixData | null, endIndex: number, columns: number): string {
  const preview = matrix?.previewCells?.[0]?.[Math.min(endIndex, columns - 1)];
  const raw = preview?.warp_colour ?? preview?.warp_color;
  return resolveCssColour(raw) ?? "#efe2cc";
}

/* ------------------------------------------------------------------------- */
/* Camera rig + controls                                                     */
/* ------------------------------------------------------------------------- */

function CameraRig({
  viewRequest,
  reducedMotion,
}: {
  viewRequest: LoomViewRequest;
  reducedMotion: boolean;
}) {
  const camera = useThree((state) => state.camera) as THREE.PerspectiveCamera;
  const invalidate = useThree((state) => state.invalidate);
  const controlsRef = useRef<ComponentRef<typeof OrbitControls>>(null);
  const targetRef = useRef(new THREE.Vector3(0, 1.35, 0.15));

  useEffect(() => {
    const controls = controlsRef.current;
    if (!controls) return;
    const target = new THREE.Vector3(0, 1.35, 0.15);
    const position = new THREE.Vector3(4.8, 3.5, 6.6);
    const currentTarget = controls.target ?? targetRef.current;
    switch (viewRequest.preset) {
      case "front":
        position.set(0, 1.75, 8.2);
        break;
      case "top":
        position.set(0.01, 9.0, 1.5);
        break;
      case "side":
        position.set(8.4, 2.2, 0.3);
        break;
      case "zoom-in": {
        const dir = camera.position.clone().sub(currentTarget);
        position.copy(currentTarget).add(dir.multiplyScalar(0.8));
        target.copy(currentTarget);
        break;
      }
      case "zoom-out": {
        const dir = camera.position.clone().sub(currentTarget);
        position.copy(currentTarget).add(dir.multiplyScalar(1.25));
        target.copy(currentTarget);
        break;
      }
      default:
        break;
    }
    camera.position.copy(position);
    targetRef.current.copy(target);
    controls.target.copy(target);
    camera.lookAt(target);
    controls.update();
    invalidate();
  }, [viewRequest, camera, invalidate]);

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping={!reducedMotion}
      dampingFactor={0.08}
      rotateSpeed={0.75}
      zoomSpeed={0.85}
      panSpeed={0.7}
      minDistance={2.8}
      maxDistance={15}
      minPolarAngle={0.12}
      maxPolarAngle={Math.PI * 0.49}
      target={[0, 1.35, 0.15]}
    />
  );
}

/* ------------------------------------------------------------------------- */
/* Loom frame                                                                */
/* ------------------------------------------------------------------------- */

function LoomFrame() {
  const legs: Array<[number, number]> = [
    [-1.98, -2.6],
    [1.98, -2.6],
    [-1.98, 2.85],
    [1.98, 2.85],
  ];
  return (
    <group>
      {/* floor + soft clay-baked shadows */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0.1]}>
        <circleGeometry args={[6.6, 48]} />
        <meshStandardMaterial color="#e8f3ff" roughness={1} />
      </mesh>
      {legs.map(([x, z], index) => (
        <mesh key={`shadow-${index}`} rotation={[-Math.PI / 2, 0, 0]} position={[x * 0.96, 0.005, z]}>
          <circleGeometry args={[0.34, 20]} />
          <meshBasicMaterial color="#0f3f7a" transparent opacity={0.07} />
        </mesh>
      ))}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.004, 0.1]}>
        <planeGeometry args={[4.2, 6.1]} />
        <meshBasicMaterial color="#0f3f7a" transparent opacity={0.05} />
      </mesh>

      {/* legs */}
      {legs.map(([x, z], index) => (
        <RoundedBox key={index} args={[0.17, 2.95, 0.17]} radius={0.075} smoothness={4} position={[x, 1.47, z]}>
          <meshStandardMaterial color="#ffd8c2" roughness={0.82} />
        </RoundedBox>
      ))}
      {/* top side rails */}
      {[-1.98, 1.98].map((x) => (
        <RoundedBox key={`rail-${x}`} args={[0.15, 0.15, 5.65]} radius={0.07} smoothness={4} position={[x, 2.95, 0.125]}>
          <meshStandardMaterial color="#ffe9dc" roughness={0.8} />
        </RoundedBox>
      ))}
      {/* top cross beams */}
      {[-2.6, 2.85].map((z) => (
        <RoundedBox key={`cross-${z}`} args={[4.12, 0.15, 0.15]} radius={0.07} smoothness={4} position={[0, 2.95, z]}>
          <meshStandardMaterial color="#ffe9dc" roughness={0.8} />
        </RoundedBox>
      ))}
      {/* lower side rails */}
      {[-1.98, 1.98].map((x) => (
        <RoundedBox key={`low-${x}`} args={[0.12, 0.12, 5.45]} radius={0.055} smoothness={4} position={[x, 0.42, 0.125]}>
          <meshStandardMaterial color="#ffe2d1" roughness={0.85} />
        </RoundedBox>
      ))}

      {/* warp beam (back) */}
      <group position={[0, 1.62, -2.62]}>
        <mesh rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.24, 0.24, 3.74, 24]} />
          <meshStandardMaterial color="#f4d9ae" roughness={0.85} />
        </mesh>
        <mesh rotation={[0, 0, Math.PI / 2]} position={[0, 0.26, 0]}>
          <cylinderGeometry args={[0.05, 0.05, 3.86, 14]} />
          <meshStandardMaterial color="#ffd1b8" roughness={0.8} />
        </mesh>
      </group>
      {/* cloth beam (front) */}
      <group position={[0, 0.92, 2.86]}>
        <mesh rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.19, 0.19, 3.74, 24]} />
          <meshStandardMaterial color="#f4d9ae" roughness={0.85} />
        </mesh>
        <mesh rotation={[0, 0, Math.PI / 2]} position={[0, 0.21, 0]}>
          <cylinderGeometry args={[0.045, 0.045, 3.86, 14]} />
          <meshStandardMaterial color="#ffd1b8" roughness={0.8} />
        </mesh>
      </group>
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Shafts + heddles                                                          */
/* ------------------------------------------------------------------------- */

function ShaftRig({
  model,
  reducedMotion,
  active,
}: {
  model: LoomVisualModel;
  reducedMotion: boolean;
  active: boolean;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const count = Math.max(1, model.shaftCount);
  const columns = model.threading.length;
  const groups = useRef<Array<THREE.Group | null>>([]);
  const currentRef = useRef<number[]>(new Array(count).fill(0));
  if (currentRef.current.length !== count) {
    currentRef.current = new Array(count).fill(0);
  }
  const targets = useMemo(
    () => Array.from({ length: count }, (_, index) => (model.shaftPositions[index] ? 1 : 0)),
    [model.shaftPositions, count],
  );

  const sampledEnds = useMemo(() => sampleIndices(Math.max(columns, 1), MAX_VISIBLE_ENDS), [columns]);
  const shaftEnds = useMemo(() => {
    const buckets: number[][] = Array.from({ length: count }, () => []);
    sampledEnds.forEach((endIndex) => {
      const shaft = endShaft(model, endIndex) - 1;
      if (shaft >= 0 && shaft < count && buckets[shaft].length < 12) {
        buckets[shaft].push(endX(endIndex, Math.max(columns, 1)));
      }
    });
    return buckets;
  }, [sampledEnds, model, count, columns]);

  useEffect(() => {
    invalidate();
  }, [targets, invalidate]);

  useFrame((_, delta) => {
    if (!active) return;
    let unsettled = false;
    for (let index = 0; index < count; index += 1) {
      const target = targets[index] ?? 0;
      const current = reducedMotion
        ? target
        : THREE.MathUtils.damp(currentRef.current[index] ?? 0, target, 7, delta);
      currentRef.current[index] = current;
      if (Math.abs(current - target) > 0.002) unsettled = true;
      const group = groups.current[index];
      if (group) group.position.y = 1.42 + 0.36 * current;
    }
    if (unsettled) invalidate();
  });

  return (
    <group>
      {Array.from({ length: count }).map((_, index) => {
        const colour = SHAFT_COLOURS[index % SHAFT_COLOURS.length];
        return (
          <group key={index} ref={(element) => { groups.current[index] = element; }} position={[0, 1.42, 0]}>
            <RoundedBox args={[3.54, 0.085, 0.11]} radius={0.04} smoothness={4} position={[0, 0.53, 0]}>
              <meshStandardMaterial color={colour} roughness={0.72} />
            </RoundedBox>
            <RoundedBox args={[3.54, 0.085, 0.11]} radius={0.04} smoothness={4} position={[0, -0.53, 0]}>
              <meshStandardMaterial color={colour} roughness={0.72} />
            </RoundedBox>
            {[-1.77, 1.77].map((x) => (
              <RoundedBox key={x} args={[0.075, 1.02, 0.075]} radius={0.03} smoothness={3} position={[x, 0, 0]}>
                <meshStandardMaterial color={colour} roughness={0.72} />
              </RoundedBox>
            ))}
            {(shaftEnds[index] ?? []).map((x, heddleIndex) => (
              <RoundedBox
                key={heddleIndex}
                args={[0.02, 0.98, 0.02]}
                radius={0.008}
                smoothness={2}
                position={[x, 0, 0]}
              >
                <meshStandardMaterial color="#fbfcff" roughness={0.65} />
              </RoundedBox>
            ))}
            {/* shaft number tag: small pastel bead on the top bar */}
            <mesh position={[-1.88, 0.62, 0]}>
              <sphereGeometry args={[0.06, 14, 12]} />
              <meshStandardMaterial color={colour} roughness={0.6} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Warp sheet (instanced strands)                                            */
/* ------------------------------------------------------------------------- */

function WarpStrands({
  model,
  matrix,
  columns,
  reducedMotion,
  active,
}: {
  model: LoomVisualModel;
  matrix: MatrixData | null;
  columns: number;
  reducedMotion: boolean;
  active: boolean;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const meshRef = useRef<THREE.InstancedMesh>(null);
  const count = Math.max(1, model.shaftCount);
  const totalEnds = Math.max(1, columns, model.threading.length);
  const sampledEnds = useMemo(() => sampleIndices(totalEnds, MAX_VISIBLE_ENDS), [totalEnds]);
  const targets = useMemo(
    () => Array.from({ length: count }, (_, index) => (model.shaftPositions[index] ? 1 : 0)),
    [model.shaftPositions, count],
  );
  const raiseRef = useRef<number[]>(new Array(count).fill(0));
  if (raiseRef.current.length !== count) raiseRef.current = new Array(count).fill(0);
  const instanceCount = sampledEnds.length * 2;
  const colours = useMemo(
    () => sampledEnds.map((endIndex) => warpColour(matrix, endIndex, totalEnds)),
    [sampledEnds, matrix, totalEnds],
  );
  const endShafts = useMemo(
    () => sampledEnds.map((endIndex) => endShaft(model, endIndex) - 1),
    [sampledEnds, model],
  );

  useEffect(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    const colour = new THREE.Color();
    for (let index = 0; index < sampledEnds.length; index += 1) {
      const resolved = resolveCssColour(colours[index]) ?? "#efe2cc";
      try {
        colour.set(resolved);
      } catch {
        colour.set("#efe2cc");
      }
      mesh.setColorAt(index * 2, colour);
      mesh.setColorAt(index * 2 + 1, colour);
    }
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    invalidate();
  }, [colours, sampledEnds.length, instanceCount, invalidate]);

  useEffect(() => {
    invalidate();
  }, [targets, invalidate]);

  useFrame((_, delta) => {
    const mesh = meshRef.current;
    if (!mesh || !active) return;
    let unsettled = false;
    for (let index = 0; index < count; index += 1) {
      const target = targets[index] ?? 0;
      const current = reducedMotion
        ? target
        : THREE.MathUtils.damp(raiseRef.current[index] ?? 0, target, 7, delta);
      raiseRef.current[index] = current;
      if (Math.abs(current - target) > 0.002) unsettled = true;
    }
    const matrix4 = new THREE.Matrix4();
    for (let index = 0; index < sampledEnds.length; index += 1) {
      const endIndex = sampledEnds[index];
      const x = endX(endIndex, totalEnds);
      const shaft = clamp(endShafts[index] ?? 0, 0, count - 1);
      const raise = raiseRef.current[shaft] ?? 0;
      const heddleY = 1.42 + 0.36 * raise + 0.02;
      // back beam → heddle
      setCylinderMatrix(matrix4, x, 1.6, -2.52, x * 0.97, heddleY, 0);
      mesh.setMatrixAt(index * 2, matrix4);
      // heddle → fell line
      setCylinderMatrix(matrix4, x * 0.97, heddleY, 0, x * 0.95, 1.2, 1.6);
      mesh.setMatrixAt(index * 2 + 1, matrix4);
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (unsettled) invalidate();
  });

  return (
    <instancedMesh key={instanceCount} ref={meshRef} args={[undefined, undefined, instanceCount]} frustumCulled={false}>
      <cylinderGeometry args={[0.017, 0.017, 1, 6]} />
      <meshStandardMaterial color="#ffffff" roughness={0.82} />
    </instancedMesh>
  );
}

/* ------------------------------------------------------------------------- */
/* Reed                                                                      */
/* ------------------------------------------------------------------------- */

function ReedRig({
  model,
  reducedMotion,
  active,
}: {
  model: LoomVisualModel;
  reducedMotion: boolean;
  active: boolean;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const groupRef = useRef<THREE.Group>(null);
  const zRef = useRef(1.06);
  const targetZ = model.phase === "beat_up" ? 1.4 : 1.06;
  const slats = useMemo(() => Array.from({ length: 18 }, (_, index) => -WARP_HALF + (index / 17) * WARP_SPAN), []);

  useEffect(() => {
    invalidate();
  }, [targetZ, invalidate]);

  useFrame((_, delta) => {
    const group = groupRef.current;
    if (!group || !active) return;
    const next = reducedMotion ? targetZ : THREE.MathUtils.damp(zRef.current, targetZ, 9, delta);
    zRef.current = next;
    group.position.z = next;
    if (Math.abs(next - targetZ) > 0.002) invalidate();
  });

  return (
    <group ref={groupRef} position={[0, 1.46, 1.06]}>
      {[0.46, -0.46].map((y) => (
        <RoundedBox key={y} args={[3.56, 0.085, 0.14]} radius={0.04} smoothness={4} position={[0, y, 0]}>
          <meshStandardMaterial color="#d9ecff" roughness={0.75} />
        </RoundedBox>
      ))}
      {[-1.76, 1.76].map((x) => (
        <RoundedBox key={x} args={[0.085, 0.94, 0.12]} radius={0.035} smoothness={3} position={[x, 0, 0]}>
          <meshStandardMaterial color="#d9ecff" roughness={0.75} />
        </RoundedBox>
      ))}
      {slats.map((x, index) => (
        <RoundedBox key={index} args={[0.028, 0.86, 0.055]} radius={0.012} smoothness={2} position={[x, 0, 0]}>
          <meshStandardMaterial color="#9fd0ff" roughness={0.68} />
        </RoundedBox>
      ))}
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Committed fabric plane                                                    */
/* ------------------------------------------------------------------------- */

function buildFabricTexture(
  model: LoomVisualModel,
  matrix: MatrixData | null,
  rows: number,
  columns: number,
): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  const W = 384;
  const H = 512;
  canvas.width = W;
  canvas.height = H;
  let ctx: CanvasRenderingContext2D | null = null;
  try {
    ctx = canvas.getContext("2d");
  } catch {
    ctx = null;
  }
  if (!ctx) return null;

  const total = Math.max(1, model.totalPicks, rows);
  const committed = clamp(model.committedCount, 0, total);

  // Unwoven ghost: raw warp on the loom.
  ctx.fillStyle = "#f1e9dd";
  ctx.fillRect(0, 0, W, H);
  const ghostCols = Math.min(64, Math.max(8, columns));
  ctx.strokeStyle = "rgba(120, 105, 85, 0.22)";
  ctx.lineWidth = 1;
  for (let i = 0; i <= ghostCols; i += 1) {
    const x = (i / ghostCols) * W + 0.5;
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, H);
    ctx.stroke();
  }
  ctx.strokeStyle = "rgba(120, 105, 85, 0.1)";
  for (let i = 0; i <= 24; i += 1) {
    const y = (i / 24) * H + 0.5;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(W, y);
    ctx.stroke();
  }

  if (committed > 0) {
    const bandH = H / total;
    const cap = Math.min(96, Math.max(1, columns));
    const colStep = columns / cap;
    // Canvas row 0 maps to v=1 = fell line (newest cloth at the top).
    for (let band = 0; band < committed; band += 1) {
      const pickIndex = committed - 1 - band;
      const y0 = band * bandH;
      for (let c = 0; c < cap; c += 1) {
        const colIndex = Math.min(columns - 1, Math.round(c * colStep));
        const x0 = (c / cap) * W;
        const colW = W / cap;
        const raw = fabricRowColour(matrix, model.fabricRows, pickIndex, colIndex);
        const colour = resolveCssColour(raw) ?? raw ?? "#cce7ff";
        ctx.fillStyle = colour;
        ctx.fillRect(x0, y0, colW + 1.2, bandH + 0.8);
        if (bandH >= 7 && colW >= 4.5) {
          const binary =
            model.fabricRows[pickIndex]?.[colIndex] ??
            matrix?.cells[pickIndex % Math.max(1, rows)]?.[colIndex % Math.max(1, columns)] ??
            0;
          ctx.strokeStyle = inkFor(colour);
          ctx.globalAlpha = 0.65;
          ctx.lineWidth = Math.max(1, Math.min(2.4, Math.min(colW, bandH) * 0.12));
          ctx.lineCap = "round";
          ctx.beginPath();
          if (binary) {
            ctx.moveTo(x0 + colW / 2, y0 + bandH * 0.24);
            ctx.lineTo(x0 + colW / 2, y0 + bandH * 0.76);
          } else {
            ctx.moveTo(x0 + colW * 0.24, y0 + bandH / 2);
            ctx.lineTo(x0 + colW * 0.76, y0 + bandH / 2);
          }
          ctx.stroke();
          ctx.globalAlpha = 1;
        }
      }
      // subtle thread sheen on the pick
      ctx.fillStyle = band % 2 === 0 ? "rgba(255,255,255,0.08)" : "rgba(10,13,18,0.06)";
      ctx.fillRect(0, y0, W, Math.max(1, bandH * 0.16));
    }
    // weave grid overlay
    ctx.strokeStyle = "rgba(255,255,255,0.14)";
    ctx.lineWidth = 1;
    for (let i = 1; i < cap; i += 1) {
      const x = (i / cap) * W + 0.5;
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, committed * bandH);
      ctx.stroke();
    }
    // boundary between committed cloth and ghost warp
    const edgeY = committed * bandH;
    ctx.strokeStyle = "rgba(0, 105, 224, 0.75)";
    ctx.lineWidth = 2;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(0, edgeY);
    ctx.lineTo(W, edgeY);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  if (model.fabricStatus === "failed") {
    ctx.strokeStyle = "rgba(180, 35, 24, 0.42)";
    ctx.lineWidth = 6;
    for (let offset = -H; offset < W + H; offset += 30) {
      ctx.beginPath();
      ctx.moveTo(offset, 0);
      ctx.lineTo(offset + H, H);
      ctx.stroke();
    }
    ctx.strokeStyle = "#b42318";
    ctx.lineWidth = 12;
    ctx.strokeRect(6, 6, W - 12, H - 12);
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}

function FabricPlane({
  model,
  matrix,
  rows,
  columns,
}: {
  model: LoomVisualModel;
  matrix: MatrixData | null;
  rows: number;
  columns: number;
}) {
  const texture = useMemo(
    () => buildFabricTexture(model, matrix, rows, columns),
    [model, matrix, rows, columns],
  );
  useEffect(() => () => texture?.dispose(), [texture]);
  const failed = model.fabricStatus === "failed";
  return (
    <group position={[0, 1.05, 2.18]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[3.16, 1.16, 1, 1]} />
        {texture ? (
          <meshStandardMaterial map={texture} roughness={0.92} metalness={0} side={THREE.DoubleSide} />
        ) : (
          <meshStandardMaterial color={failed ? "#ffd7cd" : "#efe4d4"} roughness={0.92} />
        )}
      </mesh>
      {/* selvedge edges: soft rounded clay rails along both sides of the cloth */}
      {[-1.6, 1.6].map((x) => (
        <RoundedBox key={x} args={[0.05, 0.05, 1.16]} radius={0.02} smoothness={2} position={[x, 0.035, 0]}>
          <meshStandardMaterial color={failed ? "#ff9f8a" : "#ffe9d6"} roughness={0.85} />
        </RoundedBox>
      ))}
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Shuttle + weft path                                                       */
/* ------------------------------------------------------------------------- */

function WeftAndShuttle({
  model,
  reducedMotion,
  active,
}: {
  model: LoomVisualModel;
  reducedMotion: boolean;
  active: boolean;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const shuttleRef = useRef<THREE.Group>(null);
  const weftRef = useRef<THREE.Mesh>(null);
  const travelRef = useRef(0);
  const phase = model.phase;

  useEffect(() => {
    travelRef.current = 0;
    invalidate();
  }, [phase, invalidate]);

  useFrame((_, delta) => {
    const shuttle = shuttleRef.current;
    const weft = weftRef.current;
    if (!shuttle || !weft || !active) return;
    let unsettled = false;
    if (phase === "weft_insertion") {
      const previous = travelRef.current;
      travelRef.current = reducedMotion
        ? model.weftInserted
          ? 1
          : 0.55
        : THREE.MathUtils.damp(previous, 1, 5.5, delta);
      if (Math.abs(travelRef.current - 1) > 0.002) unsettled = true;
      const p = reducedMotion ? (model.weftInserted ? 1 : 0.55) : travelRef.current;
      shuttle.visible = true;
      shuttle.position.set(-2.05 + 4.1 * p, 1.5, 0.42);
      weft.visible = true;
      weft.scale.set(Math.max(0.001, 3.12 * p), 1, 1);
      weft.position.set(-WARP_HALF + (WARP_SPAN / 2) * p, 1.44, 0.42);
    } else if (phase === "beat_up") {
      shuttle.visible = false;
      weft.visible = true;
      weft.scale.set(1, 1, 1);
      weft.position.set(0, 1.31, 1.48);
    } else {
      shuttle.visible = false;
      weft.visible = false;
    }
    if (unsettled) invalidate();
  });

  return (
    <group>
      <group ref={shuttleRef} visible={false}>
        <RoundedBox args={[0.74, 0.14, 0.26]} radius={0.07} smoothness={4}>
          <meshStandardMaterial color="#232a38" roughness={0.62} />
        </RoundedBox>
        <RoundedBox args={[0.34, 0.2, 0.2]} radius={0.07} smoothness={4} position={[0, 0.07, 0]}>
          <meshStandardMaterial color="#fff2be" roughness={0.68} />
        </RoundedBox>
        <mesh position={[0.3, 0.12, 0]}>
          <sphereGeometry args={[0.075, 16, 12]} />
          <meshStandardMaterial color="#0069e0" roughness={0.4} />
        </mesh>
      </group>
      <mesh ref={weftRef} visible={false}>
        <boxGeometry args={[1, 0.06, 0.06]} />
        <meshStandardMaterial color="#0069e0" roughness={0.42} />
      </mesh>
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Floating pastel clay accents                                              */
/* ------------------------------------------------------------------------- */

function FloatingAccents({ reducedMotion, active }: { reducedMotion: boolean; active: boolean }) {
  const invalidate = useThree((state) => state.invalidate);
  const cloudRef = useRef<THREE.Group>(null);
  const spoolRef = useRef<THREE.Group>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const basePositions = useRef({
    cloud: new THREE.Vector3(-2.9, 3.5, -1.5),
    spool: new THREE.Vector3(3.15, 1.15, -2.3),
  });

  useFrame(({ clock }) => {
    if (reducedMotion || !active) return;
    const t = clock.elapsedTime;
    if (cloudRef.current) {
      cloudRef.current.position.set(
        basePositions.current.cloud.x,
        basePositions.current.cloud.y + Math.sin(t * 0.8) * 0.12,
        basePositions.current.cloud.z,
      );
    }
    if (spoolRef.current) {
      spoolRef.current.position.set(
        basePositions.current.spool.x,
        basePositions.current.spool.y + Math.sin(t * 0.65 + 1.4) * 0.1,
        basePositions.current.spool.z,
      );
      spoolRef.current.rotation.y = Math.sin(t * 0.4) * 0.35;
    }
    if (ringRef.current) {
      ringRef.current.rotation.x = Math.PI / 2.4 + Math.sin(t * 0.5) * 0.2;
      ringRef.current.rotation.y = t * 0.15;
    }
    invalidate();
  });

  return (
    <group>
      {/* clay cloud */}
      <group ref={cloudRef} position={basePositions.current.cloud.toArray()}>
        <mesh position={[0, 0, 0]}>
          <sphereGeometry args={[0.42, 24, 18]} />
          <meshStandardMaterial color="#e3f2ff" roughness={0.95} />
        </mesh>
        <mesh position={[0.42, -0.08, 0.05]}>
          <sphereGeometry args={[0.32, 22, 16]} />
          <meshStandardMaterial color="#f4faff" roughness={0.95} />
        </mesh>
        <mesh position={[-0.4, -0.1, 0.02]}>
          <sphereGeometry args={[0.28, 22, 16]} />
          <meshStandardMaterial color="#cfe8ff" roughness={0.95} />
        </mesh>
        <mesh position={[0.06, -0.18, 0.22]}>
          <sphereGeometry args={[0.3, 22, 16]} />
          <meshStandardMaterial color="#e9f5ff" roughness={0.95} />
        </mesh>
      </group>

      {/* pastel thread spool */}
      <group ref={spoolRef} position={basePositions.current.spool.toArray()} rotation={[0, 0, 0.12]}>
        <mesh>
          <cylinderGeometry args={[0.3, 0.3, 0.56, 24]} />
          <meshStandardMaterial color="#b1ecd0" roughness={0.9} />
        </mesh>
        <mesh position={[0, 0.32, 0]}>
          <cylinderGeometry args={[0.36, 0.36, 0.07, 24]} />
          <meshStandardMaterial color="#d3f6e3" roughness={0.85} />
        </mesh>
        <mesh position={[0, -0.32, 0]}>
          <cylinderGeometry args={[0.36, 0.36, 0.07, 24]} />
          <meshStandardMaterial color="#d3f6e3" roughness={0.85} />
        </mesh>
      </group>

      {/* one vivid iris accent object */}
      <mesh ref={ringRef} position={[2.75, 3.35, -1.2]} rotation={[Math.PI / 2.4, 0, 0]}>
        <torusGeometry args={[0.3, 0.105, 18, 40]} />
        <meshStandardMaterial color="#0069e0" roughness={0.35} />
      </mesh>
      <mesh position={[2.05, 0.42, 2.6]}>
        <sphereGeometry args={[0.18, 20, 16]} />
        <meshStandardMaterial color="#ffe391" roughness={0.85} />
      </mesh>
      <mesh position={[-2.55, 0.36, 2.5]}>
        <sphereGeometry args={[0.22, 20, 16]} />
        <meshStandardMaterial color="#ffd1b8" roughness={0.85} />
      </mesh>
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Scene                                                                     */
/* ------------------------------------------------------------------------- */

/**
 * Pauses the continuous idle animation while the canvas is far outside the
 * viewport so the WebGL scene doesn't burn GPU/CPU behind the rest of the
 * workspace. Rendering resumes as soon as the loom scrolls back into view.
 */
function SceneVisibility({ onChange }: { onChange: (visible: boolean) => void }) {
  const gl = useThree((state) => state.gl);
  useEffect(() => {
    const canvas = gl.domElement;
    const target = canvas.parentElement ?? canvas;
    if (typeof IntersectionObserver === "undefined") {
      onChange(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) onChange(entry.isIntersecting);
      },
      { rootMargin: "200px 0px" },
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, [gl, onChange]);
  return null;
}

function VisibilityInvalidator({ visible }: { visible: boolean }) {
  const invalidate = useThree((state) => state.invalidate);
  useEffect(() => {
    if (visible) invalidate();
  }, [visible, invalidate]);
  return null;
}

function SceneContent(props: LoomSceneProps & { active: boolean }) {
  const { model, matrix, rows, columns, reducedMotion, active } = props;
  return (
    <>
      <LoomFrame />
      <ShaftRig model={model} reducedMotion={reducedMotion} active={active} />
      <WarpStrands
        model={model}
        matrix={matrix}
        columns={columns}
        reducedMotion={reducedMotion}
        active={active}
      />
      <ReedRig model={model} reducedMotion={reducedMotion} active={active} />
      <FabricPlane model={model} matrix={matrix} rows={rows} columns={columns} />
      <WeftAndShuttle model={model} reducedMotion={reducedMotion} active={active} />
      <FloatingAccents reducedMotion={reducedMotion} active={active} />
    </>
  );
}

export default function Loom3DScene(props: LoomSceneProps) {
  const { onContextLost, reducedMotion, viewRequest } = props;
  const [sceneVisible, setSceneVisible] = useState(false);
  const softwareRenderer = useMemo(() => isSoftwareWebGL(), []);
  const handleVisibility = useCallback((visible: boolean) => setSceneVisible(visible), []);
  const handleCreated = useCallback(
    ({ gl }: { gl: THREE.WebGLRenderer }) => {
      const canvas = gl.domElement;
      canvas.addEventListener(
        "webglcontextlost",
        (event) => {
          event.preventDefault();
          onContextLost?.();
        },
        false,
      );
    },
    [onContextLost],
  );

  return (
    <Canvas
      frameloop="demand"
      dpr={softwareRenderer ? 0.75 : [1, 1.75]}
      gl={{
        antialias: !softwareRenderer,
        alpha: true,
        powerPreference: "high-performance",
      }}
      camera={{ position: [4.8, 3.5, 6.6], fov: 36, near: 0.1, far: 60 }}
      onCreated={handleCreated}
      style={{ width: "100%", height: "100%" }}
    >
      <color attach="background" args={["#f1f8ff"]} />
      <ambientLight intensity={0.95} />
      <hemisphereLight args={["#ffffff", "#dbe9ff", 0.5]} />
      <directionalLight position={[4.5, 7.5, 5]} intensity={1.45} color="#fff7ec" />
      <directionalLight position={[-5, 3.5, -3.5]} intensity={0.45} color="#d7e8ff" />
      <SceneVisibility onChange={handleVisibility} />
      <VisibilityInvalidator visible={sceneVisible} />
      <SceneContent {...props} active={sceneVisible} />
      <CameraRig viewRequest={viewRequest} reducedMotion={reducedMotion} />
    </Canvas>
  );
}

export { isShaftRaised };
