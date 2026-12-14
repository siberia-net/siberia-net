import { useMemo } from "react";

type Tone = "pollen" | "chlorophyll" | "steel" | "clay";

type Props = {
  tone?: Tone;
  className?: string;
  seed?: number;
  lines?: number;
  flip?: boolean;
};

function seeded(seed: number) {
  let value = Math.abs(Math.round(seed * 7919)) % 2147483647;
  if (value <= 0) value = 1;
  return () => {
    value = (value * 16807) % 2147483647;
    return (value - 1) / 2147483646;
  };
}

/** Плавная линия через точки: квадратичные сегменты по серединам. */
function smoothPath(points: Array<[number, number]>) {
  if (points.length < 2) return "";
  let d = `M${points[0][0].toFixed(1)},${points[0][1].toFixed(1)}`;
  for (let i = 1; i < points.length - 1; i += 1) {
    const [x1, y1] = points[i];
    const [x2, y2] = points[i + 1];
    d += ` Q${x1.toFixed(1)},${y1.toFixed(1)} ${((x1 + x2) / 2).toFixed(1)},${((y1 + y2) / 2).toFixed(1)}`;
  }
  const last = points[points.length - 1];
  return `${d} L${last[0].toFixed(1)},${last[1].toFixed(1)}`;
}

function buildPaths(seed: number, count: number, flip: boolean) {
  const rand = seeded(seed);
  const width = 1200;
  const height = 360;
  const phases = [0, 1, 2, 3].map(() => rand() * Math.PI * 2);
  const freqs = [0.85, 1.6, 2.9, 4.7].map((f) => f * (0.8 + rand() * 0.45));
  const amps = [30, 16, 8, 3.5];
  const paths: string[] = [];
  for (let line = 0; line < count; line += 1) {
    const t = line / Math.max(1, count - 1);
    const baseY = 48 + t * 264;
    const ridges = 2 + Math.round(rand() * 2);
    const ridgeX = Array.from({ length: ridges }, () => rand() * width);
    const ridgeW = Array.from({ length: ridges }, () => 80 + rand() * 180);
    const ridgeA = Array.from({ length: ridges }, () => (rand() - 0.3) * 110);
    const points: Array<[number, number]> = [];
    for (let i = 0; i <= 36; i += 1) {
      const x = (i / 36) * width;
      let y = 0;
      freqs.forEach((f, k) => {
        y += Math.sin(x * 0.0075 * f + phases[k] + t * 1.9) * amps[k] * (0.55 + 0.45 * Math.sin(t * 4.6 + k));
      });
      ridgeX.forEach((rx, k) => {
        const delta = (x - rx) / ridgeW[k];
        y += ridgeA[k] * Math.exp(-delta * delta) * (0.35 + 0.9 * t);
      });
      points.push([x, baseY + (flip ? 1 : -1) * y]);
    }
    paths.push(smoothPath(points));
  }
  return { paths, height };
}

/** Стилизованный лист-образец для пустого состояния диагностики. */
export function LeafSpecimen() {
  const veins = [0, 1, 2, 3, 4, 5, 6];
  return (
    <svg className="leaf-specimen" viewBox="0 0 200 240" aria-hidden="true" focusable="false">
      <path
        className="leaf-outline"
        d="M100 14 C150 54 172 112 148 168 C132 204 112 224 100 232 C88 224 68 204 52 168 C28 112 50 54 100 14 Z"
      />
      <path className="leaf-rib" d="M100 24 L100 226" />
      {veins.map((index) => {
        const y = 54 + index * 24;
        const width = 38 - Math.abs(index - 2.5) * 6;
        return (
          <g key={index}>
            <path className="leaf-vein" d={`M100 ${y} C${100 - width * 0.5} ${y - 7} ${100 - width} ${y - 4} ${100 - width - 6} ${y + 9}`} />
            <path className="leaf-vein" d={`M100 ${y} C${100 + width * 0.5} ${y - 7} ${100 + width} ${y - 4} ${100 + width + 6} ${y + 9}`} />
          </g>
        );
      })}
      <line className="leaf-scan" x1="32" y1="0" x2="168" y2="0" />
    </svg>
  );
}

/**
 * Контурная лента — научная абстракция живого поля из главного экрана.
 * Декоративный фон для заголовков рабочих страниц (не данные).
 */
export function ContourBand({ tone = "pollen", className = "", seed = 7, lines = 22, flip = false }: Props) {
  const { paths } = useMemo(() => buildPaths(seed, lines, flip), [seed, lines, flip]);
  return (
    <svg
      className={`contour-band tone-${tone}${className ? ` ${className}` : ""}`}
      viewBox="0 0 1200 360"
      preserveAspectRatio="none"
      aria-hidden="true"
      focusable="false"
    >
      <g className="contour-band-lines">
        {paths.map((d, index) => (
          <path key={index} d={d} />
        ))}
      </g>
      <line className="contour-band-scan" x1="0" y1="0" x2="0" y2="360" />
    </svg>
  );
}
