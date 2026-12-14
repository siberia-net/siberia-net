import{r as b,j as D}from"./index-D5iF7xD7.js";import{W as te,S as oe,P as ne,C as y,M as U,a as $,D as ae,b as ie,I as re,F as K,c as X,d as se,V as le,e as ce}from"./three.module-BNDchvQq.js";const Z="kardon:field-tier",N=["ultra","high","balanced","low","mobile"],ue={ultra:{blades:15e4,segments:6,dpr:2,radius:46},high:{blades:95e3,segments:5,dpr:1.6,radius:42},balanced:{blades:48e3,segments:4,dpr:1.25,radius:36},low:{blades:17e3,segments:3,dpr:1,radius:28},mobile:{blades:9e3,segments:3,dpr:1,radius:22}},I={auto:"Авто",ultra:"Ultra",high:"High",balanced:"Balanced",low:"Low",mobile:"Mobile"},de=`
  uniform float uTime;
  uniform float uScan;
  uniform float uGust;
  varying float vY;
  varying float vDepth;
  varying float vScan;
  varying float vSeed;
  varying float vLight;

  attribute vec3 aOffset; // x, z, seed
  attribute vec2 aShape;  // высота, поворот

  void main() {
    float y = uv.y;
    float seed = aOffset.z;
    float height = aShape.x;
    float rot = aShape.y;
    float taper = 1.0 - pow(y, 1.7);
    float width = 0.035 + 0.03 * fract(seed * 7.31);

    vec3 local = vec3(position.x * taper * width, y * height, 0.0);
    float c = cos(rot);
    float s = sin(rot);
    vec3 q = vec3(local.x * c, local.y, local.x * s);

    vec2 wp = aOffset.xy;
    float w1 = sin(wp.x * 0.31 + uTime * 0.85 + seed * 6.283);
    float w2 = sin(wp.y * 0.23 - uTime * 0.55 + seed * 3.17);
    float w3 = sin((wp.x + wp.y) * 1.21 + uTime * 2.1 + seed * 11.0);
    float wind = w1 * 0.55 + w2 * 0.4 + w3 * 0.12;
    float bend = (0.16 + uGust * 0.42 * wind * wind + 0.08 * wind) * y * y * height;
    q.x += bend * 0.92;
    q.z += bend * 0.38;

    vec3 world = vec3(aOffset.x + q.x, q.y, aOffset.y + q.z);
    vec4 view = viewMatrix * vec4(world, 1.0);
    vY = y;
    vSeed = seed;
    vDepth = -view.z;
    vLight = 0.5 + 0.5 * wind;
    vScan = 1.0 - smoothstep(0.0, 2.4, abs(wp.y - uScan));
    gl_Position = projectionMatrix * view;
  }
`,fe=`
  uniform vec3 uBase;
  uniform vec3 uMid;
  uniform vec3 uTip;
  uniform vec3 uSignal;
  uniform vec3 uFog;
  uniform float uFogNear;
  uniform float uFogFar;
  varying float vY;
  varying float vDepth;
  varying float vScan;
  varying float vSeed;
  varying float vLight;

  void main() {
    vec3 color = mix(uBase, uMid, smoothstep(0.0, 0.55, vY));
    color = mix(color, uTip, smoothstep(0.55, 1.0, vY) * (0.35 + 0.65 * vLight));
    color *= 0.82 + 0.36 * fract(vSeed * 13.7);
    color += uSignal * vScan * (0.25 + 0.75 * vY);
    float fog = smoothstep(uFogNear, uFogFar, vDepth);
    color = mix(color, uFog, fog);
    gl_FragColor = vec4(color, 1.0);
  }
`,ve=`
  varying vec2 vWorld;
  varying float vDepth;
  void main() {
    vec4 world = modelMatrix * vec4(position, 1.0);
    vWorld = world.xz;
    vec4 view = viewMatrix * world;
    vDepth = -view.z;
    gl_Position = projectionMatrix * view;
  }
`,me=`
  uniform float uScan;
  uniform vec3 uFog;
  uniform vec3 uSignal;
  uniform vec3 uSoil;
  uniform float uFogNear;
  uniform float uFogFar;
  uniform float uTime;
  varying vec2 vWorld;
  varying float vDepth;

  float grid(vec2 p, float step, float width) {
    vec2 g = abs(fract(p / step - 0.5) - 0.5) / fwidth(p / step);
    float line = min(g.x, g.y);
    return 1.0 - min(line / width, 1.0);
  }

  void main() {
    vec3 color = uSoil;
    float fine = grid(vWorld, 1.0, 1.0) * 0.22;
    float coarse = grid(vWorld, 6.0, 1.4) * 0.4;
    color += vec3(0.55, 0.53, 0.48) * max(fine, coarse) * 0.16;
    float band = 1.0 - smoothstep(0.0, 2.6, abs(vWorld.y - uScan));
    color += uSignal * band * 0.28;
    float fog = smoothstep(uFogNear, uFogFar, vDepth);
    color = mix(color, uFog, fog);
    gl_FragColor = vec4(color, 1.0);
  }
`;function J(){const e=window.matchMedia("(max-width: 820px)").matches,i=navigator.hardwareConcurrency||4,m=navigator.deviceMemory||8,d=window.matchMedia("(pointer: coarse)").matches;return e||d?"mobile":i<=4||m<=4?"balanced":(i>=12&&m>=16,"high")}function Q(){const e=new URLSearchParams(window.location.search).get("gfx");if(e&&N.includes(e))return e;const i=localStorage.getItem(Z);return i&&["auto",...N].includes(i)?i:"auto"}function ge(e){const i=e.segments+1,m=[],d=[],P=[];for(let t=0;t<i;t+=1){const u=t/e.segments;if(m.push(-.5,u,0,.5,u,0),d.push(0,u,1,u),t<e.segments){const s=t*2;P.push(s,s+1,s+2,s+1,s+3,s+2)}}const o=new re;o.setAttribute("position",new K(m,3)),o.setAttribute("uv",new K(d,2)),o.setIndex(P);const p=new Float32Array(e.blades*3),x=new Float32Array(e.blades*2);let S=20261214;const w=()=>(S=S*16807%2147483647,(S-1)/2147483646);for(let t=0;t<e.blades;t+=1){const u=Math.pow(w(),.62)*e.radius,s=w()*Math.PI*2;p[t*3]=Math.cos(s)*u,p[t*3+1]=Math.sin(s)*u*.9-6,p[t*3+2]=w(),x[t*2]=.55+w()*.75,x[t*2+1]=w()*Math.PI}return o.setAttribute("aOffset",new X(p,3)),o.setAttribute("aShape",new X(x,2)),o.instanceCount=e.blades,o.boundingSphere=new se(new le(0,0,-6),e.radius*1.4),o}function pe({compact:e=!1,forcedTier:i}={}){const m=b.useRef(null),[d,P]=b.useState(()=>i??Q()),[o,p]=b.useState(()=>{if(i)return i;const a=Q();return a==="auto"?J():a}),[x,S]=b.useState(null),[w,t]=b.useState(!1),u=typeof window<"u"&&window.matchMedia("(prefers-reduced-motion: reduce)").matches,s=()=>{const a=["auto",...N],r=a[(a.indexOf(d)+1)%a.length];P(r),localStorage.setItem(Z,r),p(r==="auto"?J():r)};return b.useEffect(()=>{const a=m.current;if(!a)return;const r=document.createElement("canvas"),W=r.getContext("webgl2")||r.getContext("webgl");if(!W){t(!0);return}a.prepend(r),r.className="living-field-canvas";const F=ue[o],h=new te({canvas:r,context:W,antialias:o==="ultra"||o==="high",alpha:!1,powerPreference:"high-performance"});h.setClearColor(658186,1);let f=Math.min(window.devicePixelRatio||1,F.dpr);h.setPixelRatio(f);const E=new oe,g=new ne(38,1,.1,120);g.position.set(0,1.15,6.5),g.lookAt(0,.55,-8);const v={uTime:{value:0},uScan:{value:-40},uGust:{value:1},uBase:{value:new y("#0c110d")},uMid:{value:new y("#2f4634")},uTip:{value:new y("#b8c79c")},uSignal:{value:new y("#e3b25a")},uFog:{value:new y("#0a0b0a")},uFogNear:{value:10},uFogFar:{value:F.radius*.95}},L=new U(ge(F),new $({vertexShader:de,fragmentShader:fe,uniforms:v,side:ae}));L.frustumCulled=!1,E.add(L);const ee={uScan:v.uScan,uTime:v.uTime,uFog:v.uFog,uSignal:v.uSignal,uSoil:{value:new y("#0d0f0d")},uFogNear:v.uFogNear,uFogFar:v.uFogFar},M=new U(new ie(220,220,1,1),new $({vertexShader:ve,fragmentShader:me,uniforms:ee}));M.rotation.x=-Math.PI/2,M.position.y=0,E.add(M);const T=()=>{const n=a.clientWidth||window.innerWidth,c=a.clientHeight||window.innerHeight;h.setSize(n,c,!1),g.aspect=n/Math.max(1,c),g.updateProjectionMatrix()};T();const z=new ResizeObserver(T);z.observe(a);const l={x:0,y:0,tx:0,ty:0},q=n=>{n.pointerType==="mouse"&&(l.tx=n.clientX/window.innerWidth-.5,l.ty=n.clientY/window.innerHeight-.5)};window.addEventListener("pointermove",q,{passive:!0});let O=!document.hidden,j=!0;const k=()=>{O=!document.hidden};document.addEventListener("visibilitychange",k);const B=new IntersectionObserver(n=>{j=n.some(c=>c.isIntersecting)},{threshold:.02});B.observe(a);const Y=n=>{n.preventDefault(),t(!0)};r.addEventListener("webglcontextlost",Y);const G=new ce;let A=0,C=0,R=0,H=!1;const V=(n,c)=>{l.x+=(l.tx-l.x)*.04,l.y+=(l.ty-l.y)*.04,v.uTime.value=c,v.uScan.value=c*2.6%70-46,g.position.x=l.x*1.6,g.position.y=1.15-l.y*.5,g.lookAt(l.x*.6,.55,-8),h.render(E,g)},_=()=>{if(H||(R=requestAnimationFrame(_),!O||!j))return;const n=G.getDelta();if(A+=1,C+=n,C>=1){const c=A/C;e||S(Math.round(c)),c<45&&f>.6?(f=Math.max(.6,f-.15),h.setPixelRatio(f),T()):c>58&&f<Math.min(window.devicePixelRatio||1,F.dpr)&&(f=Math.min(Math.min(window.devicePixelRatio||1,F.dpr),f+.1),h.setPixelRatio(f),T()),A=0,C=0}V(n,G.elapsedTime)};return u?V(0,4.2):R=requestAnimationFrame(_),()=>{H=!0,cancelAnimationFrame(R),z.disconnect(),B.disconnect(),document.removeEventListener("visibilitychange",k),window.removeEventListener("pointermove",q),r.removeEventListener("webglcontextlost",Y),L.geometry.dispose(),L.material.dispose(),M.geometry.dispose(),M.material.dispose(),h.dispose()}},[o,u,e]),w?null:D.jsxs("div",{className:e?"living-field-wrap is-compact":"living-field-wrap",children:[D.jsx("div",{className:"living-field",ref:m,"aria-hidden":"true"}),!e&&D.jsxs("button",{type:"button",className:"living-field-tier mono",onClick:s,"aria-label":`Графика сцены: ${I[d]}. Нажмите, чтобы сменить уровень качества.`,children:[I[d],d==="auto"?` · ${I[o]}`:"",x?` · ${x} к/с`:""]})]})}export{pe as LivingField};
