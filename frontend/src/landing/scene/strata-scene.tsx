"use client";

import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, type RefObject } from "react";
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  CatmullRomCurve3,
  Color,
  ConeGeometry,
  CustomBlending,
  DoubleSide,
  Euler,
  ExtrudeGeometry,
  type Group,
  HalfFloatType,
  InstancedBufferAttribute,
  InstancedMesh,
  LinearFilter,
  Matrix4,
  MaxEquation,
  type Mesh,
  Mesh as ThreeMesh,
  NormalBlending,
  OneFactor,
  OrthographicCamera,
  PlaneGeometry,
  type Points,
  Quaternion,
  Scene,
  ShaderMaterial,
  Shape,
  SphereGeometry,
  TubeGeometry,
  Vector3,
  WebGLRenderTarget,
} from "three";
import { mergeVertices } from "three/examples/jsm/utils/BufferGeometryUtils.js";

import { palette, type Theme } from "@/design/tokens";

import { stage, PLATE_COUNT, type Tier } from "../stage/store";
import { buildFormations, CHAPTER_LOOK, FLOOR_Y, PLATE_THICKNESS, STATE_KEYS, type Measures, type PlateState } from "./formations";
import {
  beamFragment,
  beamVertex,
  blurFragment,
  blurVertex,
  filamentFragment,
  filamentVertex,
  floorFragment,
  floorVertex,
  plateFragment,
  plateVertex,
  shadowFragment,
  shadowVertex,
} from "./shaders";

/** The floor area that receives shadows and caustics (x min, z min, x max, z max). */
const BOUNDS = { x0: -7, z0: -13, x1: 11, z1: 4 };
const ATTRIBUTES = ["aFrost", "aSplit", "aGlow", "aAlpha"] as const;

/** Colours of the studio, per theme. Light mode is a bright photo studio on warm paper. */
const LOOK = {
  light: {
    sky: "#ffffff",
    horizon: "#eef3f4",
    ground: "#dcd6d1",
    tint: "#dff0ec",
    edge: "#4f7a76",
    frost: "#f4f3f1",
    light: 1.0,
    shadow: "#6e6863",
    shadowStrength: 0.5,
    caustics: 1.0,
    filamentCore: "#f7ffe9",
    dust: palette.light.graphite,
  },
  dark: {
    sky: "#33403f",
    horizon: "#161c1e",
    ground: "#0a0d0e",
    tint: "#a9d2da",
    edge: "#9fe0e8",
    frost: "#3c474b",
    light: 0.95,
    shadow: "#000000",
    shadowStrength: 0.65,
    caustics: 1.3,
    filamentCore: "#ffffff",
    dust: palette.dark["aqua-deep"],
  },
} as const;

/** Applies the renderer's output colour conversion; the shaders work in linear light. */
function withOutput(fragment: string): string {
  const end = fragment.lastIndexOf("}");
  return `${fragment.slice(0, end)}  #include <colorspace_fragment>\n}\n`;
}

function smooth(t: number): number {
  return t * t * (3 - 2 * t);
}

/**
 * Where the reader is between two chapters. Each formation holds while its chapter is being
 * read and morphs into the next one as the chapter leaves and the next arrives.
 */
const HOLD_OFFSET = 0.75;
const MORPH_SPAN = 0.55;
function chapterBlend(length: number) {
  const progress = Math.min(Math.max(stage.progress, 0), length - 1);
  const shifted = Math.min(Math.max(progress - HOLD_OFFSET, 0), length - 1);
  const index = Math.min(Math.floor(shifted), length - 2);
  const f = shifted - index;
  return { progress, index, t: smooth(Math.min(f / MORPH_SPAN, 1)) };
}

function lookValue<K extends "filament" | "beam" | "aberration">(key: K): number {
  const { index, t } = chapterBlend(CHAPTER_LOOK.length);
  const a = CHAPTER_LOOK[index]![key];
  const b = CHAPTER_LOOK[index + 1]![key];
  return a + (b - a) * t;
}

/** A thick glass slab with rounded corners and bevelled edges; thickness runs along y. */
function slabGeometry(count: number): BufferGeometry {
  const w = 1.4;
  const d = 0.95;
  const r = 0.09;
  const shape = new Shape();
  shape.moveTo(-w / 2 + r, -d / 2);
  shape.lineTo(w / 2 - r, -d / 2);
  shape.quadraticCurveTo(w / 2, -d / 2, w / 2, -d / 2 + r);
  shape.lineTo(w / 2, d / 2 - r);
  shape.quadraticCurveTo(w / 2, d / 2, w / 2 - r, d / 2);
  shape.lineTo(-w / 2 + r, d / 2);
  shape.quadraticCurveTo(-w / 2, d / 2, -w / 2, d / 2 - r);
  shape.lineTo(-w / 2, -d / 2 + r);
  shape.quadraticCurveTo(-w / 2, -d / 2, -w / 2 + r, -d / 2);
  const bevel = 0.014;
  const extruded = new ExtrudeGeometry(shape, {
    depth: PLATE_THICKNESS - bevel * 2,
    bevelEnabled: true,
    bevelThickness: bevel,
    bevelSize: bevel,
    bevelSegments: 3,
    curveSegments: 6,
  });
  extruded.deleteAttribute("uv");
  extruded.rotateX(-Math.PI / 2);
  extruded.center();
  const geometry = mergeVertices(extruded, 1e-4);
  geometry.computeVertexNormals();
  extruded.dispose();
  for (const name of ATTRIBUTES) {
    geometry.setAttribute(name, new InstancedBufferAttribute(new Float32Array(count).fill(name === "aAlpha" ? 1 : 0), 1));
  }
  return geometry;
}

interface LightPass {
  target: WebGLRenderTarget;
  render: () => void;
}

/**
 * Renders the plates from above into a small texture (how much each spot of floor is shaded,
 * and how much lime or split light reaches it), then blurs it into soft contact shadows.
 */
function useLightPass(geometry: BufferGeometry, main: RefObject<InstancedMesh | null>, count: number, size: number): LightPass {
  const { gl } = useThree();
  const pass = useMemo(() => {
    const options = { type: HalfFloatType, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false };
    const a = new WebGLRenderTarget(size, size, options);
    const b = new WebGLRenderTarget(size, size, options);
    const width = BOUNDS.x1 - BOUNDS.x0;
    const depth = BOUNDS.z1 - BOUNDS.z0;
    const camera = new OrthographicCamera(-width / 2, width / 2, depth / 2, -depth / 2, 0.1, 40);
    camera.position.set((BOUNDS.x0 + BOUNDS.x1) / 2, FLOOR_Y + 30, (BOUNDS.z0 + BOUNDS.z1) / 2);
    camera.up.set(0, 0, -1);
    camera.lookAt((BOUNDS.x0 + BOUNDS.x1) / 2, FLOOR_Y, (BOUNDS.z0 + BOUNDS.z1) / 2);
    camera.updateMatrixWorld();

    const shadowMaterial = new ShaderMaterial({
      vertexShader: shadowVertex,
      fragmentShader: shadowFragment,
      uniforms: { uFloor: { value: FLOOR_Y } },
      side: DoubleSide,
      depthTest: false,
      depthWrite: false,
      blending: CustomBlending,
      blendEquation: MaxEquation,
      blendSrc: OneFactor,
      blendDst: OneFactor,
    });
    const shadowMesh = new InstancedMesh(geometry, shadowMaterial, count);
    shadowMesh.frustumCulled = false;
    // Follows the visible plates' world transform (the set leans toward the pointer).
    shadowMesh.matrixAutoUpdate = false;
    const shadowScene = new Scene();
    shadowScene.add(shadowMesh);

    const blur = new ShaderMaterial({
      vertexShader: blurVertex,
      fragmentShader: blurFragment,
      uniforms: { uInput: { value: null }, uStep: { value: [0, 0] } },
      depthTest: false,
      depthWrite: false,
    });
    const quad = new ThreeMesh(new PlaneGeometry(2, 2), blur);
    quad.frustumCulled = false;
    const quadScene = new Scene();
    quadScene.add(quad);

    return { a, b, camera, shadowMesh, shadowScene, shadowMaterial, blur, quad, quadScene };
  }, [geometry, count, size]);

  useEffect(
    () => () => {
      pass.a.dispose();
      pass.b.dispose();
      pass.shadowMaterial.dispose();
      pass.blur.dispose();
      pass.quad.geometry.dispose();
    },
    [pass],
  );

  return {
    target: pass.a,
    render: () => {
      const source = main.current;
      if (!source) return;
      pass.shadowMesh.instanceMatrix = source.instanceMatrix;
      pass.shadowMesh.count = source.count;
      pass.shadowMesh.matrix.copy(source.matrixWorld);
      const previous = gl.getRenderTarget();
      const clear = gl.getClearAlpha();
      gl.setClearAlpha(0);
      gl.setRenderTarget(pass.a);
      gl.clear();
      gl.render(pass.shadowScene, pass.camera);
      const texel = 1 / size;
      for (const [from, to, dir] of [
        [pass.a, pass.b, [texel * 1.6, 0]],
        [pass.b, pass.a, [0, texel * 1.6]],
        [pass.a, pass.b, [texel * 3.2, 0]],
        [pass.b, pass.a, [0, texel * 3.2]],
      ] as const) {
        pass.blur.uniforms.uInput!.value = from.texture;
        pass.blur.uniforms.uStep!.value = dir;
        gl.setRenderTarget(to);
        gl.render(pass.quadScene, pass.camera);
      }
      gl.setRenderTarget(previous);
      gl.setClearAlpha(clear);
    },
  };
}

function Plates({ count, strata, theme, measures, lightSize, lightEvery }: { count: number; strata: number; theme: Theme; measures: Measures | null; lightSize: number; lightEvery: number }) {
  const mesh = useRef<InstancedMesh>(null);
  const formations = useMemo(() => buildFormations(count, strata, measures), [count, strata, measures]);
  const current = useMemo(() => formations[0]!.map((p) => ({ ...p })), [formations]);
  const scratch = useMemo(
    () => ({ m: new Matrix4(), q: new Quaternion(), e: new Euler(0, 0, 0, "YXZ"), p: new Vector3(), s: new Vector3(), target: { ...formations[0]![0]! } as PlateState, frame: 0 }),
    [formations],
  );
  const geometry = useMemo(() => slabGeometry(count), [count]);
  const material = useMemo(() => {
    const look = LOOK[theme];
    return new ShaderMaterial({
      vertexShader: plateVertex,
      fragmentShader: withOutput(plateFragment),
      transparent: true,
      depthWrite: false,
      side: DoubleSide,
      uniforms: {
        uTime: { value: 0 },
        uAberration: { value: 0 },
        uOpacity: { value: 1 },
        uSky: { value: new Color(look.sky) },
        uHorizon: { value: new Color(look.horizon) },
        uGround: { value: new Color(look.ground) },
        uLightStrength: { value: look.light },
        uTint: { value: new Color(look.tint) },
        uEdge: { value: new Color(look.edge) },
        uFrost: { value: new Color(look.frost) },
        uLime: { value: new Color(palette[theme].lime) },
        uKey: { value: new Vector3(-0.35, 0.85, 0.45).normalize() },
      },
    });
  }, [theme]);
  const light = useLightPass(geometry, mesh, count, lightSize);
  const floor = useMemo(() => {
    const look = LOOK[theme];
    const make = (layer: number) =>
      new ShaderMaterial({
        vertexShader: floorVertex,
        fragmentShader: withOutput(floorFragment),
        transparent: true,
        depthWrite: false,
        uniforms: {
          uLight: { value: light.target.texture },
          uBounds: { value: [BOUNDS.x0, BOUNDS.z0, BOUNDS.x1, BOUNDS.z1] },
          uTime: { value: 0 },
          uShadow: { value: new Color(look.shadow) },
          uLime: { value: new Color(palette[theme].lime) },
          uShadowStrength: { value: look.shadowStrength },
          uCausticStrength: { value: look.caustics },
          uBeam: { value: new Vector3(-1.4, -1.6, 2.6) },
          uBeamStrength: { value: 0 },
          uLayer: { value: layer },
        },
      });
    return { geometry: new PlaneGeometry(BOUNDS.x1 - BOUNDS.x0, BOUNDS.z1 - BOUNDS.z0), shadow: make(0), glow: make(1) };
  }, [theme, light.target]);

  useEffect(
    () => () => {
      geometry.dispose();
      material.dispose();
      floor.geometry.dispose();
      floor.shadow.dispose();
      floor.glow.dispose();
    },
    [geometry, material, floor],
  );

  useFrame((state, delta) => {
    const instanced = mesh.current;
    if (!instanced) return;
    const { progress, index, t } = chapterBlend(formations.length);
    const from = formations[index]!;
    const to = formations[index + 1]!;
    const ease = stage.paused ? 1 : 1 - Math.pow(0.0025, Math.min(delta, 0.05));
    stage.demo += (stage.demoTarget - stage.demo) * (stage.paused ? 1 : 1 - Math.pow(0.05, Math.min(delta, 0.05)));
    const attrs = ATTRIBUTES.map((n) => instanced.geometry.getAttribute(n) as InstancedBufferAttribute);
    const time = stage.paused ? 0 : state.clock.elapsedTime;
    const demoPull = stage.demo > 0.001 && Math.abs(progress - 7) < 1 ? stage.demo * (1 - Math.abs(progress - 7)) : 0;

    for (let i = 0; i < count; i++) {
      const a = from[i]!;
      const b = to[i]!;
      const target = scratch.target;
      for (const key of STATE_KEYS) target[key] = a[key] + (b[key] - a[key]) * t;
      if (demoPull > 0) {
        // While a question is in flight the orbit collapses into a column on the beam's axis.
        target.x += (3.8 - target.x) * demoPull;
        target.y += (-2.6 + (i / count) * 5.2 - target.y) * demoPull;
        target.z += (-3.0 - target.z) * demoPull;
        target.tilt += (0 - target.tilt) * demoPull;
        target.glow = Math.max(target.glow, demoPull * 0.9);
      }
      const c = current[i]!;
      for (const key of STATE_KEYS) c[key] += (target[key] - c[key]) * ease;
      const bob = stage.paused ? 0 : Math.sin(time * 0.6 + i * 1.7) * 0.025 * (1 - c.spin);
      scratch.p.set(c.x, c.y + bob, c.z);
      scratch.e.set(c.tilt, c.rotY + time * 0.22 * c.spin, c.roll);
      scratch.q.setFromEuler(scratch.e);
      scratch.s.setScalar(c.scale);
      scratch.m.compose(scratch.p, scratch.q, scratch.s);
      instanced.setMatrixAt(i, scratch.m);
      attrs[0]!.setX(i, c.frost);
      attrs[1]!.setX(i, c.split);
      attrs[2]!.setX(i, c.glow);
      attrs[3]!.setX(i, c.alpha);
    }
    instanced.instanceMatrix.needsUpdate = true;
    for (const attr of attrs) attr.needsUpdate = true;

    material.uniforms.uTime!.value = time;
    material.uniforms.uAberration!.value = lookValue("aberration");
    floor.shadow.uniforms.uTime!.value = time;
    floor.glow.uniforms.uTime!.value = time;
    floor.glow.uniforms.uBeamStrength!.value = Math.max(lookValue("beam") * 0.55, demoPull * 0.4);
    (floor.glow.uniforms.uBeam!.value as Vector3).set(demoPull > 0.05 ? 3.8 : -1.4, demoPull > 0.05 ? -3.0 : -1.6, 2.6);

    scratch.frame += 1;
    if (stage.paused || scratch.frame % lightEvery === 0) light.render();
  });

  return (
    <>
      <mesh geometry={floor.geometry} material={floor.shadow} rotation={[-Math.PI / 2, 0, 0]} position={[(BOUNDS.x0 + BOUNDS.x1) / 2, FLOOR_Y, (BOUNDS.z0 + BOUNDS.z1) / 2]} renderOrder={-2} />
      <mesh geometry={floor.geometry} material={floor.glow} rotation={[-Math.PI / 2, 0, 0]} position={[(BOUNDS.x0 + BOUNDS.x1) / 2, FLOOR_Y + 0.002, (BOUNDS.z0 + BOUNDS.z1) / 2]} renderOrder={-1} />
      <instancedMesh ref={mesh} args={[geometry, material, count]} frustumCulled={false} />
    </>
  );
}

/** The changelog: a luminous thread through the strata, with a bead where each year sits. */
function Filament({ strata, theme }: { strata: number; theme: Theme }) {
  const group = useRef<Group>(null);
  const parts = useMemo(() => {
    const layers = Math.max(3, Math.min(strata, 7));
    const points = Array.from({ length: layers + 2 }, (_, i) => {
      const y = FLOOR_Y + 0.2 + (i / (layers + 1)) * 7.6;
      return new Vector3(3.9 + Math.sin(i * 1.3) * 1.5, y, -1.9 + Math.cos(i * 0.9) * 0.9);
    });
    const curve = new CatmullRomCurve3(points, false, "catmullrom", 0.4);
    const material = (halo: boolean) =>
      new ShaderMaterial({
        vertexShader: filamentVertex,
        fragmentShader: withOutput(filamentFragment),
        transparent: true,
        depthWrite: false,
        blending: theme === "dark" || halo ? AdditiveBlending : NormalBlending,
        uniforms: {
          uTime: { value: 0 },
          uOpacity: { value: 0 },
          uLime: { value: new Color(theme === "dark" ? palette.dark.lime : palette.light["lime-deep"]) },
          uCore: { value: new Color(LOOK[theme].filamentCore) },
          uHalo: { value: halo ? 1 : 0 },
        },
      });
    const beads = Array.from({ length: layers }, (_, i) => curve.getPointAt((i + 1) / (layers + 1)));
    return {
      core: new TubeGeometry(curve, 220, 0.035, 10, false),
      halo: new TubeGeometry(curve, 220, 0.16, 12, false),
      bead: new SphereGeometry(0.11, 24, 16),
      beads,
      coreMaterial: material(false),
      haloMaterial: material(true),
    };
  }, [strata, theme]);
  useEffect(
    () => () => {
      parts.core.dispose();
      parts.halo.dispose();
      parts.bead.dispose();
      parts.coreMaterial.dispose();
      parts.haloMaterial.dispose();
    },
    [parts],
  );
  useFrame((state) => {
    const opacity = lookValue("filament");
    const time = stage.paused ? 0 : state.clock.elapsedTime;
    for (const m of [parts.coreMaterial, parts.haloMaterial]) {
      m.uniforms.uOpacity!.value = opacity;
      m.uniforms.uTime!.value = time;
    }
    if (group.current) group.current.visible = opacity > 0.01;
  });
  return (
    <group ref={group}>
      <mesh geometry={parts.halo} material={parts.haloMaterial} />
      <mesh geometry={parts.core} material={parts.coreMaterial} />
      {parts.beads.map((point, i) => (
        <mesh key={i} geometry={parts.bead} material={parts.coreMaterial} position={point} />
      ))}
    </group>
  );
}

/** A spotlight from above: the retrieval beam, and the live demo's beam while it waits. */
function Beam({ theme }: { theme: Theme }) {
  const ref = useRef<Mesh>(null);
  const height = 11;
  const { geometry, material } = useMemo(
    () => ({
      geometry: new ConeGeometry(2.6, height, 64, 1, true),
      material: new ShaderMaterial({
        vertexShader: beamVertex,
        fragmentShader: withOutput(beamFragment),
        transparent: true,
        depthWrite: false,
        blending: theme === "dark" ? AdditiveBlending : NormalBlending,
        side: DoubleSide,
        uniforms: { uOpacity: { value: 0 }, uTime: { value: 0 }, uColor: { value: new Color(theme === "dark" ? palette.dark.lime : "#b8f56c") } },
      }),
    }),
    [theme],
  );
  useEffect(
    () => () => {
      geometry.dispose();
      material.dispose();
    },
    [geometry, material],
  );
  useFrame((state) => {
    const { progress } = chapterBlend(CHAPTER_LOOK.length);
    const demo = Math.abs(progress - 7) < 1 ? stage.demo * (1 - Math.abs(progress - 7)) : 0;
    const opacity = Math.max(lookValue("beam"), demo);
    material.uniforms.uOpacity!.value = opacity;
    material.uniforms.uTime!.value = stage.paused ? 0 : state.clock.elapsedTime;
    if (ref.current) {
      ref.current.visible = opacity > 0.01;
      // Over the retrieval arc's chosen pages, or over the try-it column during the demo.
      const x = demo > 0.05 ? 3.8 : -1.4;
      const z = demo > 0.05 ? -3.0 : -1.6;
      ref.current.position.set(x, FLOOR_Y + height / 2, z);
    }
  });
  return <mesh ref={ref} geometry={geometry} material={material} renderOrder={2} />;
}

/** Fine motes drifting through the studio light, drawn toward the beam while it is on. */
const DUST: Record<Exclude<Tier, "static">, number> = { high: 5000, medium: 2400, low: 900 };

const dustVertex = /* glsl */ `
  attribute float aSeed;
  uniform float uTime;
  uniform float uPull;
  uniform float uPixelRatio;
  varying float vFade;
  void main() {
    vec3 p = position;
    float t = uTime * (0.04 + aSeed * 0.05);
    p.x += sin(t + aSeed * 31.0) * 0.6;
    p.y += cos(t * 0.8 + aSeed * 17.0) * 0.4 + fract(uTime * 0.01 * aSeed) * 0.5;
    p.z += sin(t * 0.6 + aSeed * 7.0) * 0.3;
    p.xz = mix(p.xz, vec2(-1.4, -1.6) + (p.xz - vec2(-1.4, -1.6)) * 0.25, uPull * smoothstep(0.3, 1.0, aSeed));
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = (1.0 + aSeed * 2.0) * uPixelRatio * (8.0 / -mv.z);
    vFade = smoothstep(20.0, 4.0, -mv.z) * (0.3 + 0.7 * aSeed);
  }
`;

const dustFragment = /* glsl */ `
  uniform vec3 uColor;
  uniform float uOpacity;
  varying float vFade;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    if (d > 0.5) discard;
    gl_FragColor = vec4(uColor, (1.0 - d * 2.0) * vFade * uOpacity);
  }
`;

function EvidenceDust({ count, theme }: { count: number; theme: Theme }) {
  const ref = useRef<Points>(null);
  const { gl } = useThree();
  const { geometry, material } = useMemo(() => {
    const positions = new Float32Array(count * 3);
    const seeds = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      const r = (n: number) => {
        const x = Math.sin(i * 12.9898 + n * 78.233) * 43758.5453;
        return x - Math.floor(x);
      };
      positions[i * 3] = (r(1) - 0.35) * 22;
      positions[i * 3 + 1] = FLOOR_Y + r(2) * 11;
      positions[i * 3 + 2] = -1 - r(3) * 12;
      seeds[i] = r(4);
    }
    const geo = new BufferGeometry();
    geo.setAttribute("position", new BufferAttribute(positions, 3));
    geo.setAttribute("aSeed", new BufferAttribute(seeds, 1));
    const mat = new ShaderMaterial({
      vertexShader: dustVertex,
      fragmentShader: withOutput(dustFragment),
      transparent: true,
      depthWrite: false,
      blending: theme === "dark" ? AdditiveBlending : NormalBlending,
      uniforms: {
        uTime: { value: 0 },
        uPull: { value: 0 },
        uOpacity: { value: theme === "dark" ? 0.5 : 0.28 },
        uPixelRatio: { value: Math.min(gl.getPixelRatio(), 1.75) },
        uColor: { value: new Color(LOOK[theme].dust) },
      },
    });
    return { geometry: geo, material: mat };
  }, [count, theme, gl]);
  useEffect(
    () => () => {
      geometry.dispose();
      material.dispose();
    },
    [geometry, material],
  );
  useFrame((state, delta) => {
    const { progress } = chapterBlend(CHAPTER_LOOK.length);
    const near = (chapter: number) => Math.max(0, 1 - Math.abs(progress - chapter));
    const target = Math.max(near(4), stage.demo * near(7));
    const uniforms = material.uniforms;
    uniforms.uPull!.value += (target - uniforms.uPull!.value) * Math.min(1, delta * 2.5);
    if (!stage.paused) uniforms.uTime!.value = state.clock.elapsedTime;
  });
  return <points ref={ref} geometry={geometry} material={material} frustumCulled={false} />;
}

/** The camera glides between chapter viewpoints; the whole set leans gently toward the pointer. */
function CameraRig({ world }: { world: RefObject<Group | null> }) {
  const { camera, size } = useThree();
  // On portrait screens the text spans the full width, so the set is recentred and seen from
  // further back instead of sitting off to the right.
  const portrait = Math.min(1, Math.max(0, (1.1 - size.width / size.height) / 0.6));
  const position = useMemo(() => new Vector3(), []);
  const target = useMemo(() => new Vector3(), []);
  const look = useMemo(() => new Vector3(1.6, -0.6, -1.5), []);
  useFrame((_, delta) => {
    const { index, t } = chapterBlend(CHAPTER_LOOK.length);
    const a = CHAPTER_LOOK[index]!;
    const b = CHAPTER_LOOK[index + 1]!;
    position.set(a.cam[0] + (b.cam[0] - a.cam[0]) * t, a.cam[1] + (b.cam[1] - a.cam[1]) * t, a.cam[2] + (b.cam[2] - a.cam[2]) * t);
    target.set(a.look[0] + (b.look[0] - a.look[0]) * t, a.look[1] + (b.look[1] - a.look[1]) * t, a.look[2] + (b.look[2] - a.look[2]) * t);
    if (portrait > 0) {
      const shift = 3.0 * portrait;
      position.x += shift;
      target.x += shift;
      position.z += 6.5 * portrait;
      position.y += 1.2 * portrait;
    }
    const k = stage.paused ? 1 : 1 - Math.pow(0.002, Math.min(delta, 0.05));
    camera.position.lerp(position, k);
    look.lerp(target, k);
    camera.lookAt(look);
    if (world.current) {
      const g = world.current;
      g.rotation.y += (stage.pointerX * 0.07 - g.rotation.y) * (stage.paused ? 1 : Math.min(1, delta * 2));
      g.rotation.x += (stage.pointerY * 0.025 - g.rotation.x) * (stage.paused ? 1 : Math.min(1, delta * 2));
    }
  });
  return null;
}

/** Lets the page ask for a frame while the render loop is paused. */
function Invalidator() {
  const { invalidate } = useThree();
  useEffect(() => {
    stage.invalidate = () => invalidate();
    invalidate();
    return () => {
      stage.invalidate = null;
    };
  }, [invalidate]);
  return null;
}

/** Lowers the pixel ratio, then reports a lower tier, when frames stay slow. */
function FrameBudget({ onSlow }: { onSlow: () => void }) {
  const { setDpr, gl } = useThree();
  const samples = useRef<number[]>([]);
  const strikes = useRef(0);
  useFrame((_, delta) => {
    if (stage.paused) return;
    samples.current.push(delta);
    if (samples.current.length < 90) return;
    const average = samples.current.reduce((a, b) => a + b, 0) / samples.current.length;
    samples.current = [];
    if (average > 1 / 40) {
      strikes.current += 1;
      const dpr = gl.getPixelRatio();
      if (dpr > 1) setDpr(Math.max(1, dpr - 0.25));
      else if (strikes.current >= 2) onSlow();
    }
  });
  return null;
}

function World({ tier, strata, theme, measures }: { tier: Exclude<Tier, "static">; strata: number; theme: Theme; measures: Measures | null }) {
  const world = useRef<Group>(null);
  return (
    <>
      <CameraRig world={world} />
      <group ref={world}>
        <Plates
          count={PLATE_COUNT[tier]}
          strata={strata}
          theme={theme}
          measures={measures}
          lightSize={tier === "low" ? 128 : 256}
          lightEvery={tier === "low" ? 3 : 1}
        />
        <Filament strata={strata} theme={theme} />
        <Beam theme={theme} />
        <EvidenceDust count={DUST[tier]} theme={theme} />
      </group>
    </>
  );
}

export default function StrataScene({
  tier,
  strata,
  theme,
  measures,
  running,
  onSlow,
}: {
  tier: Exclude<Tier, "static">;
  strata: number;
  theme: Theme;
  measures: Measures | null;
  running: boolean;
  onSlow: () => void;
}) {
  return (
    <Canvas
      aria-hidden
      dpr={[1, tier === "low" ? 1.25 : 1.75]}
      frameloop={running ? "always" : "demand"}
      camera={{ position: [-0.6, 0.9, 9.6], fov: 40, near: 0.1, far: 80 }}
      gl={{ antialias: tier !== "low", alpha: true, powerPreference: "high-performance" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <World tier={tier} strata={strata} theme={theme} measures={measures} />
      <FrameBudget onSlow={onSlow} />
      <Invalidator />
    </Canvas>
  );
}
