import { OrbitControls } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useCallback, useEffect, useMemo, useRef, useState, type ComponentRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

import { inkFor, resolveCssColour } from "../../lib/colour";
import { clamp, isShaftRaised, type MatrixData } from "../../lib/matrix";
import type { LoomVisualModel } from "./loomModel";

export type CameraPreset =
  | "default"
  | "front"
  | "top"
  | "side"
  | "cloth"
  | "orbit-left"
  | "orbit-right"
  | "orbit-up"
  | "orbit-down"
  | "zoom-in"
  | "zoom-out";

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
  autoRotate?: boolean;
  onContextLost?: () => void;
}

/* ------------------------------------------------------------------------- */
/* Layout constants                                                          */
/* ------------------------------------------------------------------------- */

const WARP_HALF = 1.55;
const WARP_SPAN = WARP_HALF * 2;
const CLOTH_HALF = 1.56;
const MAX_VISIBLE_ENDS = 48;
/** Software WebGL renders at native 1x CSS resolution (hardware goes up to 1.75x). */
const SOFTWARE_RENDER_DPR = 1;

const FRAME_X = 2.14;
const FRONT_Z = 2.62;
const BACK_Z = -2.62;
const WARP_BEAM_Y = 2.02;
const WARP_BEAM_Z = -2.48;
const CLOTH_BEAM_Y = 0.95;
const CLOTH_BEAM_Z = 2.52;
const BACK_REST_Y = 1.92;
const BACK_REST_Z = -1.35;
const FELL_Y = 1.3;
const FELL_Z = 1.27;

const SHAFT_BASE_Y = 1.78;
const SHAFT_TRAVEL = 0.34;
const SHAFT_FRAME_HALF = 0.56;
const HARNESS_RAIL_Y = 3.06;
const CORD_X = 1.45;

const BEATER_PIVOT: [number, number, number] = [0, 3.95, 0.68];
const BEATER_REST = -0.052;
const BEATER_BEAT = -0.21;

const TREADLE_PIVOT_Y = 0.33;
const TREADLE_PIVOT_Z = 1.16;
const TREADLE_LENGTH = 1.32;
const TREADLE_REST = 0.145;
const TREADLE_PRESS = 0.085;

const SHUTTLE_REST = new THREE.Vector3(0.42, 1.365, 1.98);
const SHUTTLE_REST_YAW = -0.42;
const SHUTTLE_REST_ROLL = 0.06;
const SHUTTLE_TRACK_Y = 1.56;
const SHUTTLE_TRACK_Z = 0.6;

type Vec3 = [number, number, number];

/**
 * Software WebGL (SwiftShader, llvmpipe) can render the same detailed scene as
 * hardware GPUs at a native 1x CSS pixel ratio, holding the 30 FPS degraded
 * floor without the blurry sub-native resolution used previously. Hardware
 * GPUs render up to 1.75x with MSAA.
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

/* ------------------------------------------------------------------------- */
/* Small math helpers                                                        */
/* ------------------------------------------------------------------------- */

const UP = new THREE.Vector3(0, 1, 0);
const X_AXIS = new THREE.Vector3(1, 0, 0);
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _mid = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _matrix = new THREE.Matrix4();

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
  const preview = matrix?.previewCells?.[0]?.[Math.min(endIndex, Math.max(0, columns - 1))];
  const raw = preview?.warp_colour ?? preview?.warp_color;
  return resolveCssColour(raw) ?? "#efe2cc";
}

function weftColour(
  matrix: MatrixData | null,
  model: LoomVisualModel,
  rows: number,
  columns: number,
): string {
  const rowCount = Math.max(1, matrix?.rows ?? rows ?? 1);
  const row = clamp(model.currentPick, 0, rowCount - 1);
  const cell = matrix?.previewCells?.[row]?.[0];
  const raw = cell?.weft_colour ?? cell?.weft_color;
  const resolved = resolveCssColour(raw);
  if (resolved) return resolved;
  void columns;
  return "#e6d5b8";
}

function clothFill(model: LoomVisualModel): number {
  const total = Math.max(1, model.totalPicks);
  return clamp(model.committedCount / total, 0, 1);
}

function rollRadiusFor(model: LoomVisualModel): number {
  return 0.175 + 0.16 * clothFill(model);
}

function shaftSpacing(count: number): number {
  if (count <= 1) return 0;
  return Math.max(0.065, Math.min(0.22, 1.22 / (count - 1)));
}

function shaftZ(index: number, count: number): number {
  if (count <= 1) return -0.36;
  const spacing = shaftSpacing(count);
  const span = spacing * (count - 1);
  return -0.36 - span / 2 + index * spacing;
}

function cellColour(
  matrix: MatrixData | null,
  fabricRows: number[][],
  pickIndex: number,
  columnIndex: number,
  rows: number,
  columns: number,
): string {
  const rowCount = Math.max(1, matrix?.rows ?? rows ?? 1);
  const colCount = Math.max(1, matrix?.columns ?? columns ?? 1);
  const previewRow = matrix?.previewCells?.[pickIndex % rowCount];
  const preview = previewRow?.[columnIndex % colCount];
  const raw = preview?.colour ?? preview?.color;
  const resolved = resolveCssColour(raw);
  if (resolved) return resolved;
  const binary =
    fabricRows[pickIndex]?.[columnIndex] ??
    matrix?.cells[pickIndex % rowCount]?.[columnIndex % colCount] ??
    0;
  return binary ? "#181d27" : "#cce7ff";
}

function cellBinary(
  matrix: MatrixData | null,
  fabricRows: number[][],
  pickIndex: number,
  columnIndex: number,
  rows: number,
  columns: number,
): number {
  const rowCount = Math.max(1, matrix?.rows ?? rows ?? 1);
  const colCount = Math.max(1, matrix?.columns ?? columns ?? 1);
  return (
    fabricRows[pickIndex]?.[columnIndex] ??
    matrix?.cells[pickIndex % rowCount]?.[columnIndex % colCount] ??
    0
  );
}

/* ------------------------------------------------------------------------- */
/* Deterministic canvas textures                                             */
/* ------------------------------------------------------------------------- */

function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function createCanvas(width: number, height: number): {
  canvas: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
} | null {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  let ctx: CanvasRenderingContext2D | null = null;
  try {
    ctx = canvas.getContext("2d");
  } catch {
    ctx = null;
  }
  if (!ctx) return null;
  return { canvas, ctx };
}

function createWoodTexture(): THREE.CanvasTexture | null {
  const size = 256;
  const created = createCanvas(size, size);
  if (!created) return null;
  const { canvas, ctx } = created;
  const rand = mulberry32(2026);
  ctx.fillStyle = "#efe1cb";
  ctx.fillRect(0, 0, size, size);

  // Broad warm figure in the grain.
  for (let index = 0; index < 9; index += 1) {
    const x = rand() * size;
    const width = size * (0.03 + rand() * 0.09);
    ctx.fillStyle =
      rand() > 0.5
        ? `rgba(126, 82, 42, ${0.035 + rand() * 0.05})`
        : `rgba(255, 246, 228, ${0.05 + rand() * 0.06})`;
    ctx.fillRect(x, 0, width, size);
  }

  // Fine wavy grain running along V.
  const lines = 150;
  for (let index = 0; index < lines; index += 1) {
    let x = rand() * size;
    let drift = (rand() - 0.5) * 0.5;
    ctx.strokeStyle =
      rand() > 0.34
        ? `rgba(92, 58, 28, ${0.05 + rand() * 0.15})`
        : `rgba(255, 240, 214, ${0.06 + rand() * 0.12})`;
    ctx.lineWidth = 0.55 + rand() * 1.35;
    ctx.beginPath();
    ctx.moveTo(x, 0);
    for (let y = 0; y <= size; y += 8) {
      x += drift + (rand() - 0.5) * 1.3;
      drift *= 0.92;
      ctx.lineTo(x, y);
    }
    ctx.stroke();
  }

  // A couple of small knots.
  for (let knot = 0; knot < 2; knot += 1) {
    const cx = size * (0.2 + rand() * 0.6);
    const cy = size * (0.15 + rand() * 0.7);
    for (let ring = 5; ring >= 1; ring -= 1) {
      ctx.strokeStyle = `rgba(84, 52, 24, ${0.05 + (6 - ring) * 0.022})`;
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.ellipse(cx, cy, ring * 2.4, ring * 1.35, 0.25, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}

function createWarpRollTexture(): THREE.CanvasTexture | null {
  const size = 128;
  const created = createCanvas(size, size);
  if (!created) return null;
  const { canvas, ctx } = created;
  const rand = mulberry32(514);
  ctx.fillStyle = "#e6dac2";
  ctx.fillRect(0, 0, size, size);
  for (let y = 0; y < size; y += 1) {
    const wave = Math.sin(y * 0.72) * 0.5 + 0.5;
    const alpha = 0.08 + rand() * 0.22;
    ctx.fillStyle =
      rand() > 0.42
        ? `rgba(255, 249, 235, ${alpha * 0.85})`
        : `rgba(120, 98, 66, ${alpha * 0.7})`;
    ctx.fillRect(0, y, size, 1 + wave * 0.45);
  }
  // Sparse thicker yarn separations.
  for (let y = 0; y < size; y += 4) {
    ctx.fillStyle = "rgba(96, 76, 50, 0.20)";
    ctx.fillRect(0, y, size, 1);
    ctx.fillStyle = "rgba(255, 252, 242, 0.24)";
    ctx.fillRect(0, y + 1, size, 1);
  }
  // Faint twist dashes.
  for (let index = 0; index < 140; index += 1) {
    const x = rand() * size;
    const y = rand() * size;
    ctx.fillStyle =
      rand() > 0.5 ? "rgba(255, 250, 240, 0.20)" : "rgba(105, 82, 54, 0.18)";
    ctx.fillRect(x, y, 2 + rand() * 4, 1);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}

function createFloorTexture(): THREE.CanvasTexture | null {
  const size = 512;
  const created = createCanvas(size, size);
  if (!created) return null;
  const { canvas, ctx } = created;
  const rand = mulberry32(7719);
  const pxPerWorld = size / 18;
  const wx = (x: number) => (x + 9) * pxPerWorld;
  const wz = (z: number) => (z + 9) * pxPerWorld;

  // Light studio floor pool. It is deliberately translucent so the paper
  // stage behind the canvas also shows through on bone or tinted surfaces.
  const pool = ctx.createRadialGradient(
    wx(-0.3),
    wz(0.15),
    size * 0.02,
    wx(-0.3),
    wz(0.15),
    size * 0.43,
  );
  pool.addColorStop(0, "rgba(253, 251, 247, 0.9)");
  pool.addColorStop(0.34, "rgba(249, 246, 241, 0.7)");
  pool.addColorStop(0.66, "rgba(243, 239, 233, 0.34)");
  pool.addColorStop(1, "rgba(238, 234, 227, 0)");
  ctx.fillStyle = pool;
  ctx.fillRect(0, 0, size, size);

  // Soft bounce from the upper-right key light onto the studio floor.
  const warm = ctx.createRadialGradient(
    wx(2.6),
    wz(2.2),
    0,
    wx(2.6),
    wz(2.2),
    size * 0.31,
  );
  warm.addColorStop(0, "rgba(255, 252, 246, 0.22)");
  warm.addColorStop(1, "rgba(255, 252, 246, 0)");
  ctx.fillStyle = warm;
  ctx.fillRect(0, 0, size, size);

  // Faint floor grain / scuffs.
  for (let index = 0; index < 150; index += 1) {
    const x = rand() * size;
    const y = rand() * size;
    ctx.fillStyle =
      rand() > 0.48
        ? `rgba(255, 253, 248, ${0.04 + rand() * 0.04})`
        : `rgba(112, 97, 78, ${0.012 + rand() * 0.018})`;
    ctx.fillRect(x, y, 2 + rand() * 16, 1 + rand() * 2);
  }

  const softEllipse = (
    worldX: number,
    worldZ: number,
    radiusX: number,
    radiusZ: number,
    alpha: number,
  ) => {
    const cx = wx(worldX);
    const cy = wz(worldZ);
    const rx = radiusX * pxPerWorld;
    const ry = radiusZ * pxPerWorld;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(1, ry / rx);
    const gradient = ctx.createRadialGradient(0, 0, 0, 0, 0, rx);
    gradient.addColorStop(0, `rgba(86, 75, 62, ${alpha})`);
    gradient.addColorStop(0.5, `rgba(86, 75, 62, ${alpha * 0.62})`);
    gradient.addColorStop(1, "rgba(86, 75, 62, 0)");
    ctx.fillStyle = gradient;
    ctx.beginPath();
    ctx.arc(0, 0, rx, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  };

  // The same shadow map as before, scaled for a bright studio cyclorama so
  // the loom stays grounded without a dark slab under it.
  const shadowScale = 0.18;
  // Cast shadow toward back-left from the upper-right key light.
  softEllipse(-1.2, -0.9, 4.3, 3.1, 0.38 * shadowScale);
  softEllipse(-2.5, -1.9, 3.5, 2.1, 0.25 * shadowScale);
  softEllipse(-3.5, -2.8, 2.4, 1.5, 0.15 * shadowScale);
  // Contact shadow under the loom body.
  softEllipse(0.1, 0.05, 3.05, 3.35, 0.68 * shadowScale);
  softEllipse(0, 0.1, 2.15, 2.55, 0.42 * shadowScale);
  // Post feet.
  for (const x of [-FRAME_X, FRAME_X]) {
    for (const z of [BACK_Z, FRONT_Z]) {
      softEllipse(x + 0.1, z + 0.1, 0.55, 0.47, 0.62 * shadowScale);
    }
  }
  // Treadles and cloth beam.
  softEllipse(0, 1.95, 1.75, 0.92, 0.38 * shadowScale);
  softEllipse(0, 2.55, 2.25, 0.62, 0.32 * shadowScale);

  // Fade the floor card into the studio backdrop at its edges.
  ctx.globalCompositeOperation = "destination-in";
  const fade = ctx.createRadialGradient(
    size * 0.5,
    size * 0.5,
    size * 0.2,
    size * 0.5,
    size * 0.5,
    size * 0.48,
  );
  fade.addColorStop(0, "rgba(0, 0, 0, 1)");
  fade.addColorStop(0.7, "rgba(0, 0, 0, 0.9)");
  fade.addColorStop(1, "rgba(0, 0, 0, 0)");
  ctx.fillStyle = fade;
  ctx.fillRect(0, 0, size, size);
  ctx.globalCompositeOperation = "source-over";

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}

function buildFabricTexture(
  model: LoomVisualModel,
  matrix: MatrixData | null,
  rows: number,
  columns: number,
): THREE.CanvasTexture | null {
  const W = 384;
  const H = 512;
  const created = createCanvas(W, H);
  if (!created) return null;
  const { canvas, ctx } = created;
  const total = Math.max(1, model.totalPicks, rows);
  const committed = clamp(model.committedCount, 0, total);
  const colCount = Math.max(1, columns);

  // Raw warp future: taut colored warp ends over a dark beam shadow.
  ctx.fillStyle = "#2d241b";
  ctx.fillRect(0, 0, W, H);
  const warpGround = ctx.createLinearGradient(0, 0, 0, H);
  warpGround.addColorStop(0, "rgba(255, 222, 178, 0.07)");
  warpGround.addColorStop(0.55, "rgba(0, 0, 0, 0)");
  warpGround.addColorStop(1, "rgba(0, 0, 0, 0.28)");
  ctx.fillStyle = warpGround;
  ctx.fillRect(0, 0, W, H);

  const threadCount = Math.min(72, Math.max(52, colCount * 6));
  const threadStep = colCount / threadCount;
  const threadW = W / threadCount;
  for (let thread = 0; thread < threadCount; thread += 1) {
    const columnIndex = Math.min(colCount - 1, Math.floor(thread * threadStep));
    const preview = matrix?.previewCells?.[0]?.[columnIndex];
    const raw = preview?.warp_colour ?? preview?.warp_color;
    const colour = resolveCssColour(raw) ?? "#efe2cc";
    const x = (thread + 0.5) * threadW;
    // Each warp end is a twisted yarn with a dark gap between neighbours.
    ctx.strokeStyle = "#1c140d";
    ctx.globalAlpha = 0.9;
    ctx.lineWidth = Math.max(1, threadW * 0.9);
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, H);
    ctx.stroke();
    ctx.strokeStyle = colour;
    ctx.globalAlpha = 0.95;
    ctx.lineWidth = Math.max(1, threadW * 0.46);
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, H);
    ctx.stroke();
    ctx.globalAlpha = 0.38;
    ctx.strokeStyle = "#fff8ea";
    ctx.lineWidth = Math.max(0.6, threadW * 0.16);
    ctx.beginPath();
    ctx.moveTo(x - threadW * 0.1, 0);
    ctx.lineTo(x - threadW * 0.1, H);
    ctx.stroke();
  }
  ctx.globalAlpha = 1;

  // Committed cloth grows from the fell line (top of the texture) toward the beam.
  if (committed > 0) {
    const bandH = H / total;
    const clothH = Math.min(H, bandH * committed);
    const cap = Math.min(160, Math.max(8, colCount));
    const colStep = colCount / cap;
    const cellW = W / cap;
    const step = Math.max(1, Math.ceil(committed / 400));

    for (let band = 0; band < committed; band += step) {
      const y0 = band * bandH;
      const y1 = Math.min(clothH, (band + step) * bandH) + 0.6;
      const hBand = Math.max(0.7, y1 - y0);
      const pickIndex = clamp(committed - 1 - band, 0, Math.max(0, model.fabricRows.length - 1));
      for (let c = 0; c < cap; c += 1) {
        const columnIndex = Math.min(colCount - 1, Math.round(c * colStep));
        const colour = cellColour(matrix, model.fabricRows, pickIndex, columnIndex, rows, columns);
        const x0 = c * cellW;
        ctx.fillStyle = colour;
        ctx.fillRect(x0, y0, cellW + 1.1, hBand);
        if (hBand >= 5 && cellW >= 3.2) {
          const binary = cellBinary(
            matrix,
            model.fabricRows,
            pickIndex,
            columnIndex,
            rows,
            columns,
          );
          const darkYarn = inkFor(colour) === "#ffffff";
          if (binary) {
            // Warp float: vertical yarn sheen across the pick.
            const grad = ctx.createLinearGradient(x0, 0, x0 + cellW, 0);
            grad.addColorStop(0, darkYarn ? "rgba(0,0,0,0.12)" : "rgba(0,0,0,0.08)");
            grad.addColorStop(
              0.46,
              darkYarn ? "rgba(255,255,255,0.20)" : "rgba(255,255,255,0.24)",
            );
            grad.addColorStop(1, darkYarn ? "rgba(255,255,255,0.03)" : "rgba(0,0,0,0.10)");
            ctx.fillStyle = grad;
            ctx.fillRect(x0, y0, cellW, hBand);
          } else {
            // Weft float: horizontal yarn rib.
            ctx.fillStyle = darkYarn ? "rgba(255,255,255,0.08)" : "rgba(0,0,0,0.08)";
            ctx.fillRect(x0, y0 + hBand * 0.38, cellW, hBand * 0.3);
            ctx.fillStyle = darkYarn ? "rgba(0,0,0,0.08)" : "rgba(255,255,255,0.16)";
            ctx.fillRect(x0, y0 + hBand * 0.74, cellW, Math.max(0.8, hBand * 0.12));
          }
        }
      }
      if (hBand >= 3) {
        ctx.fillStyle = band % 2 === 0 ? "rgba(255, 248, 230, 0.09)" : "rgba(0, 0, 0, 0.07)";
        ctx.fillRect(0, y0, W, Math.max(0.8, hBand * 0.16));
      }
    }

    // Fine woven texture overlay, clipped to the committed cloth.
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, W, clothH);
    ctx.clip();
    const ribs = 52;
    ctx.strokeStyle = "rgba(0, 0, 0, 0.06)";
    ctx.lineWidth = 1;
    for (let index = 1; index < ribs; index += 1) {
      const x = (index / ribs) * W + 0.5;
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, clothH);
      ctx.stroke();
    }
    ctx.strokeStyle = "rgba(255, 250, 238, 0.05)";
    for (let index = 0; index < ribs; index += 1) {
      const x = (index / ribs) * W + 1.5;
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, clothH);
      ctx.stroke();
    }
    const ridgeStep = 3;
    ctx.strokeStyle = "rgba(0, 0, 0, 0.055)";
    for (let y = ridgeStep; y < clothH; y += ridgeStep) {
      ctx.beginPath();
      ctx.moveTo(0, y + 0.5);
      ctx.lineTo(W, y + 0.5);
      ctx.stroke();
    }
    // Selvedges.
    const selvedge = Math.max(4, W * 0.018);
    const left = ctx.createLinearGradient(0, 0, selvedge, 0);
    left.addColorStop(0, "rgba(20, 12, 6, 0.4)");
    left.addColorStop(1, "rgba(20, 12, 6, 0)");
    ctx.fillStyle = left;
    ctx.fillRect(0, 0, selvedge, clothH);
    const right = ctx.createLinearGradient(W - selvedge, 0, W, 0);
    right.addColorStop(0, "rgba(20, 12, 6, 0)");
    right.addColorStop(1, "rgba(20, 12, 6, 0.4)");
    ctx.fillStyle = right;
    ctx.fillRect(W - selvedge, 0, selvedge, clothH);

    if (committed < total) {
      // Soft leading edge of the woven cloth.
      ctx.strokeStyle = "rgba(255, 243, 224, 0.5)";
      ctx.lineWidth = Math.max(1, H / 380);
      ctx.beginPath();
      ctx.moveTo(0, Math.max(0.5, clothH - 1));
      ctx.lineTo(W, Math.max(0.5, clothH - 1));
      ctx.stroke();
      ctx.strokeStyle = "rgba(10, 7, 4, 0.45)";
      ctx.beginPath();
      ctx.moveTo(0, Math.min(H - 0.5, clothH + 1));
      ctx.lineTo(W, Math.min(H - 0.5, clothH + 1));
      ctx.stroke();
    }
    ctx.restore();
  }

  if (model.fabricStatus === "failed") {
    ctx.strokeStyle = "rgba(190, 45, 30, 0.42)";
    ctx.lineWidth = 6;
    for (let offset = -H; offset < W + H; offset += 30) {
      ctx.beginPath();
      ctx.moveTo(offset, 0);
      ctx.lineTo(offset + H, H);
      ctx.stroke();
    }
    ctx.strokeStyle = "#c03426";
    ctx.lineWidth = 10;
    ctx.strokeRect(5, 5, W - 10, H - 10);
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}

function buildClothRollTexture(
  model: LoomVisualModel,
  matrix: MatrixData | null,
  rows: number,
  columns: number,
): THREE.CanvasTexture | null {
  const committed = clamp(
    model.committedCount,
    0,
    Math.max(1, model.totalPicks, rows),
  );
  if (committed <= 0) return null;
  const size = 128;
  const created = createCanvas(size, size);
  if (!created) return null;
  const { canvas, ctx } = created;
  const colCount = Math.max(1, columns);
  const steps = Math.ceil(size / 2);
  for (let xi = 0; xi < steps; xi += 1) {
    const x0 = xi * 2;
    const pickIndex = clamp(
      committed - 1 - Math.floor((xi / steps) * committed),
      0,
      committed - 1,
    );
    for (let yi = 0; yi < steps; yi += 1) {
      const y0 = yi * 2;
      const columnIndex = Math.round((1 - y0 / Math.max(1, size - 1)) * (colCount - 1));
      ctx.fillStyle = cellColour(matrix, model.fabricRows, pickIndex, columnIndex, rows, columns);
      ctx.fillRect(x0, y0, 2.2, 2.2);
    }
  }
  // Weave ribs and sheen wrapped around the roll.
  ctx.globalAlpha = 0.1;
  ctx.strokeStyle = "#fff7e8";
  ctx.lineWidth = 1;
  for (let x = 2; x < size; x += 4) {
    ctx.beginPath();
    ctx.moveTo(x + 0.5, 0);
    ctx.lineTo(x + 0.5, size);
    ctx.stroke();
  }
  ctx.strokeStyle = "#050403";
  for (let y = 2; y < size; y += 4) {
    ctx.beginPath();
    ctx.moveTo(0, y + 0.5);
    ctx.lineTo(size, y + 0.5);
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = THREE.RepeatWrapping;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}

/* ------------------------------------------------------------------------- */
/* Merged geometry helpers                                                   */
/* ------------------------------------------------------------------------- */

function rotateGrainUv(geometry: THREE.BufferGeometry): void {
  const uv = geometry.getAttribute("uv") as THREE.BufferAttribute | undefined;
  if (!uv) return;
  for (let index = 0; index < uv.count; index += 1) {
    const u = uv.getX(index);
    const v = uv.getY(index);
    uv.setXY(index, v, u);
  }
  uv.needsUpdate = true;
}

function boxPart(
  width: number,
  height: number,
  depth: number,
  pos: Vec3,
  rot?: Vec3,
): THREE.BufferGeometry {
  const geometry = new THREE.BoxGeometry(width, height, depth);
  if (width > height * 1.15 || depth > height * 1.15) rotateGrainUv(geometry);
  if (rot) {
    geometry.rotateX(rot[0]);
    geometry.rotateY(rot[1]);
    geometry.rotateZ(rot[2]);
  }
  geometry.translate(pos[0], pos[1], pos[2]);
  return geometry;
}

function cylPart(
  radiusTop: number,
  radiusBottom: number,
  height: number,
  radialSegments: number,
  pos: Vec3,
  rot?: Vec3,
): THREE.BufferGeometry {
  const geometry = new THREE.CylinderGeometry(
    radiusTop,
    radiusBottom,
    height,
    radialSegments,
    1,
    false,
  );
  if (rot) {
    geometry.rotateX(rot[0]);
    geometry.rotateY(rot[1]);
    geometry.rotateZ(rot[2]);
  }
  geometry.translate(pos[0], pos[1], pos[2]);
  return geometry;
}

function torusPart(
  radius: number,
  tube: number,
  radialSegments: number,
  tubularSegments: number,
  pos: Vec3,
  rot?: Vec3,
): THREE.BufferGeometry {
  const geometry = new THREE.TorusGeometry(radius, tube, radialSegments, tubularSegments);
  if (rot) {
    geometry.rotateX(rot[0]);
    geometry.rotateY(rot[1]);
    geometry.rotateZ(rot[2]);
  }
  geometry.translate(pos[0], pos[1], pos[2]);
  return geometry;
}

function strutGeometry(a: Vec3, b: Vec3, thickness: number, depth = thickness): THREE.BufferGeometry {
  const start = new THREE.Vector3(a[0], a[1], a[2]);
  const end = new THREE.Vector3(b[0], b[1], b[2]);
  const direction = end.clone().sub(start);
  const length = direction.length();
  const geometry = new THREE.BoxGeometry(thickness, length, depth);
  const quat = new THREE.Quaternion().setFromUnitVectors(UP, direction.normalize());
  geometry.applyQuaternion(quat);
  const mid = start.add(end).multiplyScalar(0.5);
  geometry.translate(mid.x, mid.y, mid.z);
  return geometry;
}

function mergeParts(parts: THREE.BufferGeometry[]): THREE.BufferGeometry {
  const merged = mergeGeometries(parts, false);
  parts.forEach((part) => part.dispose());
  if (!merged) return new THREE.BufferGeometry();
  return merged;
}

function buildFrameGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  const box = (w: number, h: number, d: number, x: number, y: number, z: number, rot?: Vec3) =>
    parts.push(boxPart(w, h, d, [x, y, z], rot));
  const cyl = (r: number, h: number, x: number, y: number, z: number, rot?: Vec3) =>
    parts.push(cylPart(r, r, h, 20, [x, y, z], rot));

  // Corner posts and foot blocks.
  for (const x of [-FRAME_X, FRAME_X]) {
    for (const z of [BACK_Z, FRONT_Z]) {
      box(0.4, 0.15, 0.44, x, 0.075, z);
      box(0.19, 3.95, 0.19, x, 0.15 + 3.95 / 2, z);
    }
  }
  // Top side rails along Z and cross beams along X.
  for (const x of [-FRAME_X, FRAME_X]) box(0.16, 0.17, 5.46, x, 4.08, 0);
  box(4.54, 0.18, 0.2, 0, 4.02, BACK_Z);
  box(4.54, 0.21, 0.23, 0, 4.0, -0.33);
  box(4.54, 0.18, 0.2, 0, 4.02, FRONT_Z);

  // Lower side rails and stretchers.
  for (const x of [-FRAME_X, FRAME_X]) box(0.14, 0.16, 4.95, x, 0.45, 0.05);
  box(4.04, 0.14, 0.16, 0, 0.43, -2.42);
  box(4.04, 0.15, 0.17, 0, 0.36, 2.53);

  // A-frame diagonal side braces.
  for (const x of [-FRAME_X, FRAME_X]) {
    parts.push(strutGeometry([x, 1.08, 1.42], [x, 3.52, -0.54], 0.11, 0.1));
  }

  // Beam bearing blocks.
  for (const x of [-1.88, 1.88]) {
    box(0.2, 0.36, 0.34, x, WARP_BEAM_Y, -2.46);
    box(0.2, 0.32, 0.32, x, CLOTH_BEAM_Y, 2.46);
  }

  // Back-rest support arms.
  for (const x of [-1.96, 1.96]) box(0.32, 0.11, 0.26, x, BACK_REST_Y, BACK_REST_Z);

  // Overhead harness rails and hangers.
  for (const x of [-CORD_X, CORD_X]) {
    box(0.1, 0.11, 1.55, x, HARNESS_RAIL_Y, -0.33);
    box(0.09, 0.84, 0.09, x, 3.56, -0.33);
  }

  // Beater hanger brackets from the side top rails to the pivot axle.
  for (const x of [-FRAME_X, FRAME_X]) box(0.38, 0.14, 0.16, x * 0.935, 4.01, BEATER_PIVOT[2]);
  for (const x of [-1.86, 1.86]) box(0.12, 0.24, 0.14, x, 3.88, BEATER_PIVOT[2]);

  // Warp beam shaft, core and flanges.
  cyl(0.055, 4.28, 0, WARP_BEAM_Y, WARP_BEAM_Z, [0, 0, Math.PI / 2]);
  cyl(0.16, 3.58, 0, WARP_BEAM_Y, WARP_BEAM_Z, [0, 0, Math.PI / 2]);
  for (const x of [-1.74, 1.74]) {
    cyl(0.44, 0.075, x, WARP_BEAM_Y, WARP_BEAM_Z, [0, 0, Math.PI / 2]);
  }

  // Cloth beam shaft, core and flanges.
  cyl(0.05, 4.28, 0, CLOTH_BEAM_Y, CLOTH_BEAM_Z, [0, 0, Math.PI / 2]);
  cyl(0.16, 3.62, 0, CLOTH_BEAM_Y, CLOTH_BEAM_Z, [0, 0, Math.PI / 2]);
  for (const x of [-1.77, 1.77]) {
    cyl(0.28, 0.065, x, CLOTH_BEAM_Y, CLOTH_BEAM_Z, [0, 0, Math.PI / 2]);
  }

  // Treadle support stands and pivot rail.
  for (const x of [-1.32, 1.32]) box(0.11, 0.28, 0.16, x, 0.14, TREADLE_PIVOT_Z);
  box(2.78, 0.075, 0.085, 0, 0.277, TREADLE_PIVOT_Z);

  return mergeParts(parts);
}

function buildBeechGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  // Back-rest roller that carries the warp off the back beam.
  parts.push(
    cylPart(0.065, 0.065, 3.7, 20, [0, BACK_REST_Y + 0.02, BACK_REST_Z], [0, 0, Math.PI / 2]),
  );
  return mergeParts(parts);
}

function buildWalnutGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  const wheelX = 2.4;
  const wheelY = WARP_BEAM_Y;
  const wheelZ = WARP_BEAM_Z;
  // Warp beam handwheel, spokes and handle.
  parts.push(torusPart(0.25, 0.032, 8, 28, [wheelX, wheelY, wheelZ], [0, Math.PI / 2, 0]));
  parts.push(boxPart(0.04, 0.47, 0.055, [wheelX, wheelY, wheelZ]));
  parts.push(boxPart(0.04, 0.055, 0.47, [wheelX, wheelY, wheelZ]));
  parts.push(cylPart(0.072, 0.072, 0.1, 16, [wheelX, wheelY, wheelZ], [0, 0, Math.PI / 2]));
  parts.push(
    cylPart(0.026, 0.026, 0.16, 10, [wheelX + 0.07, wheelY + 0.21, wheelZ], [0, 0, Math.PI / 2]),
  );
  // Cloth beam crank knob.
  parts.push(cylPart(0.05, 0.05, 0.17, 14, [2.59, 1.265, CLOTH_BEAM_Z], [0, 0, Math.PI / 2]));
  return mergeParts(parts);
}

function buildSteelGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  // Beater pivot axle.
  parts.push(cylPart(0.04, 0.04, 4.16, 16, [0, BEATER_PIVOT[1], BEATER_PIVOT[2]], [0, 0, Math.PI / 2]));
  // Warp beam handwheel shaft.
  parts.push(cylPart(0.05, 0.05, 0.42, 14, [2.31, WARP_BEAM_Y, WARP_BEAM_Z], [0, 0, Math.PI / 2]));
  // Cloth beam crank shaft and arm.
  parts.push(cylPart(0.038, 0.038, 0.46, 14, [2.37, CLOTH_BEAM_Y, CLOTH_BEAM_Z], [0, 0, Math.PI / 2]));
  parts.push(boxPart(0.05, 0.34, 0.06, [2.59, 1.1, CLOTH_BEAM_Z]));
  return mergeParts(parts);
}

function buildBrassGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  // Brace bolts on the outer post faces.
  for (const x of [-FRAME_X - 0.105, FRAME_X + 0.105]) {
    parts.push(cylPart(0.046, 0.046, 0.05, 12, [x, 1.08, 1.42], [0, 0, Math.PI / 2]));
    parts.push(cylPart(0.046, 0.046, 0.05, 12, [x, 3.52, -0.54], [0, 0, Math.PI / 2]));
    parts.push(cylPart(0.07, 0.07, 0.04, 16, [x, WARP_BEAM_Y, WARP_BEAM_Z], [0, 0, Math.PI / 2]));
    parts.push(cylPart(0.07, 0.07, 0.04, 16, [x, CLOTH_BEAM_Y, CLOTH_BEAM_Z], [0, 0, Math.PI / 2]));
  }
  return mergeParts(parts);
}

function buildClothGeometry(rollRadius: number): THREE.BufferGeometry {
  const steps = 16;
  const endTop = CLOTH_BEAM_Y + Math.max(0.17, rollRadius) + 0.014;
  const endZ = 2.46;
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  for (let index = 0; index <= steps; index += 1) {
    const t = index / steps;
    const z = FELL_Z + (endZ - FELL_Z) * t;
    const sag = Math.sin(t * Math.PI) * 0.012;
    const y = FELL_Y + (endTop - FELL_Y) * t - sag;
    const v = 1 - t;
    positions.push(-CLOTH_HALF, y, z, CLOTH_HALF, y, z);
    uvs.push(0, v, 1, v);
    if (index < steps) {
      const a = index * 2;
      indices.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

/* ------------------------------------------------------------------------- */
/* Camera rig + controls                                                     */
/* ------------------------------------------------------------------------- */

const DEFAULT_TARGET = new THREE.Vector3(0, 1.95, 0.05);
const VIEW_FOV = 34;
const VIEW_MARGIN_X = 0.91;
const VIEW_MARGIN_Y = 0.86;

/**
 * World-space landmarks of the loom's full silhouette (posts, top beams,
 * handwheel, cloth roll, treadle tips). The camera is fitted against these
 * points so the whole loom stays framed at any stage aspect ratio.
 */
const FRAMING_POINTS: THREE.Vector3[] = (() => {
  const points: THREE.Vector3[] = [];
  const add = (x: number, y: number, z: number) => points.push(new THREE.Vector3(x, y, z));
  for (const x of [-FRAME_X, FRAME_X]) {
    for (const z of [BACK_Z, FRONT_Z]) {
      for (const dx of [-0.24, 0.24]) {
        for (const dz of [-0.24, 0.24]) add(x + dx, 0, z + dz);
      }
      for (const dx of [-0.12, 0.12]) {
        for (const dz of [-0.12, 0.12]) add(x + dx, 4.22, z + dz);
      }
    }
  }
  for (const z of [BACK_Z, -0.33, FRONT_Z]) {
    for (const x of [-2.3, 2.3]) {
      for (const y of [3.9, 4.26]) add(x, y, z);
    }
  }
  // Warp beam handwheel.
  for (const x of [2.34, 2.68]) {
    for (const y of [1.72, 2.32]) {
      for (const z of [-2.77, -2.2]) add(x, y, z);
    }
  }
  // Cloth beam crank.
  for (const x of [2.54, 2.69]) {
    for (const y of [0.9, 1.34]) {
      for (const z of [2.44, 2.61]) add(x, y, z);
    }
  }
  // Warp roll and its flanges.
  for (const x of [-1.8, 1.8]) {
    for (const y of [1.55, 2.49]) {
      for (const z of [-2.92, -2.04]) add(x, y, z);
    }
  }
  // Woven cloth roll over the cloth beam (max roll radius).
  for (const x of [-1.62, 1.62]) {
    for (const y of [0.56, 1.38]) {
      for (const z of [2.12, 2.9]) add(x, y, z);
    }
  }
  // Treadle tips.
  for (const x of [-0.65, 0.65]) {
    for (const z of [TREADLE_PIVOT_Z, TREADLE_PIVOT_Z + TREADLE_LENGTH]) {
      for (const y of [0.04, 0.38]) add(x, y, z);
    }
  }
  // Front lower stretcher.
  for (const x of [-2.05, 2.05]) {
    add(x, 0.28, 2.63);
    add(x, 0.46, 2.63);
  }
  return points;
})();

const PRESET_DIRECTIONS: Record<
  Exclude<CameraPreset, "zoom-in" | "zoom-out" | "orbit-left" | "orbit-right" | "orbit-up" | "orbit-down">,
  THREE.Vector3
> = {
  // Slight three-quarter front view: shows the cloth and shuttle clearly while
  // the near post stays clear of the woven panel.
  default: new THREE.Vector3(0.38, 0.3, 0.87).normalize(),
  front: new THREE.Vector3(0, 0.15, 1).normalize(),
  top: new THREE.Vector3(0.001, 1, 0.18).normalize(),
  side: new THREE.Vector3(1, 0.19, 0.02).normalize(),
  cloth: new THREE.Vector3(0.24, 0.34, 0.9).normalize(),
};

/** Close-up framing around the woven cloth, fell line and shuttle race. */
const CLOTH_TARGET = new THREE.Vector3(0, 1.28, 1.42);
const CLOTH_POINTS: THREE.Vector3[] = (() => {
  const points: THREE.Vector3[] = [];
  const add = (x: number, y: number, z: number) => points.push(new THREE.Vector3(x, y, z));
  for (const x of [-1.62, 1.62]) {
    for (const y of [0.66, 1.72]) {
      for (const z of [0.86, 2.5]) add(x, y, z);
    }
  }
  for (const x of [-1.7, 1.7]) add(x, 1.58, 0.45);
  return points;
})();

const _fitCamera = new THREE.PerspectiveCamera(VIEW_FOV, 1, 0.1, 100);
const _fitPoint = new THREE.Vector3();
const _fitRight = new THREE.Vector3();
const _fitUp = new THREE.Vector3();

/**
 * Finds a camera distance/offset that frames the entire loom inside the
 * current aspect ratio, then re-centres the projected silhouette on the
 * target. This keeps the full frame (and floor shadow) visible in wide desktop
 * stages and narrow mobile stages alike.
 */
function fitPreset(
  direction: THREE.Vector3,
  aspect: number,
  fovDeg: number,
  framingPoints: THREE.Vector3[] = FRAMING_POINTS,
  baseTarget: THREE.Vector3 = DEFAULT_TARGET,
): { position: THREE.Vector3; target: THREE.Vector3 } {
  const target = baseTarget.clone();
  _fitCamera.fov = fovDeg;
  _fitCamera.aspect = aspect;
  let distance = 12;

  for (let pass = 0; pass < 3; pass += 1) {
    let low = 3.2;
    let high = 40;
    for (let step = 0; step < 26; step += 1) {
      const mid = (low + high) / 2;
      _fitCamera.position.copy(target).addScaledVector(direction, mid);
      _fitCamera.lookAt(target);
      _fitCamera.updateMatrixWorld();
      _fitCamera.updateProjectionMatrix();
      let fits = true;
      for (const point of framingPoints) {
        _fitPoint.copy(point).project(_fitCamera);
        if (
          Math.abs(_fitPoint.x) > VIEW_MARGIN_X ||
          Math.abs(_fitPoint.y) > VIEW_MARGIN_Y
        ) {
          fits = false;
          break;
        }
      }
      if (fits) high = mid;
      else low = mid;
    }
    distance = high;

    _fitCamera.position.copy(target).addScaledVector(direction, distance);
    _fitCamera.lookAt(target);
    _fitCamera.updateMatrixWorld();
    _fitCamera.updateProjectionMatrix();
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const point of framingPoints) {
      _fitPoint.copy(point).project(_fitCamera);
      if (_fitPoint.x < minX) minX = _fitPoint.x;
      if (_fitPoint.x > maxX) maxX = _fitPoint.x;
      if (_fitPoint.y < minY) minY = _fitPoint.y;
      if (_fitPoint.y > maxY) maxY = _fitPoint.y;
    }
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    if (Math.abs(cx) < 0.008 && Math.abs(cy) < 0.008) break;
    const halfH = Math.tan((fovDeg * Math.PI) / 360) * distance;
    const halfW = halfH * aspect;
    _fitRight.setFromMatrixColumn(_fitCamera.matrixWorld, 0);
    _fitUp.setFromMatrixColumn(_fitCamera.matrixWorld, 1);
    target.addScaledVector(_fitRight, cx * halfW).addScaledVector(_fitUp, cy * halfH);
  }

  return {
    position: target.clone().addScaledVector(direction, distance),
    target,
  };
}

const _orbitSpherical = new THREE.Spherical();

function resolveView(
  preset: CameraPreset,
  aspect: number,
  currentPosition: THREE.Vector3,
  currentTarget: THREE.Vector3,
  fovDeg: number,
): { position: THREE.Vector3; target: THREE.Vector3 } {
  if (
    preset === "orbit-left" ||
    preset === "orbit-right" ||
    preset === "orbit-up" ||
    preset === "orbit-down"
  ) {
    const offset = currentPosition.clone().sub(currentTarget);
    if (offset.lengthSq() < 0.0001) offset.set(4.6, 3.6, 10.5);
    _orbitSpherical.setFromVector3(offset);
    if (preset === "orbit-left") _orbitSpherical.theta -= 0.22;
    if (preset === "orbit-right") _orbitSpherical.theta += 0.22;
    if (preset === "orbit-up") _orbitSpherical.phi = clamp(_orbitSpherical.phi - 0.16, 0.1, 1.5);
    if (preset === "orbit-down") _orbitSpherical.phi = clamp(_orbitSpherical.phi + 0.16, 0.1, 1.5);
    _orbitSpherical.radius = clamp(_orbitSpherical.radius, 3.5, 30);
    offset.setFromSpherical(_orbitSpherical);
    return {
      position: currentTarget.clone().add(offset),
      target: currentTarget.clone(),
    };
  }
  if (preset === "zoom-in" || preset === "zoom-out") {
    const offset = currentPosition.clone().sub(currentTarget);
    if (offset.lengthSq() < 0.0001) offset.set(4.6, 3.6, 10.5);
    const nextLength = clamp(
      offset.length() * (preset === "zoom-in" ? 0.82 : 1.22),
      3.6,
      30,
    );
    return {
      position: currentTarget.clone().add(offset.setLength(nextLength)),
      target: currentTarget.clone(),
    };
  }
  if (preset === "cloth") {
    return fitPreset(PRESET_DIRECTIONS.cloth, aspect, fovDeg, CLOTH_POINTS, CLOTH_TARGET);
  }
  return fitPreset(PRESET_DIRECTIONS[preset], aspect, fovDeg);
}

function CameraRig({
  viewRequest,
  reducedMotion,
  autoRotate,
}: {
  viewRequest: LoomViewRequest;
  reducedMotion: boolean;
  autoRotate: boolean;
}) {
  const camera = useThree((state) => state.camera) as THREE.PerspectiveCamera;
  const size = useThree((state) => state.size);
  const invalidate = useThree((state) => state.invalidate);
  const controlsRef = useRef<ComponentRef<typeof OrbitControls>>(null);
  const appliedRef = useRef<{ id: number; key: string } | null>(null);
  const userMovedRef = useRef(false);
  const spin = autoRotate && !reducedMotion;

  useFrame(() => {
    if (spin) invalidate();
  });

  useEffect(() => {
    const controls = controlsRef.current;
    if (!controls) return;
    const aspect = Math.max(0.4, size.width / Math.max(1, size.height));
    const sizeKey = `${size.width}x${size.height}`;
    const applied = appliedRef.current;
    const requestChanged = applied === null || applied.id !== viewRequest.id;
    const incremental =
      viewRequest.preset === "zoom-in" ||
      viewRequest.preset === "zoom-out" ||
      viewRequest.preset === "orbit-left" ||
      viewRequest.preset === "orbit-right" ||
      viewRequest.preset === "orbit-up" ||
      viewRequest.preset === "orbit-down";
    const resizeOnPreset =
      applied !== null &&
      applied.key !== sizeKey &&
      !incremental &&
      !userMovedRef.current;
    if (!requestChanged && !resizeOnPreset) return;
    if (requestChanged && !incremental) userMovedRef.current = false;

    const currentTarget = controls.target
      ? controls.target.clone()
      : DEFAULT_TARGET.clone();
    const resolved = resolveView(
      viewRequest.preset,
      aspect,
      camera.position.clone(),
      currentTarget,
      camera.fov,
    );
    camera.position.copy(resolved.position);
    controls.target.copy(resolved.target);
    camera.lookAt(resolved.target);
    controls.update();
    appliedRef.current = { id: viewRequest.id, key: sizeKey };
    invalidate();
  }, [viewRequest, size.width, size.height, camera, invalidate]);

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping={!reducedMotion}
      dampingFactor={0.08}
      rotateSpeed={0.72}
      zoomSpeed={0.85}
      panSpeed={0.7}
      minDistance={3.5}
      maxDistance={30}
      minPolarAngle={0.08}
      maxPolarAngle={Math.PI * 0.495}
      autoRotate={spin}
      autoRotateSpeed={1.35}
      target={[0, 1.95, 0.05]}
      onStart={() => {
        userMovedRef.current = true;
      }}
    />
  );
}

/* ------------------------------------------------------------------------- */
/* Shared scene assets                                                       */
/* ------------------------------------------------------------------------- */

interface LoomMaterials {
  oak: THREE.MeshStandardMaterial;
  beech: THREE.MeshStandardMaterial;
  walnut: THREE.MeshStandardMaterial;
  cord: THREE.MeshStandardMaterial;
  steel: THREE.MeshStandardMaterial;
  brass: THREE.MeshStandardMaterial;
  heddle: THREE.MeshStandardMaterial;
  warp: THREE.MeshStandardMaterial;
  warpRoll: THREE.MeshStandardMaterial;
}

interface LoomAssets {
  woodTexture: THREE.Texture | null;
  warpRollTexture: THREE.Texture | null;
  materials: LoomMaterials;
  frameGeo: THREE.BufferGeometry;
  beechGeo: THREE.BufferGeometry;
  walnutGeo: THREE.BufferGeometry;
  steelGeo: THREE.BufferGeometry;
  brassGeo: THREE.BufferGeometry;
}

function useLoomAssets(): LoomAssets {
  const woodTexture = useMemo(() => createWoodTexture(), []);
  const warpRollTexture = useMemo(() => createWarpRollTexture(), []);
  const materials = useMemo<LoomMaterials>(() => {
    const map = woodTexture ?? null;
    return {
      oak: new THREE.MeshStandardMaterial({
        color: "#956d49",
        map,
        roughness: 0.62,
        metalness: 0.02,
      }),
      beech: new THREE.MeshStandardMaterial({
        color: "#cda679",
        map,
        roughness: 0.56,
        metalness: 0.02,
      }),
      walnut: new THREE.MeshStandardMaterial({
        color: "#5a3a22",
        map,
        roughness: 0.5,
        metalness: 0.03,
      }),
      cord: new THREE.MeshStandardMaterial({
        color: "#d8c7a6",
        roughness: 0.96,
        metalness: 0,
      }),
      steel: new THREE.MeshStandardMaterial({
        color: "#c9c4b6",
        roughness: 0.4,
        metalness: 0.4,
      }),
      brass: new THREE.MeshStandardMaterial({
        color: "#bd9450",
        roughness: 0.36,
        metalness: 0.55,
      }),
      heddle: new THREE.MeshStandardMaterial({
        color: "#f2e9d6",
        roughness: 0.62,
        metalness: 0,
      }),
      warp: new THREE.MeshStandardMaterial({
        color: "#ffffff",
        roughness: 0.64,
        metalness: 0,
      }),
      warpRoll: new THREE.MeshStandardMaterial({
        color: "#fff8ea",
        map: warpRollTexture ?? null,
        roughness: 0.9,
        metalness: 0,
      }),
    };
  }, [woodTexture, warpRollTexture]);

  const frameGeo = useMemo(() => buildFrameGeometry(), []);
  const beechGeo = useMemo(() => buildBeechGeometry(), []);
  const walnutGeo = useMemo(() => buildWalnutGeometry(), []);
  const steelGeo = useMemo(() => buildSteelGeometry(), []);
  const brassGeo = useMemo(() => buildBrassGeometry(), []);

  useEffect(() => {
    return () => {
      woodTexture?.dispose();
      warpRollTexture?.dispose();
      materials.oak.dispose();
      materials.beech.dispose();
      materials.walnut.dispose();
      materials.cord.dispose();
      materials.steel.dispose();
      materials.brass.dispose();
      materials.heddle.dispose();
      materials.warp.dispose();
      materials.warpRoll.dispose();
      frameGeo.dispose();
      beechGeo.dispose();
      walnutGeo.dispose();
      steelGeo.dispose();
      brassGeo.dispose();
    };
  }, [woodTexture, warpRollTexture, materials, frameGeo, beechGeo, walnutGeo, steelGeo, brassGeo]);

  return {
    woodTexture,
    warpRollTexture,
    materials,
    frameGeo,
    beechGeo,
    walnutGeo,
    steelGeo,
    brassGeo,
  };
}

/* ------------------------------------------------------------------------- */
/* Studio floor + shadow                                                     */
/* ------------------------------------------------------------------------- */

function StudioFloor() {
  const texture = useMemo(() => createFloorTexture(), []);
  useEffect(() => () => texture?.dispose(), [texture]);
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.004, 0]} renderOrder={-1}>
      <planeGeometry args={[18, 18, 1, 1]} />
      <meshBasicMaterial
        map={texture ?? undefined}
        color={texture ? "#ffffff" : "#f6f4ef"}
        transparent
        depthWrite={false}
        toneMapped={false}
      />
    </mesh>
  );
}

/* ------------------------------------------------------------------------- */
/* Static wooden frame, beams and metal fittings                             */
/* ------------------------------------------------------------------------- */

function StaticLoom({ assets }: { assets: LoomAssets }) {
  return (
    <group>
      <mesh geometry={assets.frameGeo} material={assets.materials.oak} />
      <mesh geometry={assets.beechGeo} material={assets.materials.beech} />
      <mesh geometry={assets.walnutGeo} material={assets.materials.walnut} />
      <mesh geometry={assets.steelGeo} material={assets.materials.steel} />
      <mesh geometry={assets.brassGeo} material={assets.materials.brass} />
      {/* Wound warp on the back beam */}
      <mesh
        position={[0, WARP_BEAM_Y, WARP_BEAM_Z]}
        rotation={[0, 0, Math.PI / 2]}
        scale={[0.4, 3.36, 0.4]}
        material={assets.materials.warpRoll}
      >
        <cylinderGeometry args={[1, 1, 1, 28, 1, false]} />
      </mesh>
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Shafts, hanging cords, heddles and warp threads                           */
/* ------------------------------------------------------------------------- */

function buildShaftFrameGeometry(): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  const half = 1.74;
  parts.push(boxPart(3.56, 0.062, 0.06, [0, SHAFT_FRAME_HALF, 0]));
  parts.push(boxPart(3.56, 0.062, 0.06, [0, -SHAFT_FRAME_HALF, 0]));
  parts.push(boxPart(0.07, 1.13, 0.06, [-half, 0, 0]));
  parts.push(boxPart(0.07, 1.13, 0.06, [half, 0, 0]));
  return mergeParts(parts);
}

function WeavingRig({
  model,
  matrix,
  columns,
  reducedMotion,
  active,
  materials,
}: {
  model: LoomVisualModel;
  matrix: MatrixData | null;
  columns: number;
  reducedMotion: boolean;
  active: boolean;
  materials: LoomMaterials;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const count = Math.max(1, model.shaftCount);
  // The draft matrix is small (8-16 columns), so the physical warp is drawn
  // denser than the pattern grid. Each visual strand inherits the colour and
  // shaft of its pattern column, keeping the threading and preview colours real.
  const baseEnds = Math.max(1, columns, model.threading.length);
  const totalEnds = Math.min(MAX_VISIBLE_ENDS, Math.max(baseEnds, baseEnds * 6));

  const sampledEnds = useMemo(
    () => Array.from({ length: totalEnds }, (_, index) => index),
    [totalEnds],
  );
  const baseEndsFor = useMemo(
    () =>
      sampledEnds.map((visualEnd) =>
        Math.min(baseEnds - 1, Math.floor((visualEnd * baseEnds) / totalEnds)),
      ),
    [sampledEnds, baseEnds, totalEnds],
  );
  const endShafts = useMemo(
    () => baseEndsFor.map((endIndex) => endShaft(model, endIndex) - 1),
    [baseEndsFor, model],
  );
  const targets = useMemo(
    () => Array.from({ length: count }, (_, index) => (model.shaftPositions[index] ? 1 : 0)),
    [model.shaftPositions, count],
  );
  const colours = useMemo(
    () => baseEndsFor.map((endIndex) => warpColour(matrix, endIndex, baseEnds)),
    [baseEndsFor, matrix, baseEnds],
  );

  const raiseRef = useRef<number[]>([]);
  const countRef = useRef(0);
  if (countRef.current !== count || raiseRef.current.length !== count) {
    countRef.current = count;
    raiseRef.current = targets.slice();
  }

  const shaftRef = useRef<THREE.InstancedMesh>(null);
  const cordRef = useRef<THREE.InstancedMesh>(null);
  const heddleRef = useRef<THREE.InstancedMesh>(null);
  const warpRef = useRef<THREE.InstancedMesh>(null);

  const shaftFrameGeo = useMemo(() => buildShaftFrameGeometry(), []);
  const warpGeo = useMemo(
    () => new THREE.CylinderGeometry(0.014, 0.014, 1, 5, 1, true),
    [],
  );
  const heddleGeo = useMemo(() => new THREE.BoxGeometry(0.016, 1.04, 0.016), []);
  const cordGeo = useMemo(
    () => new THREE.CylinderGeometry(0.015, 0.015, 1, 4, 1, true),
    [],
  );
  useEffect(() => {
    return () => {
      shaftFrameGeo.dispose();
      warpGeo.dispose();
      heddleGeo.dispose();
      cordGeo.dispose();
    };
  }, [shaftFrameGeo, warpGeo, heddleGeo, cordGeo]);

  const heddleCount = sampledEnds.length;
  const warpCount = sampledEnds.length * 3;
  const cordCount = count * 2;

  const applyMatrices = useCallback(() => {
    const eyeFor = (shaft: number) =>
      SHAFT_BASE_Y + SHAFT_TRAVEL * (raiseRef.current[shaft] ?? 0);

    const shaftMesh = shaftRef.current;
    if (shaftMesh) {
      for (let shaft = 0; shaft < count; shaft += 1) {
        _matrix.makeTranslation(0, eyeFor(shaft), shaftZ(shaft, count));
        shaftMesh.setMatrixAt(shaft, _matrix);
      }
      shaftMesh.instanceMatrix.needsUpdate = true;
    }

    const cordMesh = cordRef.current;
    if (cordMesh) {
      for (let shaft = 0; shaft < count; shaft += 1) {
        const z = shaftZ(shaft, count);
        const topY = HARNESS_RAIL_Y - 0.055;
        const bottomY = eyeFor(shaft) + SHAFT_FRAME_HALF + 0.03;
        for (let side = 0; side < 2; side += 1) {
          const x = side === 0 ? -CORD_X : CORD_X;
          setCylinderMatrix(_matrix, x, topY, z, x, bottomY, z);
          cordMesh.setMatrixAt(shaft * 2 + side, _matrix);
        }
      }
      cordMesh.instanceMatrix.needsUpdate = true;
    }

    const heddleMesh = heddleRef.current;
    if (heddleMesh) {
      for (let end = 0; end < sampledEnds.length; end += 1) {
        const shaft = clamp(endShafts[end] ?? 0, 0, count - 1);
        const x = endX(sampledEnds[end], totalEnds);
        _matrix.makeTranslation(x, eyeFor(shaft), shaftZ(shaft, count));
        heddleMesh.setMatrixAt(end, _matrix);
      }
      heddleMesh.instanceMatrix.needsUpdate = true;
    }

    const warpMesh = warpRef.current;
    if (warpMesh) {
      for (let end = 0; end < sampledEnds.length; end += 1) {
        const x = endX(sampledEnds[end], totalEnds);
        const shaft = clamp(endShafts[end] ?? 0, 0, count - 1);
        const eyeY = eyeFor(shaft);
        const zShaft = shaftZ(shaft, count);
        // Warp beam → back rest.
        setCylinderMatrix(
          _matrix,
          x,
          WARP_BEAM_Y + 0.28,
          WARP_BEAM_Z + 0.3,
          x,
          BACK_REST_Y + 0.075,
          BACK_REST_Z,
        );
        warpMesh.setMatrixAt(end * 3, _matrix);
        // Back rest → heddle eye.
        setCylinderMatrix(
          _matrix,
          x,
          BACK_REST_Y + 0.075,
          BACK_REST_Z,
          x,
          eyeY,
          zShaft,
        );
        warpMesh.setMatrixAt(end * 3 + 1, _matrix);
        // Heddle eye → fell line.
        setCylinderMatrix(_matrix, x, eyeY, zShaft, x, FELL_Y, FELL_Z);
        warpMesh.setMatrixAt(end * 3 + 2, _matrix);
      }
      warpMesh.instanceMatrix.needsUpdate = true;
    }
  }, [count, sampledEnds, endShafts, totalEnds]);

  useEffect(() => {
    const mesh = warpRef.current;
    if (!mesh) return;
    const colour = new THREE.Color();
    for (let end = 0; end < sampledEnds.length; end += 1) {
      const resolved = resolveCssColour(colours[end]) ?? "#efe2cc";
      try {
        colour.set(resolved);
      } catch {
        colour.set("#efe2cc");
      }
      mesh.setColorAt(end * 3, colour);
      mesh.setColorAt(end * 3 + 1, colour);
      mesh.setColorAt(end * 3 + 2, colour);
    }
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    invalidate();
  }, [colours, sampledEnds.length, invalidate]);

  useEffect(() => {
    applyMatrices();
    invalidate();
  }, [applyMatrices, targets, reducedMotion, invalidate]);

  useFrame((_, delta) => {
    if (!active) return;
    let moving = false;
    for (let index = 0; index < count; index += 1) {
      const target = targets[index] ?? 0;
      let next = reducedMotion
        ? target
        : THREE.MathUtils.damp(raiseRef.current[index] ?? 0, target, 7, delta);
      if (Math.abs(next - target) > 0.002) moving = true;
      else next = target;
      raiseRef.current[index] = next;
    }
    if (moving) {
      applyMatrices();
      invalidate();
    }
  });

  return (
    <group>
      <instancedMesh
        key={`shaft-${count}`}
        ref={shaftRef}
        args={[shaftFrameGeo, materials.beech, count]}
        frustumCulled={false}
      />
      <instancedMesh
        key={`cord-${cordCount}`}
        ref={cordRef}
        args={[cordGeo, materials.cord, cordCount]}
        frustumCulled={false}
      />
      <instancedMesh
        key={`heddle-${heddleCount}`}
        ref={heddleRef}
        args={[heddleGeo, materials.heddle, heddleCount]}
        frustumCulled={false}
      />
      <instancedMesh
        key={`warp-${warpCount}`}
        ref={warpRef}
        args={[warpGeo, materials.warp, warpCount]}
        frustumCulled={false}
      />
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Slatted beater / reed                                                     */
/* ------------------------------------------------------------------------- */

function buildBeaterGeometry(): { wood: THREE.BufferGeometry; slats: THREE.BufferGeometry } {
  const wood: THREE.BufferGeometry[] = [];
  // Side swords hang from the pivot at local y = 0.
  for (const x of [-1.86, 1.86]) wood.push(boxPart(0.095, 2.9, 0.125, [x, -1.45, 0]));
  // Hand bar and upper cross rail.
  wood.push(boxPart(3.94, 0.14, 0.16, [0, -1.72, 0]));
  wood.push(boxPart(3.78, 0.1, 0.11, [0, -0.42, 0]));
  // Reed frame.
  wood.push(boxPart(3.5, 0.08, 0.1, [0, -1.98, 0]));
  wood.push(boxPart(3.5, 0.08, 0.1, [0, -2.78, 0]));
  for (const x of [-1.71, 1.71]) wood.push(boxPart(0.08, 0.9, 0.09, [x, -2.38, 0]));

  const slats: THREE.BufferGeometry[] = [];
  const slatCount = 25;
  for (let index = 0; index < slatCount; index += 1) {
    const x = -1.6 + (index / (slatCount - 1)) * 3.2;
    slats.push(boxPart(0.022, 0.8, 0.04, [x, -2.38, 0]));
  }
  return { wood: mergeParts(wood), slats: mergeParts(slats) };
}

function BeaterRig({
  model,
  reducedMotion,
  active,
  materials,
}: {
  model: LoomVisualModel;
  reducedMotion: boolean;
  active: boolean;
  materials: LoomMaterials;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const groupRef = useRef<THREE.Group>(null);
  const target = model.phase === "beat_up" ? BEATER_BEAT : BEATER_REST;
  const angleRef = useRef(target);
  const geometry = useMemo(() => buildBeaterGeometry(), []);
  useEffect(() => () => {
    geometry.wood.dispose();
    geometry.slats.dispose();
  }, [geometry]);

  useEffect(() => {
    if (reducedMotion || !active) {
      angleRef.current = target;
      if (groupRef.current) groupRef.current.rotation.x = target;
    }
    invalidate();
  }, [target, reducedMotion, active, invalidate]);

  useFrame((_, delta) => {
    if (!active) return;
    const group = groupRef.current;
    if (!group) return;
    const next = reducedMotion
      ? target
      : THREE.MathUtils.damp(angleRef.current, target, 10, delta);
    angleRef.current = next;
    group.rotation.x = next;
    if (Math.abs(next - target) > 0.0015) invalidate();
  });

  return (
    <group ref={groupRef} position={BEATER_PIVOT} rotation={[target, 0, 0]}>
      <mesh geometry={geometry.wood} material={materials.beech} />
      <mesh geometry={geometry.slats} material={materials.steel} />
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Treadles                                                                  */
/* ------------------------------------------------------------------------- */

function TreadleRig({
  model,
  reducedMotion,
  active,
  materials,
}: {
  model: LoomVisualModel;
  reducedMotion: boolean;
  active: boolean;
  materials: LoomMaterials;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const count = clamp(Math.trunc(model.treadleCount || 4), 1, 8);
  const spacing = count <= 4 ? 0.3 : Math.max(0.18, Math.min(0.24, 1.5 / (count - 1)));
  const width = Math.min(0.19, spacing * 0.62);
  const pedalGeo = useMemo(() => {
    const geometry = new THREE.BoxGeometry(width, 0.045, TREADLE_LENGTH);
    rotateGrainUv(geometry);
    geometry.translate(0, 0, TREADLE_LENGTH / 2);
    return geometry;
  }, [width]);
  useEffect(() => () => pedalGeo.dispose(), [pedalGeo]);

  const targets = useMemo(
    () =>
      Array.from({ length: count }, (_, index) =>
        TREADLE_REST + (model.activeTreadle === index ? TREADLE_PRESS : 0),
      ),
    [count, model.activeTreadle],
  );
  const anglesRef = useRef<number[]>([]);
  const countRef = useRef(0);
  if (countRef.current !== count || anglesRef.current.length !== count) {
    countRef.current = count;
    anglesRef.current = targets.slice();
  }
  const meshRef = useRef<THREE.InstancedMesh>(null);

  const applyTreadles = useCallback(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    for (let index = 0; index < count; index += 1) {
      const x = (index - (count - 1) / 2) * spacing;
      _quat.setFromAxisAngle(X_AXIS, anglesRef.current[index] ?? TREADLE_REST);
      _scale.set(1, 1, 1);
      _a.set(x, TREADLE_PIVOT_Y, TREADLE_PIVOT_Z);
      _matrix.compose(_a, _quat, _scale);
      mesh.setMatrixAt(index, _matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  }, [count, spacing]);

  useEffect(() => {
    if (reducedMotion || !active) {
      anglesRef.current = targets.slice();
    }
    applyTreadles();
    invalidate();
  }, [targets, reducedMotion, active, applyTreadles, invalidate]);

  useFrame((_, delta) => {
    if (!active) return;
    let moving = false;
    for (let index = 0; index < count; index += 1) {
      const target = targets[index] ?? TREADLE_REST;
      let next = reducedMotion
        ? target
        : THREE.MathUtils.damp(anglesRef.current[index] ?? target, target, 11, delta);
      if (Math.abs(next - target) > 0.0015) moving = true;
      else next = target;
      anglesRef.current[index] = next;
    }
    if (moving) {
      applyTreadles();
      invalidate();
    }
  });

  return (
    <instancedMesh
      key={`treadle-${count}`}
      ref={meshRef}
      args={[pedalGeo, materials.oak, count]}
      frustumCulled={false}
    />
  );
}

/* ------------------------------------------------------------------------- */
/* Woven cloth ribbon + cloth roll                                           */
/* ------------------------------------------------------------------------- */

function ClothRibbon({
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
  const committed = model.committedCount;
  const rollRadius = committed > 0 ? rollRadiusFor(model) : 0.17;
  const geometry = useMemo(() => buildClothGeometry(rollRadius), [rollRadius]);
  const fabricKey = useMemo(
    () => model.fabricRows.map((row) => row.join("")).join("|"),
    [model.fabricRows],
  );
  const texture = useMemo(
    () => buildFabricTexture(model, matrix, rows, columns),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [committed, model.totalPicks, model.fabricStatus, fabricKey, matrix, rows, columns],
  );
  useEffect(() => () => geometry.dispose(), [geometry]);
  useEffect(() => () => texture?.dispose(), [texture]);

  return (
    <mesh geometry={geometry}>
      <meshStandardMaterial
        map={texture ?? undefined}
        color={texture ? "#ffffff" : "#c8baa2"}
        roughness={0.86}
        metalness={0}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

function ClothRoll({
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
  const committed = model.committedCount;
  const fabricKey = useMemo(
    () => model.fabricRows.map((row) => row.join("")).join("|"),
    [model.fabricRows],
  );
  const rollTexture = useMemo(
    () =>
      committed > 0
        ? buildClothRollTexture(model, matrix, rows, columns)
        : null,
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [committed, model.totalPicks, fabricKey, matrix, rows, columns],
  );
  const geometry = useMemo(() => {
    const base = new THREE.CylinderGeometry(1, 1, 1, 32, 1, false);
    base.rotateY(Math.PI);
    base.rotateZ(-Math.PI / 2);
    return base;
  }, []);
  useEffect(() => () => rollTexture?.dispose(), [rollTexture]);
  useEffect(() => () => geometry.dispose(), [geometry]);

  if (committed <= 0) return null;
  const radius = rollRadiusFor(model);
  return (
    <mesh
      geometry={geometry}
      position={[0, CLOTH_BEAM_Y, CLOTH_BEAM_Z]}
      scale={[3.12, radius, radius]}
    >
      <meshStandardMaterial
        map={rollTexture ?? undefined}
        color={rollTexture ? "#ffffff" : "#d6c7b2"}
        roughness={0.88}
        metalness={0}
      />
    </mesh>
  );
}

/* ------------------------------------------------------------------------- */
/* Boat shuttle + weft thread                                                */
/* ------------------------------------------------------------------------- */

function buildShuttleGeometry(): THREE.BufferGeometry {
  const shape = new THREE.Shape();
  const L = 0.36;
  const W = 0.085;
  shape.moveTo(-L, 0);
  shape.quadraticCurveTo(-L * 0.62, W * 1.05, -L * 0.16, W);
  shape.lineTo(L * 0.16, W);
  shape.quadraticCurveTo(L * 0.62, W * 1.05, L, 0);
  shape.quadraticCurveTo(L * 0.62, -W * 1.05, L * 0.16, -W);
  shape.lineTo(-L * 0.16, -W);
  shape.quadraticCurveTo(-L * 0.62, -W * 1.05, -L, 0);
  const geometry = new THREE.ExtrudeGeometry(shape, {
    depth: 0.055,
    steps: 1,
    curveSegments: 6,
    bevelEnabled: true,
    bevelThickness: 0.018,
    bevelSize: 0.022,
    bevelSegments: 2,
  });
  geometry.rotateX(-Math.PI / 2);
  geometry.translate(0, -0.0275, 0);
  geometry.computeVertexNormals();
  return geometry;
}

function ShuttleRig({
  model,
  matrix,
  rows,
  columns,
  reducedMotion,
  active,
  materials,
}: {
  model: LoomVisualModel;
  matrix: MatrixData | null;
  rows: number;
  columns: number;
  reducedMotion: boolean;
  active: boolean;
  materials: LoomMaterials;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const shuttleRef = useRef<THREE.Group>(null);
  const weftRef = useRef<THREE.Mesh>(null);
  const travelRef = useRef(0);
  const positionRef = useRef(SHUTTLE_REST.clone());
  const phase = model.phase;
  const threadColour = useMemo(
    () => weftColour(matrix, model, rows, columns),
    [matrix, model, rows, columns],
  );
  const bodyGeo = useMemo(() => buildShuttleGeometry(), []);
  useEffect(() => () => bodyGeo.dispose(), [bodyGeo]);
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
      const targetTravel = reducedMotion ? (model.weftInserted ? 1 : 0.5) : 1;
      travelRef.current = reducedMotion
        ? targetTravel
        : THREE.MathUtils.damp(travelRef.current, targetTravel, 5.4, delta);
      if (!reducedMotion && Math.abs(travelRef.current - targetTravel) > 0.002) {
        unsettled = true;
      }
      const p = clamp(travelRef.current, 0, 1);
      const shuttleX = -1.7 + 3.4 * p;
      shuttle.position.set(shuttleX, SHUTTLE_TRACK_Y, SHUTTLE_TRACK_Z);
      shuttle.rotation.set(0, 0, 0);
      positionRef.current.copy(shuttle.position);
      weft.visible = true;
      const length = Math.max(0.001, shuttleX + WARP_HALF);
      weft.scale.set(length, 1, 1);
      weft.position.set(-WARP_HALF + length / 2, SHUTTLE_TRACK_Y - 0.02, SHUTTLE_TRACK_Z);
    } else {
      weft.visible = phase === "beat_up";
      if (weft.visible) {
        weft.scale.set(WARP_SPAN, 1, 1);
        weft.position.set(0, FELL_Y + 0.02, FELL_Z - 0.05);
      }
      if (reducedMotion) {
        positionRef.current.copy(SHUTTLE_REST);
        shuttle.position.copy(SHUTTLE_REST);
        shuttle.rotation.set(0, SHUTTLE_REST_YAW, SHUTTLE_REST_ROLL);
      } else {
        const blend = 1 - Math.exp(-7 * delta);
        positionRef.current.lerp(SHUTTLE_REST, blend);
        shuttle.position.copy(positionRef.current);
        shuttle.rotation.y = THREE.MathUtils.damp(
          shuttle.rotation.y,
          SHUTTLE_REST_YAW,
          7,
          delta,
        );
        shuttle.rotation.z = THREE.MathUtils.damp(
          shuttle.rotation.z,
          SHUTTLE_REST_ROLL,
          7,
          delta,
        );
        if (
          positionRef.current.distanceToSquared(SHUTTLE_REST) > 0.0002 ||
          Math.abs(shuttle.rotation.y - SHUTTLE_REST_YAW) > 0.002 ||
          Math.abs(shuttle.rotation.z - SHUTTLE_REST_ROLL) > 0.002
        ) {
          unsettled = true;
        }
      }
    }
    if (unsettled) invalidate();
  });

  return (
    <group>
      <group
        ref={shuttleRef}
        position={SHUTTLE_REST.toArray()}
        rotation={[0, SHUTTLE_REST_YAW, SHUTTLE_REST_ROLL]}
      >
        <mesh geometry={bodyGeo} material={materials.walnut} />
        <mesh position={[0, 0.06, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.045, 0.045, 0.42, 14]} />
          <meshStandardMaterial color={threadColour} roughness={0.85} metalness={0} />
        </mesh>
        <mesh position={[0.35, 0, 0]} rotation={[0, 0, Math.PI / 2]} material={materials.brass}>
          <cylinderGeometry args={[0.018, 0.018, 0.03, 10]} />
        </mesh>
      </group>
      <mesh ref={weftRef} visible={false}>
        <boxGeometry args={[1, 0.034, 0.034]} />
        <meshStandardMaterial color={threadColour} roughness={0.58} metalness={0} />
      </mesh>
    </group>
  );
}

/* ------------------------------------------------------------------------- */
/* Scene                                                                     */
/* ------------------------------------------------------------------------- */

/**
 * Pauses animation while the canvas is far outside the viewport so the WebGL
 * scene doesn't burn GPU/CPU behind the rest of the workspace. Rendering
 * resumes as soon as the loom scrolls back into view.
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
  const assets = useLoomAssets();
  return (
    <>
      <StudioFloor />
      <StaticLoom assets={assets} />
      <WeavingRig
        model={model}
        matrix={matrix}
        columns={columns}
        reducedMotion={reducedMotion}
        active={active}
        materials={assets.materials}
      />
      <BeaterRig
        model={model}
        reducedMotion={reducedMotion}
        active={active}
        materials={assets.materials}
      />
      <TreadleRig
        model={model}
        reducedMotion={reducedMotion}
        active={active}
        materials={assets.materials}
      />
      <ClothRibbon model={model} matrix={matrix} rows={rows} columns={columns} />
      <ClothRoll model={model} matrix={matrix} rows={rows} columns={columns} />
      <ShuttleRig
        model={model}
        matrix={matrix}
        rows={rows}
        columns={columns}
        reducedMotion={reducedMotion}
        active={active}
        materials={assets.materials}
      />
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
      gl.toneMapping = THREE.ACESFilmicToneMapping;
      gl.toneMappingExposure = 1.04;
      gl.setClearColor(0x000000, 0);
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
      dpr={softwareRenderer ? SOFTWARE_RENDER_DPR : [1, 1.75]}
      gl={{
        antialias: !softwareRenderer,
        alpha: true,
        powerPreference: "high-performance",
      }}
      camera={{ position: [5.1, 4.2, 6.4], fov: 34, near: 0.1, far: 80 }}
      onCreated={handleCreated}
      style={{ width: "100%", height: "100%" }}
    >
      {/* White studio rig: bright sky, warm floor bounce, soft key and cool rim. */}
      <hemisphereLight args={["#fffdf9", "#eadfce", 0.98]} />
      <ambientLight intensity={0.44} color="#fffaf2" />
      <directionalLight position={[5.5, 8.5, 6.5]} intensity={2.15} color="#fff1de" />
      <directionalLight position={[-5.5, 5, -5.5]} intensity={0.82} color="#dce8ff" />
      <SceneVisibility onChange={handleVisibility} />
      <VisibilityInvalidator visible={sceneVisible} />
      <SceneContent {...props} active={sceneVisible} />
      <CameraRig
        viewRequest={viewRequest}
        reducedMotion={reducedMotion}
        autoRotate={Boolean(props.autoRotate)}
      />
    </Canvas>
  );
}

export { isShaftRaised };
