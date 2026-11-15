/**
 * Shaders for the Strata scene.
 *
 * Plates are thick glass lit by an analytic photo studio: a bright sky, a large overhead softbox
 * and two strip lights. Reflections pick up the softboxes as long highlights; refraction is
 * sampled per colour channel at slightly different indices, so bevelled edges disperse into
 * spectral fringes. Superseded pages frost (the softboxes blur and the glass turns milky),
 * disagreeing pages gain an iridescent thin-film sheen, and evidence glows lime from inside.
 *
 * Below the plates a studio floor catches what they do to the light: soft contact shadows, and
 * caustics where light passes through glowing (lime) or disagreeing (spectral) glass. Both come
 * from one small top-down render of the plates, blurred.
 */

const STUDIO = /* glsl */ `
  uniform vec3 uSky;
  uniform vec3 uHorizon;
  uniform vec3 uGround;
  uniform float uLightStrength;

  float softbox(vec3 d, vec3 center, vec2 size, float soft) {
    float facing = dot(d, center);
    if (facing <= 0.0) return 0.0;
    vec3 t = normalize(cross(center, vec3(0.0, 1.0, 0.001)));
    vec3 b = cross(t, center);
    vec2 p = vec2(dot(d, t), dot(d, b)) / facing;
    vec2 q = abs(p) - size;
    float dist = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
    return 1.0 - smoothstep(-soft, soft, dist);
  }

  vec3 studio(vec3 d, float rough) {
    float up = d.y;
    vec3 col = mix(uGround, uHorizon, smoothstep(-0.35, 0.02, up));
    col = mix(col, uSky, smoothstep(0.02, 0.75, up));
    float soft = 0.025 + rough * 0.6;
    float lights = softbox(d, normalize(vec3(0.15, 1.0, 0.35)), vec2(0.75, 0.32), soft) * 1.35
                 + softbox(d, normalize(vec3(-1.0, 0.25, 0.55)), vec2(0.07, 0.7), soft) * 1.1
                 + softbox(d, normalize(vec3(1.0, 0.15, 0.25)), vec2(0.05, 0.6), soft) * 0.75;
    return col + vec3(1.0, 0.995, 0.985) * lights * uLightStrength * (1.0 - rough * 0.55);
  }
`;

export const plateVertex = /* glsl */ `
  attribute float aFrost;
  attribute float aSplit;
  attribute float aGlow;
  attribute float aAlpha;
  varying vec3 vNormal;
  varying vec3 vObjectNormal;
  varying vec3 vView;
  varying vec3 vLocal;
  varying float vFrost;
  varying float vSplit;
  varying float vGlow;
  varying float vAlpha;

  void main() {
    vec4 world = modelMatrix * instanceMatrix * vec4(position, 1.0);
    vNormal = normalize(mat3(modelMatrix * instanceMatrix) * normal);
    vObjectNormal = normal;
    vView = normalize(cameraPosition - world.xyz);
    vLocal = position;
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
  uniform vec3 uTint;
  uniform vec3 uEdge;
  uniform vec3 uLime;
  uniform vec3 uFrost;
  uniform vec3 uKey;
  uniform float uOpacity;
  varying vec3 vNormal;
  varying vec3 vObjectNormal;
  varying vec3 vView;
  varying vec3 vLocal;
  varying float vFrost;
  varying float vSplit;
  varying float vGlow;
  varying float vAlpha;

  ${STUDIO}

  float hash(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
  }

  void main() {
    vec3 n = normalize(vNormal);
    vec3 v = normalize(vView);
    if (!gl_FrontFacing) n = -n;
    float facing = clamp(abs(dot(n, v)), 0.0, 1.0);
    float fresnel = 0.04 + 0.96 * pow(1.0 - facing, 5.0);
    // Bevels and sides: where the surface turns away from the plate's faces.
    float edge = 1.0 - abs(normalize(vObjectNormal).y);
    float rough = vFrost * 0.85;

    vec3 reflected = studio(reflect(-v, n), rough);

    // Refraction per channel: the spread grows with disagreement, so split plates disperse more.
    float spread = 0.018 + vSplit * 0.05 + uAberration * 0.015;
    vec3 refracted = vec3(
      studio(refract(-v, n, 1.0 / (1.45 - spread)), rough).r,
      studio(refract(-v, n, 1.0 / 1.45), rough).g,
      studio(refract(-v, n, 1.0 / (1.45 + spread)), rough).b
    );

    vec3 color = mix(refracted * uTint, reflected, clamp(fresnel + edge * 0.25, 0.0, 1.0));
    // Glass edges look into the slab's length: deep, slightly green, with a bright core line.
    float sideOn = smoothstep(0.55, 1.0, edge);
    color = mix(color, uEdge * (0.8 + 0.5 * reflected), sideOn * 0.55 * (1.0 - vFrost));

    // A key light glint on the faces and bevels.
    vec3 h = normalize(uKey + v);
    color += vec3(1.0) * pow(max(dot(n, h), 0.0), mix(420.0, 40.0, rough)) * (1.4 - rough);

    // Disagreement: a thin-film sheen that shifts with the viewing angle.
    vec3 film = 0.5 + 0.5 * cos(6.2831 * (vec3(0.0, 0.33, 0.67) + facing * 1.6 + vLocal.x * 0.4 + uTime * 0.05));
    color = mix(color, color * 0.55 + film * 0.6, vSplit * (0.25 + 0.55 * (1.0 - facing)));

    // Superseded: milky, grainy glass.
    float grain = hash(gl_FragCoord.xy * 0.73 + floor(uTime * 6.0));
    color = mix(color, uFrost + (grain - 0.5) * 0.06, vFrost * 0.62);

    // Evidence: lime light from inside the glass, strongest at the edges.
    color = mix(color, uLime, vGlow * (0.28 + 0.4 * (1.0 - fresnel)));
    color += uLime * edge * vGlow * 0.55;

    float alpha = 0.26 + fresnel * 0.7 + edge * 0.65 + vFrost * 0.38 + vGlow * 0.22;
    gl_FragColor = vec4(color, clamp(alpha, 0.0, 1.0) * vAlpha * uOpacity);
  }
`;

/** Top-down pass: R = how much a plate blocks light here, G = lime light through it, B = split light. */
export const shadowVertex = /* glsl */ `
  attribute float aFrost;
  attribute float aSplit;
  attribute float aGlow;
  attribute float aAlpha;
  uniform float uFloor;
  varying float vHeight;
  varying float vFrost;
  varying float vSplit;
  varying float vGlow;
  varying float vAlpha;
  void main() {
    vec4 world = modelMatrix * instanceMatrix * vec4(position, 1.0);
    vHeight = max(world.y - uFloor, 0.0);
    vFrost = aFrost;
    vSplit = aSplit;
    vGlow = aGlow;
    vAlpha = aAlpha;
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`;

export const shadowFragment = /* glsl */ `
  varying float vHeight;
  varying float vFrost;
  varying float vSplit;
  varying float vGlow;
  varying float vAlpha;
  void main() {
    float near = 1.0 - smoothstep(0.0, 7.5, vHeight);
    float block = near * (0.35 + 0.45 * vFrost) * vAlpha;
    float lime = vGlow * (1.0 - smoothstep(0.0, 9.0, vHeight)) * vAlpha;
    float split = vSplit * (1.0 - smoothstep(0.0, 9.0, vHeight)) * vAlpha;
    gl_FragColor = vec4(block, lime, split, 1.0);
  }
`;

export const blurVertex = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

export const blurFragment = /* glsl */ `
  uniform sampler2D uInput;
  uniform vec2 uStep;
  varying vec2 vUv;
  void main() {
    vec4 sum = texture2D(uInput, vUv) * 0.2270;
    sum += (texture2D(uInput, vUv + uStep * 1.3846) + texture2D(uInput, vUv - uStep * 1.3846)) * 0.3162;
    sum += (texture2D(uInput, vUv + uStep * 3.2308) + texture2D(uInput, vUv - uStep * 3.2308)) * 0.0703;
    gl_FragColor = sum;
  }
`;

export const floorVertex = /* glsl */ `
  varying vec3 vWorld;
  void main() {
    vec4 world = modelMatrix * vec4(position, 1.0);
    vWorld = world.xyz;
    gl_Position = projectionMatrix * viewMatrix * world;
  }
`;

export const floorFragment = /* glsl */ `
  uniform sampler2D uLight;
  uniform vec4 uBounds;
  uniform float uTime;
  uniform vec3 uShadow;
  uniform vec3 uLime;
  uniform float uShadowStrength;
  uniform float uCausticStrength;
  uniform vec3 uBeam;
  uniform float uBeamStrength;
  uniform float uLayer;
  varying vec3 vWorld;

  // Water-like caustic network (after a well-known procedural pattern).
  float caustic(vec2 p, float t) {
    vec2 i = p;
    float c = 1.0;
    float inten = 0.005;
    for (int n = 0; n < 4; n++) {
      float tt = t * (1.0 - (3.5 / float(n + 1)));
      i = p + vec2(cos(tt - i.x) + sin(tt + i.y), sin(tt - i.y) + cos(tt + i.x));
      c += 1.0 / length(vec2(p.x / (sin(i.x + tt) / inten), p.y / (cos(i.y + tt) / inten)));
    }
    c /= 4.0;
    c = 1.17 - pow(c, 1.4);
    return clamp(pow(abs(c), 8.0), 0.0, 1.0);
  }

  vec3 spectrum(float x) {
    return 0.5 + 0.5 * cos(6.2831 * (vec3(0.0, 0.33, 0.67) + x));
  }

  void main() {
    vec2 uv = (vWorld.xz - uBounds.xy) / (uBounds.zw - uBounds.xy);
    vec4 light = texture2D(uLight, uv);
    float inside = smoothstep(0.0, 0.08, uv.x) * smoothstep(1.0, 0.92, uv.x) * smoothstep(0.0, 0.08, uv.y) * smoothstep(1.0, 0.92, uv.y);

    float shadow = clamp(light.r * 2.2, 0.0, 1.0) * uShadowStrength;
    vec2 p = vWorld.xz * 2.4;
    float c = caustic(p, uTime * 0.6);
    float c2 = caustic(p * 1.3 + 7.0, uTime * 0.5);
    vec3 lime = uLime * clamp(light.g * 3.0, 0.0, 1.0) * (0.35 + 1.4 * c);
    vec3 rainbow = spectrum(vWorld.x * 0.35 + vWorld.z * 0.2 + uTime * 0.04) * clamp(light.b * 3.0, 0.0, 1.0) * (0.25 + 1.5 * c2);

    // The spotlight's pool on the floor.
    float pool = 1.0 - smoothstep(0.0, uBeam.z, length(vWorld.xz - uBeam.xy));
    vec3 beamLight = uLime * pool * uBeamStrength * (0.5 + 0.8 * c);

    if (uLayer < 0.5) {
      // Shadow catcher: transparent except where the glass blocks the light.
      gl_FragColor = vec4(uShadow, clamp(shadow, 0.0, 0.9) * inside);
      return;
    }
    vec3 glow = (lime + rainbow) * uCausticStrength + beamLight;
    float glowAmount = clamp(max(max(glow.r, glow.g), glow.b), 0.0, 1.0);
    gl_FragColor = vec4(glow / max(glowAmount, 0.001), glowAmount * 0.9 * inside);
  }
`;

export const filamentVertex = /* glsl */ `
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

export const filamentFragment = /* glsl */ `
  uniform float uTime;
  uniform float uOpacity;
  uniform vec3 uLime;
  uniform vec3 uCore;
  uniform float uHalo;
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vView;
  void main() {
    float facing = abs(dot(normalize(vNormal), normalize(vView)));
    float pulse = smoothstep(0.0, 0.05, fract(vUv.x * 1.5 - uTime * 0.18)) * (1.0 - smoothstep(0.05, 0.16, fract(vUv.x * 1.5 - uTime * 0.18)));
    float body = uHalo > 0.5 ? pow(facing, 2.2) * 0.45 : 0.75 + 0.25 * facing;
    vec3 color = mix(uLime, uCore, uHalo > 0.5 ? 0.0 : facing * 0.7) + pulse * 0.35;
    gl_FragColor = vec4(color, uOpacity * body * (0.6 + 0.6 * pulse));
  }
`;

export const beamVertex = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vView;
  varying vec3 vWorld;
  void main() {
    vUv = uv;
    vec4 world = modelMatrix * vec4(position, 1.0);
    vWorld = world.xyz;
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
  varying vec3 vWorld;
  float hash(float n) { return fract(sin(n) * 43758.5453); }
  void main() {
    float facing = pow(abs(dot(normalize(vNormal), normalize(vView))), 1.6);
    // Bright near the source, fading towards the floor; dust streaks drift through the shaft.
    float along = smoothstep(0.0, 0.2, vUv.y) * (0.35 + 0.65 * vUv.y);
    float streaks = 0.75 + 0.25 * sin(vUv.x * 60.0 + uTime * 0.7) * sin(vUv.x * 23.0 - uTime * 0.4);
    float motes = step(0.996, hash(floor(vWorld.x * 40.0) + floor(vWorld.y * 40.0 - uTime * 6.0) * 57.0));
    gl_FragColor = vec4(uColor + motes * 0.6, uOpacity * (facing * along * streaks * 0.32 + motes * 0.35 * along));
  }
`;
