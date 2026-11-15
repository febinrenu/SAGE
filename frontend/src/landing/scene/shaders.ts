/**
 * Shaders for the Strata scene. Plates are glass: a fresnel rim, a faint gradient body, frost
 * (grain and opacity) for superseded pages, a chromatic split of the rim for disagreement, and a
 * lime glow for evidence that supports an answer. All of it is driven per instance.
 */

export const plateVertex = /* glsl */ `
  attribute float aFrost;
  attribute float aSplit;
  attribute float aGlow;
  attribute float aAlpha;
  varying vec3 vNormal;
  varying vec3 vView;
  varying vec3 vWorld;
  varying vec2 vUv;
  varying float vFrost;
  varying float vSplit;
  varying float vGlow;
  varying float vAlpha;

  void main() {
    vec4 world = modelMatrix * instanceMatrix * vec4(position, 1.0);
    vWorld = world.xyz;
    vNormal = normalize(mat3(modelMatrix * instanceMatrix) * normal);
    vView = normalize(cameraPosition - world.xyz);
    vUv = uv;
    vFrost = aFrost;
    vSplit = aSplit;
    vGlow = aGlow;
    vAlpha = aAlpha;
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`;

export const plateFragment = /* glsl */ `
  uniform float uTime;
  uniform float uAberration;
  uniform vec3 uBody;
  uniform vec3 uRim;
  uniform vec3 uAqua;
  uniform vec3 uLime;
  uniform vec3 uLavender;
  uniform vec3 uFrost;
  uniform vec2 uPointer;
  varying vec3 vNormal;
  varying vec3 vView;
  varying vec3 vWorld;
  varying vec2 vUv;
  varying float vFrost;
  varying float vSplit;
  varying float vGlow;
  varying float vAlpha;

  float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
  }

  void main() {
    vec3 n = normalize(vNormal);
    vec3 v = normalize(vView);
    float facing = abs(dot(n, v));
    float fresnel = pow(1.0 - facing, 2.4);

    // A soft gradient across the plate, bent slightly by the pointer (fake refraction).
    float sweep = smoothstep(0.0, 1.0, vUv.x * 0.8 + vUv.y * 0.4 + uPointer.x * 0.15);
    vec3 color = mix(uBody, uAqua, 0.35 + 0.4 * sweep);
    color += uRim * fresnel * 0.9;

    // Disagreement: the rim splits into two hues that drift apart.
    float split = clamp(vSplit + uAberration * 0.35, 0.0, 1.0);
    float band = smoothstep(0.35, 0.65, fract(vUv.x * 2.0 + uTime * 0.04));
    vec3 fringe = mix(uLavender, uAqua, band);
    color = mix(color, fringe, split * (0.35 + fresnel));

    // Superseded: frosted glass, grainy and quieter.
    float grain = hash(gl_FragCoord.xy * 0.75 + floor(uTime * 8.0));
    color = mix(color, uFrost + (grain - 0.5) * 0.08, vFrost * 0.75);

    // Evidence: the plate lights up.
    color = mix(color, uLime, vGlow * (0.4 + 0.6 * fresnel));

    float alpha = 0.16 + fresnel * 0.55 + vFrost * 0.42 + vGlow * 0.38;
    gl_FragColor = vec4(color, clamp(alpha * vAlpha, 0.0, 1.0));
  }
`;

export const filamentVertex = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

export const filamentFragment = /* glsl */ `
  uniform float uTime;
  uniform float uOpacity;
  uniform vec3 uLime;
  varying vec2 vUv;
  void main() {
    float pulse = smoothstep(0.0, 0.08, fract(vUv.x - uTime * 0.12)) * (1.0 - smoothstep(0.08, 0.22, fract(vUv.x - uTime * 0.12)));
    float alpha = uOpacity * (0.55 + 0.45 * pulse);
    gl_FragColor = vec4(uLime + pulse * 0.25, alpha);
  }
`;

export const beamVertex = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vView;
  void main() {
    vUv = uv;
    vec4 world = modelMatrix * vec4(position, 1.0);
    vNormal = normalize(mat3(modelMatrix) * normal);
    vView = normalize(cameraPosition - world.xyz);
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`;

export const beamFragment = /* glsl */ `
  uniform float uOpacity;
  uniform float uTime;
  uniform vec3 uColor;
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vView;
  void main() {
    float edge = pow(abs(dot(normalize(vNormal), normalize(vView))), 1.5);
    float along = smoothstep(0.0, 0.25, vUv.y) * (1.0 - smoothstep(0.75, 1.0, vUv.y));
    float shimmer = 0.85 + 0.15 * sin(vUv.y * 30.0 - uTime * 2.0);
    gl_FragColor = vec4(uColor, uOpacity * edge * along * shimmer * 0.35);
  }
`;
