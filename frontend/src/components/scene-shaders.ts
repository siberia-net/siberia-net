export const coreVertex = /* glsl */ `
  uniform float uTime;
  uniform float uMorph;
  uniform float uBloom;
  uniform float uFade;
  uniform float uPointerX;
  uniform float uPointerY;

  varying vec3 vWorld;
  varying float vNoise;

  vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
  vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
  vec4 permute(vec4 x) { return mod289(((x * 34.0) + 1.0) * x); }
  vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }

  float snoise(vec3 v) {
    const vec2 C = vec2(1.0 / 6.0, 1.0 / 3.0);
    const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
    vec3 i = floor(v + dot(v, C.yyy));
    vec3 x0 = v - i + dot(i, C.xxx);
    vec3 g = step(x0.yzx, x0.xyz);
    vec3 l = 1.0 - g;
    vec3 i1 = min(g.xyz, l.zxy);
    vec3 i2 = max(g.xyz, l.zxy);
    vec3 x1 = x0 - i1 + C.xxx;
    vec3 x2 = x0 - i2 + C.yyy;
    vec3 x3 = x0 - D.yyy;
    i = mod289(i);
    vec4 p = permute(permute(permute(
      i.z + vec4(0.0, i1.z, i2.z, 1.0))
      + i.y + vec4(0.0, i1.y, i2.y, 1.0))
      + i.x + vec4(0.0, i1.x, i2.x, 1.0));
    float n_ = 0.142857142857;
    vec3 ns = n_ * D.wyz - D.xzx;
    vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
    vec4 x_ = floor(j * ns.z);
    vec4 y_ = floor(j - 7.0 * x_);
    vec4 x = x_ * ns.x + ns.yyyy;
    vec4 y = y_ * ns.x + ns.yyyy;
    vec4 h = 1.0 - abs(x) - abs(y);
    vec4 b0 = vec4(x.xy, y.xy);
    vec4 b1 = vec4(x.zw, y.zw);
    vec4 s0 = floor(b0) * 2.0 + 1.0;
    vec4 s1 = floor(b1) * 2.0 + 1.0;
    vec4 sh = -step(h, vec4(0.0));
    vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
    vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
    vec3 p0 = vec3(a0.xy, h.x);
    vec3 p1 = vec3(a0.zw, h.y);
    vec3 p2 = vec3(a1.xy, h.z);
    vec3 p3 = vec3(a1.zw, h.w);
    vec4 norm = taylorInvSqrt(vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
    p0 *= norm.x;
    p1 *= norm.y;
    p2 *= norm.z;
    p3 *= norm.w;
    vec4 m = max(0.6 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
    m = m * m;
    return 42.0 * dot(m * m, vec4(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
  }

  float fbm(vec3 p) {
    float value = 0.0;
    float amplitude = 0.55;
    for (int i = 0; i < 4; i++) {
      value += amplitude * snoise(p);
      p = p * 2.03 + vec3(7.1, 3.4, 5.7);
      amplitude *= 0.5;
    }
    return value;
  }

  void main() {
    vec3 p = position;
    float n = fbm(p * 1.55 + vec3(0.0, uTime * 0.035, 0.0));
    float n2 = fbm(p * 3.9 - vec3(uTime * 0.022));
    float amount = 0.06 + uMorph * 0.24 + uBloom * 0.11;
    p += normal * (n * amount + n2 * 0.016);

    float angle = uBloom * 0.55 + uTime * 0.01;
    p.xz = mat2(cos(angle), -sin(angle), sin(angle), cos(angle)) * p.xz;

    p.x += uPointerX * 0.045 * (1.0 - abs(p.y));
    p.y += uPointerY * 0.025;

    vNoise = n;
    vWorld = (modelMatrix * vec4(p, 1.0)).xyz;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
  }
`;

export const coreFragment = /* glsl */ `
  uniform float uTime;
  uniform float uMorph;
  uniform float uBloom;
  uniform float uFade;

  varying vec3 vWorld;
  varying float vNoise;

  void main() {
    vec3 n = normalize(cross(dFdx(vWorld), dFdy(vWorld)));
    vec3 viewDir = normalize(cameraPosition - vWorld);
    if (dot(n, viewDir) < 0.0) n = -n;

    float key = max(dot(n, normalize(vec3(-0.45, 0.82, 0.62))), 0.0);
    float fill = max(dot(n, normalize(vec3(0.78, -0.18, 0.45))), 0.0);
    float side = pow(max(dot(n, normalize(vec3(0.96, 0.1, 0.28))), 0.0), 1.35);
    float fresnel = pow(1.0 - max(dot(n, viewDir), 0.0), 2.7);

    vec3 deep = vec3(0.042, 0.052, 0.043);
    vec3 mineral = vec3(0.42, 0.33, 0.19);
    vec3 base = mix(deep, mineral, smoothstep(0.05, 0.92, vNoise));
    base = mix(base, vec3(0.46, 0.23, 0.12), uMorph * 0.3);

    float slide = 0.55 + 0.45 * sin(uTime * 0.22 + vWorld.y * 1.7);
    vec3 color = base * (0.3 + key * 1.05);
    color += vec3(0.33, 0.39, 0.23) * fill * 0.12;
    color += vec3(1.0, 0.76, 0.46) * side * (0.12 + slide * 0.2) * (1.0 - uMorph * 0.55);
    color += vec3(0.94, 0.62, 0.33) * fresnel * (0.34 + uBloom * 0.55);

    float strata = smoothstep(0.43, 0.52, fract(vNoise * 4.6 + vWorld.y * 0.8));
    color += vec3(0.36, 0.29, 0.17) * strata * 0.1;

    float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233)) + uTime) * 43758.5453);
    color += (grain - 0.5) * 0.024;

    gl_FragColor = vec4(color, uFade);
  }
`;

export const particleVertex = /* glsl */ `
  attribute float aSeed;
  attribute float aScale;

  uniform float uTime;
  uniform float uPixelRatio;
  uniform float uMorph;

  varying float vSeed;
  varying float vFade;

  void main() {
    vec3 p = position;
    float speed = 0.05 + aSeed * 0.09;
    p.x += sin(uTime * speed + aSeed * 12.0) * 0.08;
    p.y += cos(uTime * speed * 0.8 + aSeed * 8.0) * 0.1;
    p.z += sin(uTime * speed * 0.6 + aSeed * 19.0) * 0.08;
    p *= 1.0 + uMorph * 0.12;

    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_PointSize = (1.2 + aScale * 2.8) * uPixelRatio * (7.0 / -mv.z);
    gl_Position = projectionMatrix * mv;

    vSeed = aSeed;
    vFade = smoothstep(14.0, 3.0, -mv.z);
  }
`;

export const particleFragment = /* glsl */ `
  uniform float uMorph;
  varying float vSeed;
  varying float vFade;

  void main() {
    vec2 point = gl_PointCoord - 0.5;
    float dist = length(point);
    if (dist > 0.5) discard;
    float alpha = smoothstep(0.5, 0.05, dist) * (0.24 + vSeed * 0.32);
    vec3 warm = vec3(0.92, 0.60, 0.31);
    vec3 moss = vec3(0.47, 0.56, 0.34);
    vec3 color = mix(moss, warm, smoothstep(0.2, 0.9, vSeed + uMorph * 0.25));
    gl_FragColor = vec4(color, alpha * vFade);
  }
`;

export const ringVertex = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

export const ringFragment = /* glsl */ `
  uniform float uTime;
  uniform float uOpacity;
  varying vec2 vUv;

  void main() {
    vec2 p = vUv - 0.5;
    float d = length(p) * 2.0;
    float ring = smoothstep(0.61, 0.625, d) * smoothstep(0.70, 0.682, d);
    float angle = atan(p.y, p.x) / 6.2831853 + 0.5;
    float ticks = step(0.86, fract(angle * 72.0 + uTime * 0.018));
    float alpha = (ring * 0.28 + ring * ticks * 0.42) * uOpacity;
    gl_FragColor = vec4(vec3(0.79, 0.64, 0.43), alpha);
  }
`;
