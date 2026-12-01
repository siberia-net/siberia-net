import{r as e,j as t,D as L,S as ne}from"./index-eKrKHjpE.js";import{u as ae,a as Z,P as K,S as ie,A as $,b as se,c as q,T as ce,C as le,d as ue,I as ve,B as me,e as H}from"./react-three-fiber.esm-D57TPc0I.js";const A=2.55,Q=1.9125;function W(o,n,c){const p=Math.min(1,Math.max(0,(c-o)/(n-o)));return p*p*(3-2*p)}function fe({active:o,progress:n,handoff:c,onHandoff:p,onReady:s}){const l=ae(ce,[L.original,L.frames,L.vegetation]),r=e.useRef(null),u=e.useRef(null),d=e.useRef(null),w=e.useRef(null),z=e.useRef(null),S=e.useRef(null),F=e.useRef(null),j=e.useRef(null),P=e.useRef(null),h=e.useRef(o);h.current=o;const T=e.useRef(!1),{size:x,camera:k}=Z(),y=e.useMemo(()=>new K(A,Q),[]),g=e.useMemo(()=>new K(A+.045,Q+.045),[]),a=e.useMemo(()=>({uSweep:{value:-.2},uIntensity:{value:0}}),[]),R=e.useMemo(()=>new ie({transparent:!0,depthWrite:!1,blending:$,uniforms:a,vertexShader:`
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
        `}),[a]);return e.useEffect(()=>{l.forEach(C=>{C.colorSpace=se,C.anisotropy=4}),s()},[l,s]),e.useEffect(()=>()=>{y.dispose(),g.dispose(),R.dispose()},[y,g,R]),q(()=>{if(!r.current)return;const C=n.current,i=W(.008,.19,C),v=h.current,m=c.current,I=m?1-W(x.height*.4,x.height*1.06,m.top):0,B=W(.18,.55,I),b=1-W(.78,.9,I),f=W(.02,.09,i),D=I>.9;D!==T.current&&(T.current=D,p(D));const M=1-B,ee=v==="frames"?1:v==="vegetation"?.12:i>.06?.3:0,te=v==="vegetation"?.95:v==="frames"?.18:i>.06?.34:0,_=.14;if(w.current&&(w.current.opacity+=(b*f-w.current.opacity)*_),z.current&&(z.current.opacity+=(ee*b*f-z.current.opacity)*_),S.current&&(S.current.opacity+=(te*b*f-S.current.opacity)*_),F.current){const E=(v==="frames"?.6:i>.06?.32:.2)*b*f;F.current.opacity+=(E-F.current.opacity)*_}if(j.current){const E=(v==="vegetation"?.6:i>.06?.3:.18)*b*f;j.current.opacity+=(E-j.current.opacity)*_}if(P.current){const E=(v==="original"?.52:.38)*b*f;P.current.opacity+=(E-P.current.opacity)*_}const oe=v==="frames"?.46:v==="vegetation"?.12:-.06,re=v==="vegetation"?.52:v==="frames"?.16:-.12;u.current&&(u.current.position.z=(oe+i*(v==="frames"?.12:v==="vegetation"?.3:0))*M,u.current.position.x=i*.3*M,u.current.position.y=i*.16*M,u.current.rotation.z=i*.035*M),d.current&&(d.current.position.z=(re+i*(v==="vegetation"?.16:v==="frames"?.62:0))*M,d.current.position.x=i*.44*M,d.current.position.y=i*.24*M,d.current.rotation.z=i*.07*M),a.uSweep.value=-.2+i*1.4,a.uIntensity.value=Math.sin(i*Math.PI)*.46*M;const N=Math.tan(k.fov*Math.PI/360)*k.position.z,O=N*(x.width/x.height),U=.9,V=O-A*U/2-.5,G=.02,X=m?((m.left+m.width/2)/x.width*2-1)*O:V,Y=m?(1-2*(m.top+m.height/2)/x.height)*N:G,J=m?m.width/x.width*(2*O)/A:U;B>.35&&m?(r.current.rotation.set(0,0,0),r.current.position.set(X,Y,0),r.current.scale.setScalar(J),u.current?.position.set(0,0,0),d.current?.position.set(0,0,0)):(r.current.rotation.y+=((-.1+i*.62)*M-r.current.rotation.y)*.11,r.current.rotation.x+=((.02+i*.24)*M-r.current.rotation.x)*.11,r.current.position.x+=(V+(X-V)*B-r.current.position.x)*.11,r.current.position.y+=(G+(Y-G)*B-r.current.position.y)*.11,r.current.scale.setScalar(U+(J-U)*B)),r.current.visible=b*f>.01}),t.jsxs("group",{ref:r,position:[1.85,.02,0],children:[t.jsx("mesh",{geometry:g,position:[0,0,-.012],renderOrder:2,children:t.jsx("meshBasicMaterial",{ref:P,color:"#9b9488",transparent:!0,opacity:.5,depthWrite:!1})}),t.jsx("mesh",{geometry:y,renderOrder:3,children:t.jsx("meshBasicMaterial",{ref:w,map:l[0],transparent:!0,opacity:1,toneMapped:!1})}),t.jsxs("group",{ref:u,children:[t.jsx("mesh",{geometry:g,position:[0,0,-.012],renderOrder:2,children:t.jsx("meshBasicMaterial",{ref:F,color:"#9b9488",transparent:!0,opacity:0,depthWrite:!1})}),t.jsx("mesh",{geometry:y,renderOrder:3,children:t.jsx("meshBasicMaterial",{ref:z,map:l[1],transparent:!0,opacity:0,toneMapped:!1})})]}),t.jsxs("group",{ref:d,children:[t.jsx("mesh",{geometry:g,position:[0,0,-.012],renderOrder:2,children:t.jsx("meshBasicMaterial",{ref:j,color:"#9b9488",transparent:!0,opacity:0,depthWrite:!1})}),t.jsx("mesh",{geometry:y,renderOrder:3,children:t.jsx("meshBasicMaterial",{ref:S,map:l[2],transparent:!0,opacity:0,toneMapped:!1})})]}),t.jsx("mesh",{geometry:y,position:[0,0,.86],renderOrder:4,material:R})]})}const pe=`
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
`,he=`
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
`,xe=`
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
`;function Me(o){let n=o;return()=>(n=n*16807%2147483647,(n-1)/2147483646)}function we(o){const n=Me(20261128),c=new Float32Array(o*3),p=new Float32Array(o),s=new Float32Array(o);for(let r=0;r<o;r+=1){const u=1.25+n()*1.45,d=n()*Math.PI*2,w=Math.acos(2*n()-1);c[r*3]=Math.sin(w)*Math.cos(d)*u,c[r*3+1]=Math.cos(w)*u,c[r*3+2]=Math.sin(w)*Math.sin(d)*u,p[r]=n(),s[r]=.25+n()*.85}const l=new me;return l.setAttribute("position",new H(c,3)),l.setAttribute("aSeed",new H(p,1)),l.setAttribute("aScale",new H(s,1)),l}function Se({progress:o,quality:n,reduced:c,onSlowFrame:p}){const s=e.useRef(null),l=e.useRef(null),r=e.useRef(null),{pointer:u,size:d,camera:w}=Z(),z=e.useRef(0),S=e.useRef(0),F=n==="high"?3:n==="medium"?2:1,j=e.useMemo(()=>new ve(1,F),[F]),P=e.useMemo(()=>we(n==="high"?760:n==="medium"?340:130),[n]),h=e.useMemo(()=>({uTime:{value:0},uMorph:{value:0},uBloom:{value:0},uFade:{value:1},uPointerX:{value:0},uPointerY:{value:0}}),[]),T=e.useMemo(()=>({uTime:{value:0},uMorph:{value:0},uPixelRatio:{value:Math.min(window.devicePixelRatio||1,2)}}),[]),x=e.useMemo(()=>({uTime:{value:0},uOpacity:{value:0}}),[n]);return e.useEffect(()=>()=>{j.dispose(),P.dispose()},[j,P]),q((k,y)=>{if(!s.current)return;const g=k.clock.elapsedTime,a=o.current,R=d.width>820,C=Math.sin(g*.42)*.02;h.uTime.value=g,h.uMorph.value=a,h.uBloom.value=Math.max(0,Math.sin(a*Math.PI))*.9;const i=a<.12?.22+(1-a/.12)*.78:a>.86?.22+(a-.86)/.14*.78:.22;h.uFade.value+=(i-h.uFade.value)*.04,h.uPointerX.value=u.x,h.uPointerY.value=u.y,T.uTime.value=g,T.uMorph.value=a,T.uPixelRatio.value=Math.min(window.devicePixelRatio||1,2),x.uTime.value=g,x.uOpacity.value=Math.min(1,a*3.5)*.48*Math.max(.3,i);const v=a>.12&&a<.86?1.9:.72,m=Math.max(0,1-a/.06),I=R?1.18+m*.24+Math.sin(a*Math.PI)*v:0,B=(R?.08:-.32)+Math.sin(a*Math.PI)*.16;s.current.position.x+=(I-s.current.position.x)*.035,s.current.position.y+=(B-s.current.position.y)*.035;const b=(R?1.02:.82)*(1+m*.8)*(1-a*.16)+C;s.current.scale.setScalar(b),s.current.rotation.y+=y*(c?0:.1),s.current.rotation.x+=(u.y*.18+a*.22-s.current.rotation.x)*.035,l.current&&(l.current.rotation.y-=y*(c?0:.035),l.current.rotation.z=Math.sin(g*.08)*.08),r.current&&(r.current.rotation.z+=y*(c?0:.02));const f=w;f.position.x+=(u.x*.32-f.position.x)*.02,f.position.y+=(u.y*.2-f.position.y)*.02,f.lookAt(0,0,0),z.current+=1,S.current+=y,S.current>2&&(z.current/S.current<38&&!c&&p(),z.current=0,S.current=0)}),t.jsxs("group",{ref:s,children:[t.jsx("mesh",{geometry:j,children:t.jsx("shaderMaterial",{vertexShader:pe,fragmentShader:de,uniforms:h,transparent:!0,depthWrite:!1})}),n!=="low"&&t.jsx("points",{ref:l,geometry:P,children:t.jsx("shaderMaterial",{vertexShader:he,fragmentShader:xe,uniforms:T,transparent:!0,depthWrite:!1,blending:$})}),n!=="low"&&t.jsxs("mesh",{ref:r,rotation:[-Math.PI/2,0,0],position:[0,-1.5,0],children:[t.jsx("planeGeometry",{args:[4,4]}),t.jsx("shaderMaterial",{vertexShader:ye,fragmentShader:ge,uniforms:x,transparent:!0,depthWrite:!1})]})]})}function be(o){return t.jsxs(le,{camera:{position:[0,0,6.2],fov:38,near:.1,far:40},dpr:o.quality==="high"?[1,1.8]:o.quality==="medium"?[.8,1.25]:1,gl:{antialias:!0,alpha:!0,powerPreference:"high-performance"},frameloop:o.paused?"never":"always",onCreated:({gl:n})=>{n.toneMapping=ue,n.toneMappingExposure=1.08,n.domElement.addEventListener("webglcontextlost",c=>{c.preventDefault(),o.onFail()},{once:!0})},children:[t.jsx(Se,{...o}),o.layers3d&&t.jsx(fe,{active:o.active,progress:o.layerProgress,handoff:o.handoff,onHandoff:o.onHandoff,onReady:()=>{}})]})}function Pe(o){const[n,c]=e.useState(()=>document.visibilityState==="visible"),[p,s]=e.useState(!1);if(e.useEffect(()=>{const r=()=>c(document.visibilityState==="visible");return document.addEventListener("visibilitychange",r),()=>document.removeEventListener("visibilitychange",r)},[]),p||!o.webgl)return t.jsx("div",{className:"scene-canvas",children:t.jsx(ne,{})});const l=()=>{s(!0),o.onFailure()};return t.jsx("div",{className:"scene-canvas",children:t.jsx(be,{...o,paused:o.paused||!n,onFail:l})})}export{Pe as SceneCanvas};
