import{r as t,j as r,D as L,S as ne}from"./index-DmIG6lE0.js";import{u as ae,a as Z,P as K,S as ie,A as $,b as se,c as q,T as ce,C as ue,d as le,I as ve,B as me,e as H,M as fe}from"./react-three-fiber.esm-BFb7ONtw.js";const D=2.55,Q=1.9125;function W(o,n,l){const p=Math.min(1,Math.max(0,(l-o)/(n-o)));return p*p*(3-2*p)}function pe({active:o,progress:n,handoff:l,onHandoff:p,onReady:d}){const s=ae(ce,[L.original,L.frames,L.vegetation]),e=t.useRef(null),c=t.useRef(null),v=t.useRef(null),m=t.useRef(null),R=t.useRef(null),S=t.useRef(null),w=t.useRef(null),P=t.useRef(null),b=t.useRef(null),T=t.useRef(o);T.current=o;const E=t.useRef(!1),{size:h,camera:B}=Z(),u=t.useMemo(()=>new K(D,Q),[]),M=t.useMemo(()=>new K(D+.045,Q+.045),[]),z=t.useMemo(()=>({uSweep:{value:-.2},uIntensity:{value:0}}),[]),A=t.useMemo(()=>new ie({transparent:!0,depthWrite:!1,blending:$,uniforms:z,vertexShader:`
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
        `}),[z]);return t.useEffect(()=>{s.forEach(x=>{x.colorSpace=se,x.anisotropy=4}),d()},[s,d]),t.useEffect(()=>()=>{u.dispose(),M.dispose(),A.dispose()},[u,M,A]),q(()=>{if(!e.current)return;const x=n.current,i=W(.008,.19,x),a=T.current,f=l.current,_=f?1-W(h.height*.4,h.height*1.06,f.top):0,y=W(.18,.55,_),j=1-W(.78,.9,_),F=W(.02,.09,i),k=_>.9;k!==E.current&&(E.current=k,p(k));const g=1-y,ee=a==="frames"?1:a==="vegetation"?.12:i>.06?.3:0,te=a==="vegetation"?.95:a==="frames"?.18:i>.06?.34:0,C=.14;if(m.current&&(m.current.opacity+=(j*F-m.current.opacity)*C),R.current&&(R.current.opacity+=(ee*j*F-R.current.opacity)*C),S.current&&(S.current.opacity+=(te*j*F-S.current.opacity)*C),w.current){const I=(a==="frames"?.6:i>.06?.32:.2)*j*F;w.current.opacity+=(I-w.current.opacity)*C}if(P.current){const I=(a==="vegetation"?.6:i>.06?.3:.18)*j*F;P.current.opacity+=(I-P.current.opacity)*C}if(b.current){const I=(a==="original"?.52:.38)*j*F;b.current.opacity+=(I-b.current.opacity)*C}const re=a==="frames"?.46:a==="vegetation"?.12:-.06,oe=a==="vegetation"?.52:a==="frames"?.16:-.12;c.current&&(c.current.position.z=(re+i*(a==="frames"?.12:a==="vegetation"?.3:0))*g,c.current.position.x=i*.3*g,c.current.position.y=i*.16*g,c.current.rotation.z=i*.035*g),v.current&&(v.current.position.z=(oe+i*(a==="vegetation"?.16:a==="frames"?.62:0))*g,v.current.position.x=i*.44*g,v.current.position.y=i*.24*g,v.current.rotation.z=i*.07*g),z.uSweep.value=-.2+i*1.4,z.uIntensity.value=Math.sin(i*Math.PI)*.46*g;const N=Math.tan(B.fov*Math.PI/360)*B.position.z,O=N*(h.width/h.height),U=.9,V=O-D*U/2-.5,G=.02,X=f?((f.left+f.width/2)/h.width*2-1)*O:V,Y=f?(1-2*(f.top+f.height/2)/h.height)*N:G,J=f?f.width/h.width*(2*O)/D:U;y>.35&&f?(e.current.rotation.set(0,0,0),e.current.position.set(X,Y,0),e.current.scale.setScalar(J),c.current?.position.set(0,0,0),v.current?.position.set(0,0,0)):(e.current.rotation.y+=((-.1+i*.62)*g-e.current.rotation.y)*.11,e.current.rotation.x+=((.02+i*.24)*g-e.current.rotation.x)*.11,e.current.position.x+=(V+(X-V)*y-e.current.position.x)*.11,e.current.position.y+=(G+(Y-G)*y-e.current.position.y)*.11,e.current.scale.setScalar(U+(J-U)*y)),e.current.visible=j*F>.01}),r.jsxs("group",{ref:e,position:[1.85,.02,0],children:[r.jsx("mesh",{geometry:M,position:[0,0,-.012],renderOrder:2,children:r.jsx("meshBasicMaterial",{ref:b,color:"#9b9488",transparent:!0,opacity:.5,depthWrite:!1})}),r.jsx("mesh",{geometry:u,renderOrder:3,children:r.jsx("meshBasicMaterial",{ref:m,map:s[0],transparent:!0,opacity:1,toneMapped:!1})}),r.jsxs("group",{ref:c,children:[r.jsx("mesh",{geometry:M,position:[0,0,-.012],renderOrder:2,children:r.jsx("meshBasicMaterial",{ref:w,color:"#9b9488",transparent:!0,opacity:0,depthWrite:!1})}),r.jsx("mesh",{geometry:u,renderOrder:3,children:r.jsx("meshBasicMaterial",{ref:R,map:s[1],transparent:!0,opacity:0,toneMapped:!1})})]}),r.jsxs("group",{ref:v,children:[r.jsx("mesh",{geometry:M,position:[0,0,-.012],renderOrder:2,children:r.jsx("meshBasicMaterial",{ref:P,color:"#9b9488",transparent:!0,opacity:0,depthWrite:!1})}),r.jsx("mesh",{geometry:u,renderOrder:3,children:r.jsx("meshBasicMaterial",{ref:S,map:s[2],transparent:!0,opacity:0,toneMapped:!1})})]}),r.jsx("mesh",{geometry:u,position:[0,0,.86],renderOrder:4,material:A})]})}const de=`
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
`,he=`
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
`,ye=`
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
`,ge=`
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`,Me=`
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
`;function we(o){let n=o;return()=>(n=n*16807%2147483647,(n-1)/2147483646)}function Se(o){const n=we(20261128),l=new Float32Array(o*3),p=new Float32Array(o),d=new Float32Array(o);for(let e=0;e<o;e+=1){const c=1.25+n()*1.45,v=n()*Math.PI*2,m=Math.acos(2*n()-1);l[e*3]=Math.sin(m)*Math.cos(v)*c,l[e*3+1]=Math.cos(m)*c,l[e*3+2]=Math.sin(m)*Math.sin(v)*c,p[e]=n(),d[e]=.25+n()*.85}const s=new me;return s.setAttribute("position",new H(l,3)),s.setAttribute("aSeed",new H(p,1)),s.setAttribute("aScale",new H(d,1)),s}function be({progress:o,quality:n,reduced:l,onSlowFrame:p,spinning:d,angle:s}){const e=t.useRef(null),c=t.useRef(null),v=t.useRef(null),{pointer:m,camera:R}=Z(),S=t.useRef(0),w=t.useRef(0),P=t.useRef(0),b=t.useRef(s),T=t.useRef(s),E=n==="high"?3:n==="medium"?2:1,h=t.useMemo(()=>new ve(1,E),[E]),B=t.useMemo(()=>Se(n==="high"?760:n==="medium"?340:130),[n]),u=t.useMemo(()=>({uTime:{value:0},uMorph:{value:0},uBloom:{value:0},uFade:{value:1},uPointerX:{value:0},uPointerY:{value:0}}),[]),M=t.useMemo(()=>({uTime:{value:0},uMorph:{value:0},uPixelRatio:{value:Math.min(window.devicePixelRatio||1,2)}}),[]),z=t.useMemo(()=>({uTime:{value:0},uOpacity:{value:0}}),[n]);return t.useEffect(()=>()=>{h.dispose(),B.dispose()},[h,B]),q((A,x)=>{if(!e.current)return;d&&(P.current+=Math.min(x,.06));const i=P.current,a=o.current,f=Math.sin(i*.42)*.02;u.uTime.value=i,u.uMorph.value=a,u.uBloom.value=Math.max(0,Math.sin(a*Math.PI))*.9;const _=a<.12?.22+(1-a/.12)*.78:a>.86?.22+(a-.86)/.14*.78:.22;u.uFade.value+=(_-u.uFade.value)*.04,u.uPointerX.value=m.x,u.uPointerY.value=m.y,M.uTime.value=i,M.uMorph.value=a,M.uPixelRatio.value=Math.min(window.devicePixelRatio||1,2),z.uTime.value=i,z.uOpacity.value=Math.min(1,a*3.5)*.48*Math.max(.3,_),e.current.scale.setScalar(1.34+f),s!==b.current&&(T.current+=s-b.current,b.current=s),d&&(T.current+=Math.min(x,.06)*.25),e.current.rotation.y=fe.damp(e.current.rotation.y,T.current,7,x),e.current.rotation.x+=(m.y*.18+a*.22-e.current.rotation.x)*.035,c.current&&(c.current.rotation.y-=x*(d?.035:0),c.current.rotation.z=Math.sin(i*.08)*.08),v.current&&(v.current.rotation.z+=x*(d?.02:0));const y=R;y.position.x+=(m.x*.32-y.position.x)*.02,y.position.y+=(m.y*.2-y.position.y)*.02,y.lookAt(0,0,0),S.current+=1,w.current+=x,w.current>2&&(S.current/w.current<38&&!l&&p(),S.current=0,w.current=0)}),r.jsxs("group",{ref:e,children:[r.jsx("mesh",{geometry:h,children:r.jsx("shaderMaterial",{vertexShader:de,fragmentShader:he,uniforms:u,transparent:!0,depthWrite:!1})}),n!=="low"&&r.jsx("points",{ref:c,geometry:B,children:r.jsx("shaderMaterial",{vertexShader:xe,fragmentShader:ye,uniforms:M,transparent:!0,depthWrite:!1,blending:$})}),n!=="low"&&r.jsxs("mesh",{ref:v,rotation:[-Math.PI/2,0,0],position:[0,-1.5,0],children:[r.jsx("planeGeometry",{args:[4,4]}),r.jsx("shaderMaterial",{vertexShader:ge,fragmentShader:Me,uniforms:z,transparent:!0,depthWrite:!1})]})]})}function ze(o){return r.jsxs(ue,{camera:{position:[0,0,6.2],fov:38,near:.1,far:40},dpr:o.quality==="high"?[1,1.8]:o.quality==="medium"?[.8,1.25]:1,gl:{antialias:!0,alpha:!0,powerPreference:"high-performance"},frameloop:o.paused?"never":"always",onCreated:({gl:n})=>{n.toneMapping=le,n.toneMappingExposure=1.08,n.domElement.addEventListener("webglcontextlost",l=>{l.preventDefault(),o.onFail()},{once:!0})},children:[r.jsx(be,{...o}),o.layers3d&&r.jsx(pe,{active:o.active,progress:o.layerProgress,handoff:o.handoff,onHandoff:o.onHandoff,onReady:()=>{}})]})}function Fe(o){const[n,l]=t.useState(()=>document.visibilityState==="visible"),[p,d]=t.useState(!1);if(t.useEffect(()=>{const e=()=>l(document.visibilityState==="visible");return document.addEventListener("visibilitychange",e),()=>document.removeEventListener("visibilitychange",e)},[]),p||!o.webgl)return r.jsx("div",{className:"scene-canvas",children:r.jsx(ne,{})});const s=()=>{d(!0),o.onFailure()};return r.jsx("div",{className:"scene-canvas",children:r.jsx(ze,{...o,paused:o.paused||!n,onFail:s})})}export{Fe as SceneCanvas};
