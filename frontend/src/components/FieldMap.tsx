import { useMemo } from "react";
import { contours } from "d3-contour";
import type { AgroSector } from "../lib/api";

type TaskInfo = { kind: string; risk: number; drone?: string };

type Tasks = {
  get(key: string): TaskInfo | undefined;
};

type Props = {
  sectors: AgroSector[];
  tasks: Tasks;
};

const SURFACE = 72;
const THRESHOLDS = [0.12, 0.3, 0.5, 0.72];

/** Плотное поле риска: билинейная интерполяция и лёгкое сглаживание сетки секторов. */
function buildSurface(sectors: AgroSector[], tasks: Tasks, cols: number, rows: number) {
  const raw = new Float32Array(cols * rows);
  sectors.forEach((sector, index) => {
    const row = Math.floor(index / cols);
    const col = index % cols;
    if (row < rows && col < cols) raw[row * cols + col] = tasks.get(sector.sector_id)?.risk ?? 0;
  });

  const coarse = new Float32Array(SURFACE * SURFACE);
  for (let y = 0; y < SURFACE; y += 1) {
    for (let x = 0; x < SURFACE; x += 1) {
      const gx = ((x + 0.5) / SURFACE) * cols - 0.5;
      const gy = ((y + 0.5) / SURFACE) * rows - 0.5;
      const x0 = Math.max(0, Math.min(cols - 1, Math.floor(gx)));
      const y0 = Math.max(0, Math.min(rows - 1, Math.floor(gy)));
      const x1 = Math.min(cols - 1, x0 + 1);
      const y1 = Math.min(rows - 1, y0 + 1);
      const tx = Math.max(0, Math.min(1, gx - x0));
      const ty = Math.max(0, Math.min(1, gy - y0));
      const top = raw[y0 * cols + x0] * (1 - tx) + raw[y0 * cols + x1] * tx;
      const bottom = raw[y1 * cols + x0] * (1 - tx) + raw[y1 * cols + x1] * tx;
      coarse[y * SURFACE + x] = top * (1 - ty) + bottom * ty;
    }
  }

  const smooth = new Float32Array(SURFACE * SURFACE);
  for (let y = 0; y < SURFACE; y += 1) {
    for (let x = 0; x < SURFACE; x += 1) {
      let sum = 0;
      let weight = 0;
      for (let dy = -2; dy <= 2; dy += 1) {
        for (let dx = -2; dx <= 2; dx += 1) {
          const nx = x + dx;
          const ny = y + dy;
          if (nx < 0 || ny < 0 || nx >= SURFACE || ny >= SURFACE) continue;
          const w = Math.exp(-(dx * dx + dy * dy) / 3.2);
          sum += coarse[ny * SURFACE + nx] * w;
          weight += w;
        }
      }
      smooth[y * SURFACE + x] = weight ? sum / weight : 0;
    }
  }
  return smooth;
}

function featurePath(feature: { coordinates: number[][][][] }) {
  const scale = 100 / SURFACE;
  const parts: string[] = [];
  for (const polygon of feature.coordinates) {
    for (const ring of polygon) {
      if (ring.length < 4) continue;
      const points = ring
        .slice(0, -1)
        .map(([x, y], index) => `${index === 0 ? "M" : "L"}${(x * scale).toFixed(2)},${(y * scale).toFixed(2)}`);
      parts.push(`${points.join(" ")} Z`);
    }
  }
  return parts.join(" ");
}

/**
 * Карта секторов: контуры риска по реальным значениям плана (d3-contour)
 * поверх сетки полей. Ячейки `.agro-cell` остаются интерактивным и доступным слоем.
 */
export function FieldMap({ sectors, tasks }: Props) {
  const cols = Math.max(1, Math.round(Math.sqrt(sectors.length)) || 10);
  const rows = Math.max(1, Math.ceil(sectors.length / cols));

  const features = useMemo(() => {
    if (!sectors.length) return [];
    const surface = buildSurface(sectors, tasks, cols, rows);
    return contours().size([SURFACE, SURFACE]).thresholds(THRESHOLDS)(Array.from(surface));
  }, [sectors, tasks, cols, rows]);

  const size = (surfaces: { coordinates: number[][][][] }[]) => surfaces;

  return (
    <div className="field-map">
      <svg className="field-map-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" focusable="false">
        <rect className="field-map-ground" x="0" y="0" width="100" height="100" />
        <g className="field-map-grid">
          {Array.from({ length: cols - 1 }, (_, i) => (
            <line key={`v${i}`} x1={((i + 1) / cols) * 100} y1="0" x2={((i + 1) / cols) * 100} y2="100" />
          ))}
          {Array.from({ length: rows - 1 }, (_, i) => (
            <line key={`h${i}`} x1="0" y1={((i + 1) / rows) * 100} x2="100" y2={((i + 1) / rows) * 100} />
          ))}
        </g>
        {size(features).map((feature, index) => {
          const d = featurePath(feature);
          return d ? <path key={index} className={`field-map-zone zone-${index}`} d={d} fillRule="evenodd" /> : null;
        })}
        <g className="field-map-dots">
          {sectors.map((sector, index) => {
            const task = tasks.get(sector.sector_id);
            if (!task) return null;
            const row = Math.floor(index / cols);
            const col = index % cols;
            return (
              <circle
                key={sector.sector_id}
                className={`field-map-dot is-${task.kind}`}
                cx={((col + 0.5) / cols) * 100}
                cy={((row + 0.5) / rows) * 100}
                r={task.kind === "treat" ? 0.95 : 0.7}
              />
            );
          })}
        </g>
        <line className="field-map-scan" x1="0" y1="0" x2="100" y2="0" />
      </svg>
      <div
        className="field-map-cells agro-map"
        role="list"
        aria-label="Сектора поля"
        style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}
      >
        {sectors.map((sector) => {
          const task = tasks.get(sector.sector_id);
          const state = task?.kind ?? "idle";
          const title = task
            ? `${sector.sector_id} · ${sector.crop} · ${task.kind === "treat" ? "обработка" : "разведка"} · риск ${Math.round(task.risk * 100)}% · ${task.drone ?? ""}`
            : `${sector.sector_id} · ${sector.crop} · вне плана`;
          return (
            <span
              key={sector.sector_id}
              role="listitem"
              className={`agro-cell is-${state}`}
              title={title}
              aria-label={title}
            />
          );
        })}
      </div>
    </div>
  );
}
