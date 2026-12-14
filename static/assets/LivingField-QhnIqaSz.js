import{r as p,j as A}from"./index-B-RCjFY-.js";import{W as Z,S as ee,P as te,C as x,M as _,a as U,D as oe,b as ne,I as ae,F as $,c as K,d as ie,V as re,e as se}from"./three.module-D12YGZUS.js";const J="kardon:field-tier",I=["ultra","high","balanced","low","mobile"],le={ultra:{blades:15e4,segments:6,dpr:2,radius:46},high:{blades:95e3,segments:5,dpr:1.6,radius:42},balanced:{blades:48e3,segments:4,dpr:1.25,radius:36},low:{blades:17e3,segments:3,dpr:1,radius:28},mobile:{blades:9e3,segments:3,dpr:1,radius:22}},R={auto:"Авто",ultra:"Ultra",high:"High",balanced:"Balanced",low:"Low",mobile:"Mobile"},ce=`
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
`,ue=`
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
`,de=`
  varying vec2 vWorld;
  varying float vDepth;
  void main() {
    vec4 world = modelMatrix * vec4(position, 1.0);
    vWorld = world.xz;
    vec4 view = viewMatrix * world;
    vDepth = -view.z;
    gl_Position = projectionMatrix * view;
  }
`,fe=`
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
`;function X(){const t=window.matchMedia("(max-width: 820px)").matches,i=navigator.hardwareConcurrency||4,m=navigator.deviceMemory||8,c=window.matchMedia("(pointer: coarse)").matches;return t||c?"mobile":i<=4||m<=4?"balanced":(i>=12&&m>=16,"high")}function D(){const t=new URLSearchParams(window.location.search).get("gfx");if(t&&I.includes(t))return t;const i=localStorage.getItem(J);return i&&["auto",...I].includes(i)?i:"auto"}function ve(t){const i=t.segments+1,m=[],c=[],F=[];for(let n=0;n<i;n+=1){const o=n/t.segments;if(m.push(-.5,o,0,.5,o,0),c.push(0,o,1,o),n<t.segments){const e=n*2;F.push(e,e+1,e+2,e+1,e+3,e+2)}}const r=new ae;r.setAttribute("position",new $(m,3)),r.setAttribute("uv",new $(c,2)),r.setIndex(F);const w=new Float32Array(t.blades*3),b=new Float32Array(t.blades*2);let h=20261214;const f=()=>(h=h*16807%2147483647,(h-1)/2147483646);for(let n=0;n<t.blades;n+=1){const o=Math.pow(f(),.62)*t.radius,e=f()*Math.PI*2;w[n*3]=Math.cos(e)*o,w[n*3+1]=Math.sin(e)*o*.9-6,w[n*3+2]=f(),b[n*2]=.55+f()*.75,b[n*2+1]=f()*Math.PI}return r.setAttribute("aOffset",new K(w,3)),r.setAttribute("aShape",new K(b,2)),r.instanceCount=t.blades,r.boundingSphere=new ie(new re(0,0,-6),t.radius*1.4),r}function we(){const t=p.useRef(null),[i,m]=p.useState(D),[c,F]=p.useState(()=>D()==="auto"?X():D()),[r,w]=p.useState(null),[b,h]=p.useState(!1),f=typeof window<"u"&&window.matchMedia("(prefers-reduced-motion: reduce)").matches,n=()=>{const o=["auto",...I],e=o[(o.indexOf(i)+1)%o.length];m(e),localStorage.setItem(J,e),F(e==="auto"?X():e)};return p.useEffect(()=>{const o=t.current;if(!o)return;const e=document.createElement("canvas"),N=e.getContext("webgl2")||e.getContext("webgl");if(!N){h(!0);return}o.prepend(e),e.className="living-field-canvas";const y=le[c],g=new Z({canvas:e,context:N,antialias:c==="ultra"||c==="high",alpha:!1,powerPreference:"high-performance"});g.setClearColor(658186,1);let u=Math.min(window.devicePixelRatio||1,y.dpr);g.setPixelRatio(u);const L=new ee,v=new te(38,1,.1,120);v.position.set(0,1.15,6.5),v.lookAt(0,.55,-8);const d={uTime:{value:0},uScan:{value:-40},uGust:{value:1},uBase:{value:new x("#0c110d")},uMid:{value:new x("#2f4634")},uTip:{value:new x("#b8c79c")},uSignal:{value:new x("#e3b25a")},uFog:{value:new x("#0a0b0a")},uFogNear:{value:10},uFogFar:{value:y.radius*.95}},M=new _(ve(y),new U({vertexShader:ce,fragmentShader:ue,uniforms:d,side:oe}));M.frustumCulled=!1,L.add(M);const Q={uScan:d.uScan,uTime:d.uTime,uFog:d.uFog,uSignal:d.uSignal,uSoil:{value:new x("#0d0f0d")},uFogNear:d.uFogNear,uFogFar:d.uFogFar},S=new _(new ne(220,220,1,1),new U({vertexShader:de,fragmentShader:fe,uniforms:Q}));S.rotation.x=-Math.PI/2,S.position.y=0,L.add(S);const P=()=>{const a=o.clientWidth||window.innerWidth,l=o.clientHeight||window.innerHeight;g.setSize(a,l,!1),v.aspect=a/Math.max(1,l),v.updateProjectionMatrix()};P();const W=new ResizeObserver(P);W.observe(o);const s={x:0,y:0,tx:0,ty:0},z=a=>{a.pointerType==="mouse"&&(s.tx=a.clientX/window.innerWidth-.5,s.ty=a.clientY/window.innerHeight-.5)};window.addEventListener("pointermove",z,{passive:!0});let q=!document.hidden,O=!0;const j=()=>{q=!document.hidden};document.addEventListener("visibilitychange",j);const k=new IntersectionObserver(a=>{O=a.some(l=>l.isIntersecting)},{threshold:.02});k.observe(o);const B=a=>{a.preventDefault(),h(!0)};e.addEventListener("webglcontextlost",B);const Y=new se;let C=0,T=0,E=0,G=!1;const H=(a,l)=>{s.x+=(s.tx-s.x)*.04,s.y+=(s.ty-s.y)*.04,d.uTime.value=l,d.uScan.value=l*2.6%70-46,v.position.x=s.x*1.6,v.position.y=1.15-s.y*.5,v.lookAt(s.x*.6,.55,-8),g.render(L,v)},V=()=>{if(G||(E=requestAnimationFrame(V),!q||!O))return;const a=Y.getDelta();if(C+=1,T+=a,T>=1){const l=C/T;w(Math.round(l)),l<45&&u>.6?(u=Math.max(.6,u-.15),g.setPixelRatio(u),P()):l>58&&u<Math.min(window.devicePixelRatio||1,y.dpr)&&(u=Math.min(Math.min(window.devicePixelRatio||1,y.dpr),u+.1),g.setPixelRatio(u),P()),C=0,T=0}H(a,Y.elapsedTime)};return f?H(0,4.2):E=requestAnimationFrame(V),()=>{G=!0,cancelAnimationFrame(E),W.disconnect(),k.disconnect(),document.removeEventListener("visibilitychange",j),window.removeEventListener("pointermove",z),e.removeEventListener("webglcontextlost",B),M.geometry.dispose(),M.material.dispose(),S.geometry.dispose(),S.material.dispose(),g.dispose()}},[c,f]),b?null:A.jsxs("div",{className:"living-field-wrap",children:[A.jsx("div",{className:"living-field",ref:t,"aria-hidden":"true"}),A.jsxs("button",{type:"button",className:"living-field-tier mono",onClick:n,"aria-label":`Графика сцены: ${R[i]}. Нажмите, чтобы сменить уровень качества.`,children:[R[i],i==="auto"?` · ${R[c]}`:"",r?` · ${r} к/с`:""]})]})}export{we as LivingField};
