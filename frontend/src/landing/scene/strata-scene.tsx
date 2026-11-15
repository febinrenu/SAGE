"use client";

import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import {
  AdditiveBlending,
  BoxGeometry,
  BufferAttribute,
  BufferGeometry,
  CatmullRomCurve3,
  Color,
  ConeGeometry,
  DoubleSide,
  InstancedBufferAttribute,
  type InstancedMesh,
  Matrix4,
  NormalBlending,
  type Mesh,
  type Points,
  Quaternion,
  ShaderMaterial,
  TubeGeometry,
  Vector3,
  Euler,
} from "three";

import { palette, type Theme } from "@/design/tokens";

import { stage, PLATE_COUNT, type Tier } from "../stage/store";
import { buildFormations, CHAPTER_LOOK, type PlateState } from "./formations";
import { beamFragment, beamVertex, filamentFragment, filamentVertex, plateFragment, plateVertex } from "./shaders";

const KEYS = ["x", "y", "z", "rotY", "tilt", "scale", "frost", "split", "glow", "alpha"] as const;

function blend(a: PlateState, b: PlateState, t: number, out: PlateState): PlateState {
  for (const key of KEYS) out[key] = a[key] + (b[key] - a[key]) * t;
  return out;
}

function smooth(t: number): number {
  return t * t * (3 - 2 * t);
}

function Plates({ count, strata, theme }: { count: number; strata: number; theme: Theme }) {
  const mesh = useRef<InstancedMesh>(null);
  const formations = useMemo(() => buildFormations(count, strata), [count, strata]);
  const current = useMemo(() => formations[0]!.map((p) => ({ ...p })), [formations]);
  const scratch = useMemo(() => ({ m: new Matrix4(), q: new Quaternion(), e: new Euler(), p: new Vector3(), s: new Vector3(), target: { ...formations[0]![0]! } }), [formations]);
  const geometry = useMemo(() => {
    const g = new BoxGeometry(1.4, 0.045, 0.95);
    for (const name of ["aFrost", "aSplit", "aGlow", "aAlpha"]) {
      g.setAttribute(name, new InstancedBufferAttribute(new Float32Array(count).fill(name === "aAlpha" ? 1 : 0), 1));
    }
    return g;
  }, [count]);
  const material = useMemo(() => {
    const colors = palette[theme];
    return new ShaderMaterial({
      vertexShader: plateVertex,
      fragmentShader: plateFragment,
      transparent: true,
      depthWrite: false,
      side: DoubleSide,
      uniforms: {
        uTime: { value: 0 },
        uAberration: { value: 0 },
        uPointer: { value: [0, 0] },
        uBody: { value: new Color(theme === "dark" ? "#1c2427" : "#f4f8f9") },
        uRim: { value: new Color(theme === "dark" ? "#9fd3df" : "#ffffff") },
        uAqua: { value: new Color(colors.aqua) },
        uLime: { value: new Color(colors.lime) },
        uLavender: { value: new Color(theme === "dark" ? "#9b84e8" : colors.lavender) },
        uFrost: { value: new Color(theme === "dark" ? "#3a4448" : "#eef1f2") },
      },
    });
  }, [theme]);

  useEffect(() => () => {
    geometry.dispose();
    material.dispose();
  }, [geometry, material]);

  useFrame((state, delta) => {
    const instanced = mesh.current;
    if (!instanced) return;
    const progress = Math.min(Math.max(stage.progress, 0), formations.length - 1);
    const index = Math.min(Math.floor(progress), formations.length - 2);
    const t = smooth(progress - index);
    const from = formations[index]!;
    const to = formations[index + 1]!;
    const ease = stage.paused ? 1 : 1 - Math.pow(0.002, Math.min(delta, 0.05));
    stage.demo += (stage.demoTarget - stage.demo) * (stage.paused ? 1 : 1 - Math.pow(0.05, Math.min(delta, 0.05)));
    const attrs = ["aFrost", "aSplit", "aGlow", "aAlpha"].map((n) => instanced.geometry.getAttribute(n) as InstancedBufferAttribute);
    const time = state.clock.elapsedTime;

    for (let i = 0; i < count; i++) {
      const target = blend(from[i]!, to[i]!, t, scratch.target);
      // The live demo pulls plates toward the beam while a question is in flight.
      if (stage.demo > 0.001 && Math.abs(progress - 7) < 1) {
        const pull = stage.demo * (1 - Math.abs(progress - 7));
        target.x += (2.6 + (i / count - 0.5) * 0.6 - target.x) * pull;
        target.y += ((i / count - 0.5) * 0.4 - target.y) * pull;
        target.glow = Math.max(target.glow, pull * 0.8);
      }
      const c = current[i]!;
      for (const key of KEYS) c[key] += (target[key] - c[key]) * ease;
      const drift = stage.paused ? 0 : Math.sin(time * 0.35 + i * 1.7) * 0.06;
      scratch.p.set(c.x + stage.pointerX * 0.15 * (c.z + 6) * 0.1, c.y + drift, c.z);
      scratch.e.set(c.tilt + stage.pointerY * 0.05, c.rotY + (stage.paused ? 0 : time * 0.02), 0);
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
    for (const a of attrs) a.needsUpdate = true;

    const look = CHAPTER_LOOK[index]!;
    const next = CHAPTER_LOOK[index + 1]!;
    material.uniforms.uTime!.value = stage.paused ? 0 : time;
    material.uniforms.uAberration!.value = look.aberration + (next.aberration - look.aberration) * t;
    material.uniforms.uPointer!.value = [stage.pointerX, stage.pointerY];
  });

  return <instancedMesh ref={mesh} args={[geometry, material, count]} frustumCulled={false} />;
}

function Filament({ strata }: { strata: number }) {
  const ref = useRef<Mesh>(null);
  const { geometry, material } = useMemo(() => {
    const layers = Math.max(3, Math.min(strata, 7));
    const points = Array.from({ length: layers + 2 }, (_, i) => {
      const y = -3.2 + (i / (layers + 1)) * 6.6;
      return new Vector3(3.6 + Math.sin(i * 1.3) * 1.6, y * 0.82, -1.8 + Math.cos(i * 0.9) * 0.6);
    });
    const curve = new CatmullRomCurve3(points);
    return {
      geometry: new TubeGeometry(curve, 160, 0.028, 8, false),
      material: new ShaderMaterial({
        vertexShader: filamentVertex,
        fragmentShader: filamentFragment,
        transparent: true,
        depthWrite: false,
        uniforms: { uTime: { value: 0 }, uOpacity: { value: 0 }, uLime: { value: new Color(palette.light.lime) } },
      }),
    };
  }, [strata]);
  useEffect(() => () => {
    geometry.dispose();
    material.dispose();
  }, [geometry, material]);
  useFrame((state) => {
    const progress = Math.min(Math.max(stage.progress, 0), CHAPTER_LOOK.length - 1);
    const index = Math.min(Math.floor(progress), CHAPTER_LOOK.length - 2);
    const t = smooth(progress - index);
    const opacity = CHAPTER_LOOK[index]!.filament + (CHAPTER_LOOK[index + 1]!.filament - CHAPTER_LOOK[index]!.filament) * t;
    material.uniforms.uOpacity!.value = opacity;
    material.uniforms.uTime!.value = stage.paused ? 0 : state.clock.elapsedTime;
    if (ref.current) ref.current.visible = opacity > 0.01;
  });
  return <mesh ref={ref} geometry={geometry} material={material} />;
}

function Beam({ theme }: { theme: Theme }) {
  const ref = useRef<Mesh>(null);
  const { geometry, material } = useMemo(
    () => ({
      geometry: new ConeGeometry(2.2, 12, 48, 1, true),
      material: new ShaderMaterial({
        vertexShader: beamVertex,
        fragmentShader: beamFragment,
        transparent: true,
        depthWrite: false,
        blending: AdditiveBlending,
        side: DoubleSide,
        uniforms: { uOpacity: { value: 0 }, uTime: { value: 0 }, uColor: { value: new Color(theme === "dark" ? palette.dark.lime : "#9fe36a") } },
      }),
    }),
    [theme],
  );
  useEffect(() => () => {
    geometry.dispose();
    material.dispose();
  }, [geometry, material]);
  useFrame((state) => {
    const progress = Math.min(Math.max(stage.progress, 0), CHAPTER_LOOK.length - 1);
    const index = Math.min(Math.floor(progress), CHAPTER_LOOK.length - 2);
    const t = smooth(progress - index);
    const base = CHAPTER_LOOK[index]!.beam + (CHAPTER_LOOK[index + 1]!.beam - CHAPTER_LOOK[index]!.beam) * t;
    const demo = Math.abs(progress - 7) < 1 ? stage.demo * (1 - Math.abs(progress - 7)) : 0;
    const opacity = Math.max(base, demo);
    material.uniforms.uOpacity!.value = opacity;
    material.uniforms.uTime!.value = stage.paused ? 0 : state.clock.elapsedTime;
    if (ref.current) ref.current.visible = opacity > 0.01;
  });
  return <mesh ref={ref} geometry={geometry} material={material} position={[-3.2, 0, -1]} rotation={[0, 0, Math.PI / 2]} />;
}

/** Dust per tier: fine particles that drift through the strata and gather toward the beam. */
const DUST: Record<Exclude<Tier, "static">, number> = { high: 6000, medium: 3000, low: 1200 };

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
    p.y += cos(t * 0.8 + aSeed * 17.0) * 0.4;
    p.z += sin(t * 0.6 + aSeed * 7.0) * 0.3;
    // Toward the beam's axis (it runs horizontally at y = 0, z = -1) while a question is answered.
    p.yz = mix(p.yz, vec2(0.0, -1.0) + (p.yz - vec2(0.0, -1.0)) * 0.18, uPull * smoothstep(0.2, 1.0, aSeed));
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = (1.2 + aSeed * 2.2) * uPixelRatio * (8.0 / -mv.z);
    vFade = smoothstep(18.0, 4.0, -mv.z) * (0.35 + 0.65 * aSeed);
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
      positions[i * 3 + 1] = (r(2) - 0.5) * 12;
      positions[i * 3 + 2] = -1 - r(3) * 12;
      seeds[i] = r(4);
    }
    const geo = new BufferGeometry();
    geo.setAttribute("position", new BufferAttribute(positions, 3));
    geo.setAttribute("aSeed", new BufferAttribute(seeds, 1));
    const mat = new ShaderMaterial({
      vertexShader: dustVertex,
      fragmentShader: dustFragment,
      transparent: true,
      depthWrite: false,
      blending: theme === "dark" ? AdditiveBlending : NormalBlending,
      uniforms: {
        uTime: { value: 0 },
        uPull: { value: 0 },
        uOpacity: { value: theme === "dark" ? 0.55 : 0.4 },
        uPixelRatio: { value: Math.min(gl.getPixelRatio(), 1.75) },
        uColor: { value: new Color(theme === "dark" ? palette.dark["aqua-deep"] : palette.light.graphite) },
      },
    });
    return { geometry: geo, material: mat };
  }, [count, theme, gl]);
  useEffect(() => () => {
    geometry.dispose();
    material.dispose();
  }, [geometry, material]);
  useFrame((state, delta) => {
    const progress = Math.min(Math.max(stage.progress, 0), CHAPTER_LOOK.length - 1);
    const near = (chapter: number) => Math.max(0, 1 - Math.abs(progress - chapter));
    const target = Math.max(near(4), stage.demo * near(7));
    const uniforms = material.uniforms;
    uniforms.uPull!.value += (target - uniforms.uPull!.value) * Math.min(1, delta * 2.5);
    if (!stage.paused) uniforms.uTime!.value = state.clock.elapsedTime;
  });
  return <points ref={ref} geometry={geometry} material={material} frustumCulled={false} />;
}

function CameraRig() {
  const { camera } = useThree();
  const target = useMemo(() => new Vector3(), []);
  useFrame((_, delta) => {
    const progress = Math.min(Math.max(stage.progress, 0), CHAPTER_LOOK.length - 1);
    const index = Math.min(Math.floor(progress), CHAPTER_LOOK.length - 2);
    const t = smooth(progress - index);
    const a = CHAPTER_LOOK[index]!.cam;
    const b = CHAPTER_LOOK[index + 1]!.cam;
    target.set(a[0] + (b[0] - a[0]) * t + stage.pointerX * 0.35, a[1] + (b[1] - a[1]) * t + stage.pointerY * 0.2, a[2] + (b[2] - a[2]) * t);
    camera.position.lerp(target, stage.paused ? 1 : 1 - Math.pow(0.001, Math.min(delta, 0.05)));
    camera.lookAt(0.8, 0, -1);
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

export default function StrataScene({
  tier,
  strata,
  theme,
  running,
  onSlow,
}: {
  tier: Exclude<Tier, "static">;
  strata: number;
  theme: Theme;
  running: boolean;
  onSlow: () => void;
}) {
  return (
    <Canvas
      aria-hidden
      dpr={[1, tier === "low" ? 1.25 : 1.75]}
      frameloop={running ? "always" : "demand"}
      camera={{ position: [0, 0.4, 9], fov: 42, near: 0.1, far: 60 }}
      gl={{ antialias: tier !== "low", alpha: true, powerPreference: "high-performance" }}
      style={{ position: "absolute", inset: 0 }}
    >
      <CameraRig />
      <Plates count={PLATE_COUNT[tier]} strata={strata} theme={theme} />
      <Filament strata={strata} />
      <Beam theme={theme} />
      <EvidenceDust count={DUST[tier]} theme={theme} />
      <FrameBudget onSlow={onSlow} />
      <Invalidator />
    </Canvas>
  );
}
