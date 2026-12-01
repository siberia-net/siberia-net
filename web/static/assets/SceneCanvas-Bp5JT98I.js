import{r as e,j as t,D as L,S as ae}from"./index-E78B0LmU.js";import{u as ne,a as Z,P as K,S as ie,A as $,b as se,c as q,T as ce,C as le,d as ue,I as ve,B as me,e as H}from"./react-three-fiber.esm-uBl82KV3.js";const D=2.55,Q=1.9125;function W(o,a,i){const f=Math.min(1,Math.max(0,(i-o)/(a-o)));return f*f*(3-2*f)}function fe({active:o,progress:a,handoff:i,onHandoff:f,onReady:v}){const s=ne(ce,[L.original,L.frames,L.vegetation]),r=e.useRef(null),c=e.useRef(null),p=e.useRef(null),d=e.useRef(null),M=e.useRef(null),z=e.useRef(null),S=e.useRef(null),b=e.useRef(null),m=e.useRef(null),j=e.useRef(o);j.current=o;const R=e.useRef(!1),{size:w,camera:P}=Z(),x=e.useMemo(()=>new K(D,Q),[]),l=e.useMemo(()=>new K(D+.045,Q+.045),[]),B=e.useMemo(()=>({uSweep:{value:-.2},uIntensity:{value:0}}),[]),C=e.useMemo(()=>new ie({transparent:!0,depthWrite:!1,blending:$,uniforms:B,vertexShader:`
          varying vec2 vUv;
          void main() {
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `,fragmentShader:`
          uniform float uSweep;
          uniform float uIntensity;
          varying vec2 vUv;
          void main() {
            float band = exp(-pow((vUv.x - uSweep) / 0.09, 2.0));
            float falloff = smoothstep(0.0, 0.12, vUv.y) * smoothstep(1.0, 0.82, vUv.y);
            gl_FragColor = vec4(1.0, 0.77, 0.43, band * falloff * uIntensity);
          }
        `}),[B]);return e.useEffect(()=>{s.forEach(g=>{g.colorSpace=se,g.anisotropy=4}),v()},[s,v]),e.useEffect(()=>()=>{x.dispose(),l.dispose(),C.dispose()},[x,l,C]),q(()=>{if(!r.current)return;const g=a.current,n=W(.008,.19,g),u=j.current,h=i.current,U=h?1-W(w.height*.4,w.height*1.06,h.top):0,E=W(.18,.55,U),F=1-W(.78,.9,U),T=W(.02,.09,n),A=U>.9;A!==R.current&&(R.current=A,f(A));const y=1-E,ee=u==="frames"?1:u==="vegetation"?.12:n>.06?.3:0,te=u==="vegetation"?.95:u==="frames"?.18:n>.06?.34:0,_=.14;if(d.current&&(d.current.opacity+=(F*T-d.current.opacity)*_),M.current&&(M.current.opacity+=(ee*F*T-M.current.opacity)*_),z.current&&(z.current.opacity+=(te*F*T-z.current.opacity)*_),S.current){const I=(u==="frames"?.6:n>.06?.32:.2)*F*T;S.current.opacity+=(I-S.current.opacity)*_}if(b.current){const I=(u==="vegetation"?.6:n>.06?.3:.18)*F*T;b.current.opacity+=(I-b.current.opacity)*_}if(m.current){const I=(u==="original"?.52:.38)*F*T;m.current.opacity+=(I-m.current.opacity)*_}const oe=u==="frames"?.46:u==="vegetation"?.12:-.06,re=u==="vegetation"?.52:u==="frames"?.16:-.12;c.current&&(c.current.position.z=(oe+n*(u==="frames"?.12:u==="vegetation"?.3:0))*y,c.current.position.x=n*.3*y,c.current.position.y=n*.16*y,c.current.rotation.z=n*.035*y),p.current&&(p.current.position.z=(re+n*(u==="vegetation"?.16:u==="frames"?.62:0))*y,p.current.position.x=n*.44*y,p.current.position.y=n*.24*y,p.current.rotation.z=n*.07*y),B.uSweep.value=-.2+n*1.4,B.uIntensity.value=Math.sin(n*Math.PI)*.46*y;const N=Math.tan(P.fov*Math.PI/360)*P.position.z,O=N*(w.width/w.height),k=.9,V=O-D*k/2-.5,G=.02,X=h?((h.left+h.width/2)/w.width*2-1)*O:V,Y=h?(1-2*(h.top+h.height/2)/w.height)*N:G,J=h?h.width/w.width*(2*O)/D:k;E>.35&&h?(r.current.rotation.set(0,0,0),r.current.position.set(X,Y,0),r.current.scale.setScalar(J),c.current?.position.set(0,0,0),p.current?.position.set(0,0,0)):(r.current.rotation.y+=((-.1+n*.62)*y-r.current.rotation.y)*.11,r.current.rotation.x+=((.02+n*.24)*y-r.current.rotation.x)*.11,r.current.position.x+=(V+(X-V)*E-r.current.position.x)*.11,r.current.position.y+=(G+(Y-G)*E-r.current.position.y)*.11,r.current.scale.setScalar(k+(J-k)*E)),r.current.visible=F*T>.01}),t.jsxs("group",{ref:r,position:[1.85,.02,0],children:[t.jsx("mesh",{geometry:l,position:[0,0,-.012],renderOrder:2,children:t.jsx("meshBasicMaterial",{ref:m,color:"#9b9488",transparent:!0,opacity:.5,depthWrite:!1})}),t.jsx("mesh",{geometry:x,renderOrder:3,children:t.jsx("meshBasicMaterial",{ref:d,map:s[0],transparent:!0,opacity:1,toneMapped:!1})}),t.jsxs("group",{ref:c,children:[t.jsx("mesh",{geometry:l,position:[0,0,-.012],renderOrder:2,children:t.jsx("meshBasicMaterial",{ref:S,color:"#9b9488",transparent:!0,opacity:0,depthWrite:!1})}),t.jsx("mesh",{geometry:x,renderOrder:3,children:t.jsx("meshBasicMaterial",{ref:M,map:s[1],transparent:!0,opacity:0,toneMapped:!1})})]}),t.jsxs("group",{ref:p,children:[t.jsx("mesh",{geometry:l,position:[0,0,-.012],renderOrder:2,children:t.jsx("meshBasicMaterial",{ref:b,color:"#9b9488",transparent:!0,opacity:0,depthWrite:!1})}),t.jsx("mesh",{geometry:x,renderOrder:3,children:t.jsx("meshBasicMaterial",{ref:z,map:s[2],transparent:!0,opacity:0,toneMapped:!1})})]}),t.jsx("mesh",{geometry:x,position:[0,0,.86],renderOrder:4,material:C})]})}const pe=`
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
`,de=`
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
    float fresnel = pow(1.0 - max(dot(n, viewDir), 0.0), 2.7);

    vec3 deep = vec3(0.042, 0.052, 0.043);
    vec3 mineral = vec3(0.42, 0.33, 0.19);
    vec3 base = mix(deep, mineral, smoothstep(0.05, 0.92, vNoise));
    base = mix(base, vec3(0.46, 0.23, 0.12), uMorph * 0.3);

    vec3 color = base * (0.3 + key * 1.05);
    color += vec3(0.33, 0.39, 0.23) * fill * 0.12;
    color += vec3(0.94, 0.62, 0.33) * fresnel * (0.34 + uBloom * 0.55);

    float strata = smoothstep(0.43, 0.52, fract(vNoise * 4.6 + vWorld.y * 0.8));
    color += vec3(0.36, 0.29, 0.17) * strata * 0.1;

    float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233)) + uTime) * 43758.5453);
    color += (grain - 0.5) * 0.024;

    gl_FragColor = vec4(color, uFade);
  }
`,xe=`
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
`,he=`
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
`,ye=`
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`,ge=`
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
`;function Me(o){let a=o;return()=>(a=a*16807%2147483647,(a-1)/2147483646)}function we(o){const a=Me(20261128),i=new Float32Array(o*3),f=new Float32Array(o),v=new Float32Array(o);for(let r=0;r<o;r+=1){const c=1.25+a()*1.45,p=a()*Math.PI*2,d=Math.acos(2*a()-1);i[r*3]=Math.sin(d)*Math.cos(p)*c,i[r*3+1]=Math.cos(d)*c,i[r*3+2]=Math.sin(d)*Math.sin(p)*c,f[r]=a(),v[r]=.25+a()*.85}const s=new me;return s.setAttribute("position",new H(i,3)),s.setAttribute("aSeed",new H(f,1)),s.setAttribute("aScale",new H(v,1)),s}function Se({progress:o,quality:a,reduced:i,onSlowFrame:f}){const v=e.useRef(null),s=e.useRef(null),r=e.useRef(null),{pointer:c,camera:p}=Z(),d=e.useRef(0),M=e.useRef(0),z=a==="high"?3:a==="medium"?2:1,S=e.useMemo(()=>new ve(1,z),[z]),b=e.useMemo(()=>we(a==="high"?760:a==="medium"?340:130),[a]),m=e.useMemo(()=>({uTime:{value:0},uMorph:{value:0},uBloom:{value:0},uFade:{value:1},uPointerX:{value:0},uPointerY:{value:0}}),[]),j=e.useMemo(()=>({uTime:{value:0},uMorph:{value:0},uPixelRatio:{value:Math.min(window.devicePixelRatio||1,2)}}),[]),R=e.useMemo(()=>({uTime:{value:0},uOpacity:{value:0}}),[a]);return e.useEffect(()=>()=>{S.dispose(),b.dispose()},[S,b]),q((w,P)=>{if(!v.current)return;const x=w.clock.elapsedTime,l=o.current,B=Math.sin(x*.42)*.02;m.uTime.value=x,m.uMorph.value=l,m.uBloom.value=Math.max(0,Math.sin(l*Math.PI))*.9;const C=l<.12?.22+(1-l/.12)*.78:l>.86?.22+(l-.86)/.14*.78:.22;m.uFade.value+=(C-m.uFade.value)*.04,m.uPointerX.value=c.x,m.uPointerY.value=c.y,j.uTime.value=x,j.uMorph.value=l,j.uPixelRatio.value=Math.min(window.devicePixelRatio||1,2),R.uTime.value=x,R.uOpacity.value=Math.min(1,l*3.5)*.48*Math.max(.3,C),v.current.scale.setScalar(1.34+B),v.current.rotation.y+=P*(i?0:.1),v.current.rotation.x+=(c.y*.18+l*.22-v.current.rotation.x)*.035,s.current&&(s.current.rotation.y-=P*(i?0:.035),s.current.rotation.z=Math.sin(x*.08)*.08),r.current&&(r.current.rotation.z+=P*(i?0:.02));const g=p;g.position.x+=(c.x*.32-g.position.x)*.02,g.position.y+=(c.y*.2-g.position.y)*.02,g.lookAt(0,0,0),d.current+=1,M.current+=P,M.current>2&&(d.current/M.current<38&&!i&&f(),d.current=0,M.current=0)}),t.jsxs("group",{ref:v,children:[t.jsx("mesh",{geometry:S,children:t.jsx("shaderMaterial",{vertexShader:pe,fragmentShader:de,uniforms:m,transparent:!0,depthWrite:!1})}),a!=="low"&&t.jsx("points",{ref:s,geometry:b,children:t.jsx("shaderMaterial",{vertexShader:xe,fragmentShader:he,uniforms:j,transparent:!0,depthWrite:!1,blending:$})}),a!=="low"&&t.jsxs("mesh",{ref:r,rotation:[-Math.PI/2,0,0],position:[0,-1.5,0],children:[t.jsx("planeGeometry",{args:[4,4]}),t.jsx("shaderMaterial",{vertexShader:ye,fragmentShader:ge,uniforms:R,transparent:!0,depthWrite:!1})]})]})}function be(o){return t.jsxs(le,{camera:{position:[0,0,6.2],fov:38,near:.1,far:40},dpr:o.quality==="high"?[1,1.8]:o.quality==="medium"?[.8,1.25]:1,gl:{antialias:!0,alpha:!0,powerPreference:"high-performance"},frameloop:o.paused?"never":"always",onCreated:({gl:a})=>{a.toneMapping=ue,a.toneMappingExposure=1.08,a.domElement.addEventListener("webglcontextlost",i=>{i.preventDefault(),o.onFail()},{once:!0})},children:[t.jsx(Se,{...o}),o.layers3d&&t.jsx(fe,{active:o.active,progress:o.layerProgress,handoff:o.handoff,onHandoff:o.onHandoff,onReady:()=>{}})]})}function Pe(o){const[a,i]=e.useState(()=>document.visibilityState==="visible"),[f,v]=e.useState(!1);if(e.useEffect(()=>{const r=()=>i(document.visibilityState==="visible");return document.addEventListener("visibilitychange",r),()=>document.removeEventListener("visibilitychange",r)},[]),f||!o.webgl)return t.jsx("div",{className:"scene-canvas",children:t.jsx(ae,{})});const s=()=>{v(!0),o.onFailure()};return t.jsx("div",{className:"scene-canvas",children:t.jsx(be,{...o,paused:o.paused||!a,onFail:s})})}export{Pe as SceneCanvas};
