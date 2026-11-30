import { useEffect, useRef, useState } from "react";
import {
  findingTone,
  isCivilFinding,
  statusMeta,
  type SwarmFinding,
  type SwarmState,
} from "../lib/swarm";

type Props = {
  state: SwarmState;
  selectedDrone: string | null;
  selectedFinding: string | null;
  onSelectDrone: (id: string) => void;
  onSelectFinding: (key: string) => void;
};

const MIN_W = 320;
const MIN_H = 300;

export function findingKey(finding: SwarmFinding) {
  return `${finding.tick}-${finding.drone_id}-${finding.lat}-${finding.lon}`;
}

export function SectorMap({
  state,
  selectedDrone,
  selectedFinding,
  onSelectDrone,
  onSelectFinding,
}: Props) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [box, setBox] = useState({ w: 1000, h: 700 });

  useEffect(() => {
    const node = svgRef.current;
    if (!node) return;
    const measure = (width: number, height: number) => {
      if (width > 0 && height > 0) {
        setBox({
          w: Math.max(MIN_W, Math.round(width)),
          h: Math.max(MIN_H, Math.round(height)),
        });
      }
    };
    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry) measure(entry.contentRect.width, entry.contentRect.height);
    });
    observer.observe(node);
    measure(node.clientWidth, node.clientHeight);
    return () => observer.disconnect();
  }, []);

  const W = box.w;
  const H = box.h;
  const PAD = Math.min(72, Math.max(28, W * 0.08));
  const TOP = Math.min(112, Math.max(70, H * 0.18));

  const lats = state.zone.map(([lat]) => lat);
  const lons = state.zone.map(([, lon]) => lon);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLon = Math.min(...lons);
  const maxLon = Math.max(...lons);

  const project = ([lat, lon]: [number, number]) => {
    const x = PAD + ((lon - minLon) / Math.max(maxLon - minLon, 1e-6)) * (W - PAD * 2);
    const y =
      H - PAD - ((lat - minLat) / Math.max(maxLat - minLat, 1e-6)) * (H - TOP - PAD);
    return [x, y] as const;
  };

  const zone = state.zone.map(project).map(([x, y]) => `${x},${y}`).join(" ");
  const base = project(state.zone[0]);
  const findings = state.findings.filter((finding) => isCivilFinding(finding.label));

  return (
    <svg
      ref={svgRef}
      className="k2-map-svg"
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="xMidYMid slice"
      role="img"
      aria-label={`Карта сектора: ${state.config.n_drones} аппаратов, ${findings.length} инцидентов`}
    >
      <defs>
        <pattern id="k2-grid" width="72" height="72" patternUnits="userSpaceOnUse">
          <path d="M72 0H0V72" fill="none" stroke="rgba(233,226,210,.055)" />
        </pattern>
        <radialGradient id="k2-map-glow" cx="56%" cy="44%" r="58%">
          <stop offset="0%" stopColor="#17201a" />
          <stop offset="100%" stopColor="#080b09" />
        </radialGradient>
      </defs>

      <rect width={W} height={H} fill="url(#k2-map-glow)" />
      <rect width={W} height={H} fill="url(#k2-grid)" />

      <g className="k2-contours" aria-hidden="true">
        <path d="M-20 170C120 110 240 205 360 160S610 60 760 130s210 40 270 10" />
        <path d="M-30 235C110 190 235 270 365 225S600 135 770 200s180 35 260 15" />
        <path d="M-20 420C100 350 220 455 350 405S610 320 780 380s170 50 250 25" />
        <path d="M-10 492C120 430 245 520 380 475S640 390 800 455s150 40 220 20" />
        <path d="M60 610C180 545 310 625 430 580S640 515 780 570s150 35 220 10" />
      </g>

      <path
        className="k2-river"
        d="M-30 585C120 545 150 470 255 455s155-60 235-115 145-60 245-25 155-5 300-70"
        aria-hidden="true"
      />
      <path
        className="k2-road"
        d="M70 690C140 590 240 555 330 480s195-70 270-165 135-95 245-115"
        aria-hidden="true"
      />

      <polygon className="k2-zone" points={zone} />

      {state.drones.map((drone) => {
        const meta = statusMeta(drone.status);
        const route = drone.route.map(project);
        return (
          <g key={drone.drone_id} className={`tone-${meta.tone}`}>
            <polyline
              className={`k2-route ${selectedDrone === drone.drone_id ? "is-selected" : ""}`}
              points={route.map(([x, y]) => `${x},${y}`).join(" ")}
            />
          </g>
        );
      })}

      <g className="k2-base" transform={`translate(${base[0]} ${base[1]})`}>
        <path d="M0 0l-10 17h20Z" />
        <circle r="3" cy="22" />
        <text x="16" y="20">БАЗА</text>
      </g>

      {findings.map((finding) => {
        const [x, y] = project([finding.lat, finding.lon]);
        const key = findingKey(finding);
        const tone = findingTone(finding.label);
        const active = selectedFinding === key;
        const calloutEnd = x > W - 150;
        return (
          <g
            key={key}
            className={`k2-incident-dot tone-${tone} ${active ? "is-selected" : ""}`}
            transform={`translate(${x} ${y})`}
            aria-hidden="true"
            onClick={() => onSelectFinding(key)}
          >
            <circle className="k2-hit" r="20" />
            <circle className="k2-halo" r={active ? 15 : 11} />
            <circle className="k2-core" r="4.5" />
            {active && (
              <text
                className="k2-callout"
                x={calloutEnd ? -18 : 18}
                y="-14"
                textAnchor={calloutEnd ? "end" : "start"}
              >
                {finding.drone_id} · {Math.round(finding.confidence * 100)}%
              </text>
            )}
          </g>
        );
      })}

      {state.drones.map((drone) => {
        const [x, y] = project([drone.lat, drone.lon]);
        const meta = statusMeta(drone.status);
        const active = selectedDrone === drone.drone_id;
        const anchorEnd = x > W - 190;
        return (
          <g
            key={drone.drone_id}
            className={`k2-drone-marker tone-${meta.tone} ${active ? "is-selected" : ""}`}
            transform={`translate(${x} ${y})`}
            aria-hidden="true"
            onClick={() => onSelectDrone(drone.drone_id)}
          >
            <circle className="k2-hit" r="22" />
            <path className="k2-drone-shape" d="M0-10 10 0 0 10-10 0Z" />
            <text className="k2-drone-label" x={anchorEnd ? -17 : 17} textAnchor={anchorEnd ? "end" : "start"} y="4">
              {drone.drone_id}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
