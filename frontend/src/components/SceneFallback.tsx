export function SceneFallback() {
  return (
    <div className="scene-fallback" aria-hidden="true">
      <svg viewBox="0 0 800 800" fill="none">
        <g stroke="#c9a46a" strokeOpacity=".32">
          <ellipse cx="430" cy="390" rx="238" ry="252" />
          <ellipse cx="430" cy="390" rx="186" ry="202" transform="rotate(18 430 390)" />
          <ellipse cx="430" cy="390" rx="138" ry="158" transform="rotate(-12 430 390)" />
          <path d="M196 390c0-140 104-252 234-252s234 112 234 252-104 252-234 252" />
        </g>
        <g stroke="#8fa17a" strokeOpacity=".28">
          <path d="M244 500c40-64 96-96 168-96s128 32 168 96" />
          <path d="M262 536c36-52 84-78 150-78s114 26 150 78" />
          <path d="M286 570c30-38 68-58 126-58s96 20 126 58" />
        </g>
        <circle cx="430" cy="390" r="7" fill="#c9a46a" />
      </svg>
    </div>
  );
}
