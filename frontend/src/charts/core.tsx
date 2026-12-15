import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";

/* KARDON Charts — единая компактная система графиков без внешних зависимостей.
   Все визуализации строятся из реальных данных, поддерживают подсказки,
   анимацию и экспорт SVG/PNG/CSV. */

export type ChartColor = "chlorophyll" | "pollen" | "steel" | "clay" | "violet" | "teal";
const PALETTE: ChartColor[] = ["chlorophyll", "pollen", "steel", "clay", "violet", "teal"];

function chartColor(color: ChartColor | undefined, index: number): ChartColor {
  return color ?? PALETTE[index % PALETTE.length];
}

function colorVar(color: ChartColor): string {
  return `var(--kc-${color})`;
}

const SVG_CSS = `
.kc-svg{font-family:"Golos Text","Segoe UI",system-ui,sans-serif;--kc-text:#a9a397;--kc-strong:#ebe5d9;--kc-grid:rgba(235,229,217,.09);--kc-line:rgba(235,229,217,.26);--kc-bg:transparent;--kc-chlorophyll:#93b77d;--kc-pollen:#e3b25a;--kc-steel:#8fb1c5;--kc-clay:#d98a75;--kc-violet:#c7a6d9;--kc-teal:#7fc4b0}
.kc-svg[data-export-theme="light"]{--kc-text:#4f554d;--kc-strong:#1f241f;--kc-grid:rgba(31,36,31,.12);--kc-line:rgba(31,36,31,.32);--kc-bg:#ffffff;--kc-chlorophyll:#3f6b3a;--kc-pollen:#9a6a12;--kc-steel:#355f7a;--kc-clay:#a8472f;--kc-violet:#75508f;--kc-teal:#2c7566}
.kc-bg{fill:var(--kc-bg)}
.kc-axis{fill:var(--kc-text);font-size:10px;font-family:"Plex Mono",ui-monospace,monospace}
.kc-axis-title{fill:var(--kc-text);font-size:10px;font-family:"Golos Text","Segoe UI",sans-serif;font-weight:600;letter-spacing:.04em}
.kc-export-only{display:none}
.kc-svg[data-export-theme="light"] .kc-export-only{display:inline}
.kc-grid{stroke:var(--kc-grid);stroke-width:1}
.kc-axis-line{stroke:var(--kc-line);stroke-width:1}
.kc-zero{stroke:var(--kc-line);stroke-width:1;stroke-dasharray:3 4}
.kc-line{fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.kc-line-dash{stroke-dasharray:5 5}
.kc-line-draw{stroke-dasharray:1;stroke-dashoffset:1;animation:kc-draw .75s cubic-bezier(.2,.8,.2,1) forwards}
.kc-band{stroke:none;opacity:.14}
.kc-dot{stroke:var(--kc-bg);stroke-width:1.4}
.kc-hit{fill:transparent}
.kc-anim-rise{transform-box:fill-box;transform-origin:center bottom;animation:kc-rise .52s cubic-bezier(.2,.8,.2,1) both}
.kc-anim-grow{transform-box:fill-box;transform-origin:left center;animation:kc-grow .52s cubic-bezier(.2,.8,.2,1) both}
.kc-anim-fade{animation:kc-fade .42s ease both}
.kc-cell{transition:opacity .15s ease,stroke .15s ease}
.kc-cell:hover{stroke:var(--kc-strong);stroke-width:1.5}
@keyframes kc-draw{to{stroke-dashoffset:0}}
@keyframes kc-rise{from{opacity:0;transform:scaleY(.02)}to{opacity:1;transform:scaleY(1)}}
@keyframes kc-grow{from{opacity:0;transform:scaleX(.02)}to{opacity:1;transform:scaleX(1)}}
@keyframes kc-fade{from{opacity:0}to{opacity:1}}
@media (prefers-reduced-motion:reduce){.kc-line-draw{animation:none;stroke-dashoffset:0}.kc-anim-rise,.kc-anim-grow,.kc-anim-fade{animation:none!important}}
`;

function useWidth<T extends HTMLElement>(initial = 720) {
  const ref = useRef<T | null>(null);
  const [width, setWidth] = useState(initial);
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const measure = () => {
      const value = Math.round(element.getBoundingClientRect().width);
      if (value > 0) setWidth(value);
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

function downloadBlob(content: BlobPart, type: string, name: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function escapeCsv(value: string | number | null | undefined): string {
  const text = value == null ? "" : String(value);
  return /[",\n;]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

function csvText(rows: Array<Array<string | number | null | undefined>>): string {
  return "\uFEFF" + rows.map((row) => row.map(escapeCsv).join(",")).join("\r\n");
}

export type CsvRows = Array<Array<string | number | null | undefined>>;

function exportSvgClone(svg: SVGSVGElement) {
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("data-export-theme", "light");
  const width = Number(clone.getAttribute("width") || 720);
  const height = Number(clone.getAttribute("height") || 300);
  clone.setAttribute("viewBox", `0 0 ${width} ${height}`);
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));
  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n${new XMLSerializer().serializeToString(clone)}`;
  return { xml, width, height };
}

function useChartExport(svgRef: React.RefObject<SVGSVGElement | null>, name: string, csv?: CsvRows) {
  const [busy, setBusy] = useState(false);
  const downloadSvg = () => {
    const svg = svgRef.current;
    if (!svg) return;
    const { xml } = exportSvgClone(svg);
    downloadBlob(xml, "image/svg+xml;charset=utf-8", `${name}.svg`);
  };
  const downloadPng = async () => {
    const svg = svgRef.current;
    if (!svg || busy) return;
    setBusy(true);
    try {
      const { xml, width, height } = exportSvgClone(svg);
      const url = URL.createObjectURL(new Blob([xml], { type: "image/svg+xml;charset=utf-8" }));
      const image = new Image();
      image.decoding = "sync";
      await new Promise<void>((resolve, reject) => {
        image.onload = () => resolve();
        image.onerror = () => reject(new Error("svg render failed"));
        image.src = url;
      });
      const scale = 2;
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(width * scale));
      canvas.height = Math.max(1, Math.round(height * scale));
      const context = canvas.getContext("2d");
      if (!context) throw new Error("canvas unavailable");
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
      if (blob) downloadBlob(blob, "image/png", `${name}.png`);
    } catch {
      // fallback to SVG if the environment cannot rasterize
      downloadSvg();
    } finally {
      setBusy(false);
    }
  };
  const downloadCsv = () => {
    if (!csv) return;
    downloadBlob(csvText(csv), "text/csv;charset=utf-8", `${name}.csv`);
  };
  return { downloadSvg, downloadPng, downloadCsv, busy };
}

function ChartExport({
  svgRef,
  name,
  csv,
}: {
  svgRef: React.RefObject<SVGSVGElement | null>;
  name: string;
  csv?: CsvRows;
}) {
  const api = useChartExport(svgRef, name, csv);
  return (
    <div className="kc-export" role="group" aria-label="Экспорт графика">
      <button type="button" className="kc-export-btn" onClick={api.downloadPng} disabled={api.busy} title="Скачать PNG в светлой теме для отчёта">
        PNG
      </button>
      <button type="button" className="kc-export-btn" onClick={api.downloadSvg} title="Скачать векторный SVG">
        SVG
      </button>
      {csv ? (
        <button type="button" className="kc-export-btn" onClick={api.downloadCsv} title="Скачать исходные данные CSV">
          CSV
        </button>
      ) : null}
    </div>
  );
}

function ChartShell({
  title,
  subtitle,
  footnote,
  name,
  csv,
  svgRef,
  children,
  compactHeader = false,
}: {
  title?: string;
  subtitle?: string;
  footnote?: string;
  name: string;
  csv?: CsvRows;
  svgRef: React.RefObject<SVGSVGElement | null>;
  children: ReactNode;
  compactHeader?: boolean;
}) {
  return (
    <figure className={`kc-figure${compactHeader ? " is-compact" : ""}`}>
      {title || subtitle ? (
        <figcaption className="kc-fig-head">
          <div>
            {title ? <b>{title}</b> : null}
            {subtitle ? <span>{subtitle}</span> : null}
          </div>
          <ChartExport svgRef={svgRef} name={name} csv={csv} />
        </figcaption>
      ) : (
        <div className="kc-fig-head is-tools-only">
          <ChartExport svgRef={svgRef} name={name} csv={csv} />
        </div>
      )}
      {children}
      {footnote ? <p className="kc-footnote">{footnote}</p> : null}
    </figure>
  );
}

function niceTicks(minValue: number, maxValue: number, count = 5): number[] {
  if (!Number.isFinite(minValue) || !Number.isFinite(maxValue)) return [0, 1];
  if (minValue === maxValue) {
    const delta = Math.abs(minValue) > 1 ? Math.abs(minValue) * 0.2 : 1;
    minValue -= delta;
    maxValue += delta;
  }
  const span = maxValue - minValue;
  const rawStep = span / Math.max(2, count - 1);
  const power = 10 ** Math.floor(Math.log10(rawStep));
  const fraction = rawStep / power;
  const step = (fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10) * power;
  const start = Math.floor(minValue / step) * step;
  const end = Math.ceil(maxValue / step) * step;
  const ticks: number[] = [];
  for (let value = start; value <= end + step * 1e-6; value += step) {
    ticks.push(Number(value.toFixed(10)));
    if (ticks.length > 16) break;
  }
  return ticks;
}

function defaultFormat(value: number): string {
  if (!Number.isFinite(value)) return "—";
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `${(value / 1_000_000).toLocaleString("ru-RU", { maximumFractionDigits: 2 })} млн`;
  if (abs >= 10_000) return `${(value / 1_000).toLocaleString("ru-RU", { maximumFractionDigits: 1 })} тыс.`;
  if (abs >= 100) return Math.round(value).toLocaleString("ru-RU");
  if (abs >= 10) return value.toLocaleString("ru-RU", { maximumFractionDigits: 1 });
  return value.toLocaleString("ru-RU", { maximumFractionDigits: 2 });
}

function truncate(text: string, max: number): string {
  if (text.length <= max) return text;
  return `${text.slice(0, Math.max(1, max - 1)).trimEnd()}…`;
}

function tooltipStyle(px: number, py: number, width: number, approximateWidth = 190): CSSProperties {
  const left = Math.max(6, Math.min(width - approximateWidth - 6, px + 12));
  return { left, top: Math.max(4, py - 12) };
}

/* ---------------- LineChart ---------------- */

export type LinePoint = {
  x: number;
  y: number;
  low?: number | null;
  high?: number | null;
  meta?: string;
};

export type LineSeries = {
  id: string;
  name: string;
  color?: ChartColor;
  points: LinePoint[];
  dashed?: boolean;
};

export function LineChart({
  series,
  xLabel,
  yLabel,
  unit = "",
  height = 260,
  formatX,
  formatY = defaultFormat,
  title,
  subtitle,
  footnote,
  name = "kardon-line",
  animateKey = "",
  yDomain,
  showLegend = true,
  exportCsv,
}: {
  series: LineSeries[];
  xLabel?: string;
  yLabel?: string;
  unit?: string;
  height?: number;
  formatX?: (x: number) => string;
  formatY?: (value: number) => string;
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
  animateKey?: string | number;
  yDomain?: [number, number];
  showLegend?: boolean;
  exportCsv?: CsvRows;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(760);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<{ x: number; px: number; py: number } | null>(null);
  const compact = width < 540;
  const clean = useMemo(
    () =>
      series
        .map((item, index) => ({
          ...item,
          color: chartColor(item.color, index),
          points: item.points.filter((point) => Number.isFinite(point.x) && Number.isFinite(point.y)).sort((a, b) => a.x - b.x),
        }))
        .filter((item) => item.points.length > 0),
    [series],
  );
  const allX = useMemo(
    () => Array.from(new Set(clean.flatMap((item) => item.points.map((point) => point.x)))).sort((a, b) => a - b),
    [clean],
  );
  const allY = useMemo(
    () =>
      clean.flatMap((item) =>
        item.points.flatMap((point) =>
          [point.y, point.low, point.high].filter((value): value is number => typeof value === "number" && Number.isFinite(value)),
        ),
      ),
    [clean],
  );
  const pad = { left: compact ? 45 : 58, right: 16, top: 20, bottom: compact ? 32 : 38 };
  const plotW = Math.max(40, width - pad.left - pad.right);
  const plotH = Math.max(40, height - pad.top - pad.bottom);
  const rawMin = Math.min(...allY);
  const rawMax = Math.max(...allY);
  const ySpan = rawMax - rawMin || Math.abs(rawMax) || 1;
  const domain = yDomain ?? [rawMin - ySpan * 0.08, rawMax + ySpan * 0.12];
  const yTicks = niceTicks(domain[0], domain[1], compact ? 4 : 5);
  const yMin = Math.min(domain[0], yTicks[0]);
  const yMax = Math.max(domain[1], yTicks[yTicks.length - 1]);
  const xMin = allX[0];
  const xMax = allX[allX.length - 1];
  const xScale = (x: number) => {
    if (allX.length === 1 || xMax === xMin) return pad.left + plotW / 2;
    return pad.left + ((x - xMin) / (xMax - xMin)) * plotW;
  };
  const yScale = (value: number) => pad.top + (1 - (value - yMin) / (yMax - yMin || 1)) * plotH;
  const formatXValue = formatX ?? ((value: number) => defaultFormat(value));
  const xTicks = useMemo(() => {
    if (allX.length <= (compact ? 5 : 7)) return allX;
    const result: number[] = [];
    const step = (allX.length - 1) / (compact ? 4 : 6);
    for (let i = 0; i <= (compact ? 4 : 6); i += 1) result.push(allX[Math.round(i * step)]);
    return Array.from(new Set(result));
  }, [allX, compact]);
  const csv = exportCsv ?? [
    ["series", "x", "y", "low", "high"],
    ...clean.flatMap((item) => item.points.map((point) => [item.name, point.x, point.y, point.low ?? "", point.high ?? ""])),
  ];

  const onPointerMove = (event: React.PointerEvent<SVGSVGElement>) => {
    if (!allX.length) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;
    if (px < pad.left - 8 || px > width - pad.right + 8) {
      setHover(null);
      return;
    }
    let nearest = allX[0];
    let best = Infinity;
    for (const x of allX) {
      const distance = Math.abs(xScale(x) - px);
      if (distance < best) {
        best = distance;
        nearest = x;
      }
    }
    setHover({ x: nearest, px, py });
  };

  const hoverRows = hover
    ? clean
        .map((item) => {
          const point = item.points.find((candidate) => Math.abs(candidate.x - hover.x) < 1e-6);
          return point ? { item, point } : null;
        })
        .filter((entry): entry is { item: (typeof clean)[number]; point: LinePoint } => entry !== null)
    : [];

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {clean.length === 0 || allY.length === 0 ? (
          <div className="kc-empty">Нет данных для графика</div>
        ) : (
          <>
            {showLegend ? (
              <div className="kc-legend" aria-label="Легенда">
                {clean.map((item) => (
                  <span key={item.id}>
                    <i style={{ background: colorVar(item.color) }} />
                    {item.name}
                  </span>
                ))}
              </div>
            ) : null}
            <div className="kc-plot-wrap" style={{ height }}>
              <svg
                ref={svgRef}
                className="kc-svg"
                width={width}
                height={height}
                viewBox={`0 0 ${width} ${height}`}
                role="img"
                aria-label={title || subtitle || `График ${yLabel || ""}`}
                onPointerMove={onPointerMove}
                onPointerLeave={() => setHover(null)}
              >
                <style>{SVG_CSS}</style>
                <rect className="kc-bg" width={width} height={height} />
                {yLabel || unit || xLabel ? (
                  <text x={pad.left} y={11} className="kc-axis-title">
                    {[yLabel, unit].filter(Boolean).join(", ")}
                  </text>
                ) : null}
                {yTicks.map((tick) => (
                  <g key={tick}>
                    <line x1={pad.left} x2={width - pad.right} y1={yScale(tick)} y2={yScale(tick)} className="kc-grid" />
                    <text x={pad.left - 7} y={yScale(tick) + 3.5} textAnchor="end" className="kc-axis">
                      {formatY(tick)}
                    </text>
                  </g>
                ))}
                <line x1={pad.left} x2={width - pad.right} y1={height - pad.bottom} y2={height - pad.bottom} className="kc-axis-line" />
                {xTicks.map((tick) => (
                  <text
                    key={tick}
                    x={xScale(tick)}
                    y={height - pad.bottom + 15}
                    textAnchor="middle"
                    className="kc-axis"
                  >
                    {truncate(formatXValue(tick), compact ? 9 : 16)}
                  </text>
                ))}
                {xLabel ? (
                  <text x={width - pad.right} y={height - 4} textAnchor="end" className="kc-axis-title">
                    {xLabel}
                  </text>
                ) : null}
                {clean.map((item, seriesIndex) => {
                  const hasBand = item.points.length > 1 && item.points.every((point) => typeof point.low === "number" && typeof point.high === "number");
                  const bandPath = hasBand
                    ? [
                        ...item.points.map((point, index) => `${index === 0 ? "M" : "L"}${xScale(point.x).toFixed(1)},${yScale(point.high as number).toFixed(1)}`),
                        ...[...item.points].reverse().map((point, index) => `${index === 0 ? "L" : "L"}${xScale(point.x).toFixed(1)},${yScale(point.low as number).toFixed(1)}`),
                        "Z",
                      ].join(" ")
                    : "";
                  const linePath = item.points
                    .map((point, index) => `${index === 0 ? "M" : "L"}${xScale(point.x).toFixed(1)},${yScale(point.y).toFixed(1)}`)
                    .join(" ");
                  return (
                    <g key={`${animateKey}-${item.id}`}>
                      {hasBand ? (
                        <path d={bandPath} className="kc-band kc-anim-fade" fill={colorVar(item.color)} style={{ animationDelay: `${seriesIndex * 70}ms` }} />
                      ) : null}
                      <path
                        d={linePath}
                        className={`kc-line kc-line-draw${item.dashed ? " kc-line-dash" : ""}`}
                        pathLength={1}
                        style={{ stroke: colorVar(item.color), animationDelay: `${seriesIndex * 70}ms` }}
                      />
                      {item.points.map((point, index) => (
                        <circle
                          key={`${point.x}-${index}`}
                          cx={xScale(point.x)}
                          cy={yScale(point.y)}
                          r={compact ? 2.7 : 3.2}
                          className="kc-dot"
                          fill={colorVar(item.color)}
                        />
                      ))}
                    </g>
                  );
                })}
                {hover ? (
                  <g>
                    <line
                      x1={xScale(hover.x)}
                      x2={xScale(hover.x)}
                      y1={pad.top}
                      y2={height - pad.bottom}
                      className="kc-axis-line"
                      strokeDasharray="3 4"
                    />
                    {hoverRows.map(({ item, point }) => (
                      <circle
                        key={item.id}
                        cx={xScale(point.x)}
                        cy={yScale(point.y)}
                        r={5.2}
                        fill="none"
                        stroke={colorVar(item.color)}
                        strokeWidth={2}
                      />
                    ))}
                  </g>
                ) : null}
              </svg>
              {hover && hoverRows.length ? (
                <div className="kc-tooltip" style={tooltipStyle(hover.px, hover.py, width)} role="status">
                  <b>{formatXValue(hover.x)}</b>
                  {hoverRows.map(({ item, point }) => (
                    <span key={item.id} className="kc-tip-row">
                      <i style={{ background: colorVar(item.color) }} />
                      <span>{item.name}</span>
                      <strong>
                        {formatY(point.y)}
                        {unit ? ` ${unit}` : ""}
                      </strong>
                    </span>
                  ))}
                  {hoverRows[0]?.point.meta ? <em>{hoverRows[0].point.meta}</em> : null}
                </div>
              ) : null}
            </div>
          </>
        )}
      </div>
    </ChartShell>
  );
}

/* ---------------- GroupedBarChart ---------------- */

export function GroupedBarChart({
  categories,
  series,
  title,
  subtitle,
  footnote,
  name = "kardon-bars",
  height = 260,
  formatY = defaultFormat,
  unit = "",
  animateKey = "",
}: {
  categories: string[];
  series: Array<{ id: string; name: string; color?: ChartColor; values: Array<number | null> }>;
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
  height?: number;
  formatY?: (value: number) => string;
  unit?: string;
  animateKey?: string | number;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(760);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<{ category: number; series: number; px: number; py: number } | null>(null);
  const compact = width < 540;
  const colors = series.map((item, index) => chartColor(item.color, index));
  const allValues = series.flatMap((item) => item.values.filter((value): value is number => typeof value === "number" && Number.isFinite(value)));
  const maxValue = Math.max(0, ...allValues);
  const minValue = Math.min(0, ...allValues);
  const ticks = niceTicks(minValue, maxValue || 1, compact ? 4 : 5);
  const yMin = Math.min(minValue, ticks[0]);
  const yMax = Math.max(maxValue, ticks[ticks.length - 1]) || 1;
  const pad = { left: compact ? 46 : 58, right: 14, top: 20, bottom: 38 };
  const plotW = Math.max(40, width - pad.left - pad.right);
  const plotH = Math.max(40, height - pad.top - pad.bottom);
  const yScale = (value: number) => pad.top + (1 - (value - yMin) / (yMax - yMin || 1)) * plotH;
  const zeroY = yScale(0);
  const groupW = plotW / Math.max(1, categories.length);
  const barGap = 3;
  const innerW = Math.min(groupW * 0.72, 18 * Math.max(1, series.length));
  const barW = Math.max(3, (innerW - barGap * Math.max(0, series.length - 1)) / Math.max(1, series.length));
  const showValues = !compact && categories.length <= 8 && series.length <= 3;
  const csv: CsvRows = [
    ["category", ...series.map((item) => item.name)],
    ...categories.map((category, index) => [category, ...series.map((item) => item.values[index] ?? "")]),
  ];
  const onMove = (event: React.PointerEvent<SVGSVGElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;
    const category = Math.floor((px - pad.left) / groupW);
    if (category < 0 || category >= categories.length) {
      setHover(null);
      return;
    }
    let nearestSeries = 0;
    let best = Infinity;
    series.forEach((_, index) => {
      const center = pad.left + category * groupW + groupW / 2 + (index - (series.length - 1) / 2) * (barW + barGap);
      const distance = Math.abs(center - px);
      if (distance < best) {
        best = distance;
        nearestSeries = index;
      }
    });
    setHover({ category, series: nearestSeries, px, py });
  };
  const hoverValue = hover ? series[hover.series]?.values[hover.category] : null;

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {categories.length === 0 || allValues.length === 0 ? (
          <div className="kc-empty">Нет данных для графика</div>
        ) : (
          <>
            <div className="kc-legend">
              {series.map((item, index) => (
                <span key={item.id}>
                  <i style={{ background: colorVar(colors[index]) }} />
                  {item.name}
                </span>
              ))}
            </div>
            <div className="kc-plot-wrap" style={{ height }}>
              <svg
                ref={svgRef}
                className="kc-svg"
                width={width}
                height={height}
                viewBox={`0 0 ${width} ${height}`}
                role="img"
                aria-label={title || "Сравнение категорий"}
                onPointerMove={onMove}
                onPointerLeave={() => setHover(null)}
              >
                <style>{SVG_CSS}</style>
                <rect className="kc-bg" width={width} height={height} />
                {unit ? <text x={pad.left} y={11} className="kc-axis-title">{unit}</text> : null}
                {ticks.map((tick) => (
                  <g key={tick}>
                    <line x1={pad.left} x2={width - pad.right} y1={yScale(tick)} y2={yScale(tick)} className="kc-grid" />
                    <text x={pad.left - 7} y={yScale(tick) + 3.5} textAnchor="end" className="kc-axis">{formatY(tick)}</text>
                  </g>
                ))}
                <line x1={pad.left} x2={width - pad.right} y1={zeroY} y2={zeroY} className="kc-axis-line" />
                {categories.map((category, categoryIndex) => {
                  const groupStart = pad.left + categoryIndex * groupW + (groupW - innerW) / 2;
                  return (
                    <g key={`${animateKey}-${category}`}>
                      {series.map((item, seriesIndex) => {
                        const value = item.values[categoryIndex];
                        if (value == null || !Number.isFinite(value)) return null;
                        const x = groupStart + seriesIndex * (barW + barGap);
                        const yTop = Math.min(yScale(value), zeroY);
                        const barHeight = Math.max(1, Math.abs(yScale(value) - zeroY));
                        return (
                          <rect
                            key={item.id}
                            x={x}
                            y={yTop}
                            width={barW}
                            height={barHeight}
                            rx={1.5}
                            fill={colorVar(colors[seriesIndex])}
                            opacity={hover && (hover.category !== categoryIndex || hover.series !== seriesIndex) ? 0.45 : 0.92}
                            className="kc-anim-rise"
                            style={{ animationDelay: `${Math.min(240, categoryIndex * 28 + seriesIndex * 40)}ms` }}
                          />
                        );
                      })}
                      <text
                        x={pad.left + categoryIndex * groupW + groupW / 2}
                        y={height - pad.bottom + 15}
                        textAnchor="middle"
                        className="kc-axis"
                      >
                        {truncate(category, compact ? 8 : 14)}
                      </text>
                    </g>
                  );
                })}
                {showValues
                  ? categories.flatMap((_, categoryIndex) =>
                      series.map((item, seriesIndex) => {
                        const value = item.values[categoryIndex];
                        if (value == null || !Number.isFinite(value)) return null;
                        const x = pad.left + categoryIndex * groupW + groupW / 2 + (seriesIndex - (series.length - 1) / 2) * (barW + barGap);
                        return (
                          <text key={`${categoryIndex}-${seriesIndex}`} x={x} y={yScale(value) - 4} textAnchor="middle" className="kc-axis">
                            {formatY(value)}
                          </text>
                        );
                      }),
                    )
                  : null}
              </svg>
              {hover && hoverValue != null ? (
                <div className="kc-tooltip" style={tooltipStyle(hover.px, hover.py, width)} role="status">
                  <b>{categories[hover.category]}</b>
                  <span className="kc-tip-row">
                    <i style={{ background: colorVar(colors[hover.series]) }} />
                    <span>{series[hover.series]?.name}</span>
                    <strong>
                      {formatY(hoverValue)}
                      {unit ? ` ${unit}` : ""}
                    </strong>
                  </span>
                </div>
              ) : null}
            </div>
          </>
        )}
      </div>
    </ChartShell>
  );
}

/* ---------------- HBarChart ---------------- */

export function HBarChart({
  rows,
  title,
  subtitle,
  footnote,
  name = "kardon-hbars",
  formatValue = defaultFormat,
  unit = "",
  animateKey = "",
}: {
  rows: Array<{ id: string; label: string; value: number; color?: ChartColor; note?: string }>;
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
  formatValue?: (value: number) => string;
  unit?: string;
  animateKey?: string | number;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(720);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const compact = width < 540;
  const labelW = compact ? 108 : 190;
  const valueW = compact ? 74 : 104;
  const rowH = compact ? 34 : 36;
  const top = 16;
  const height = Math.max(60, top + rows.length * rowH + 8);
  const plotW = Math.max(30, width - labelW - valueW - 18);
  const maxValue = Math.max(1e-9, ...rows.map((row) => Math.abs(row.value)));
  const csv: CsvRows = [["label", "value", "note"], ...rows.map((row) => [row.label, row.value, row.note ?? ""])];

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {rows.length === 0 ? (
          <div className="kc-empty">Нет данных для графика</div>
        ) : (
          <div className="kc-plot-wrap" style={{ height }}>
            <svg
              ref={svgRef}
              className="kc-svg"
              width={width}
              height={height}
              viewBox={`0 0 ${width} ${height}`}
              role="img"
              aria-label={title || "Структура показателей"}
            >
              <style>{SVG_CSS}</style>
              <rect className="kc-bg" width={width} height={height} />
              {unit ? <text x={4} y={11} className="kc-axis-title">{unit}</text> : null}
              {rows.map((row, index) => {
                const y = top + index * rowH;
                const barWidth = Math.max(2, (Math.abs(row.value) / maxValue) * plotW);
                const color = chartColor(row.color, index);
                const negative = row.value < 0;
                return (
                  <g
                    key={`${animateKey}-${row.id}`}
                    opacity={hover == null || hover === index ? 1 : 0.55}
                    onMouseEnter={() => setHover(index)}
                    onMouseLeave={() => setHover(null)}
                  >
                    <title>{`${row.label}: ${formatValue(row.value)}${unit ? ` ${unit}` : ""}${row.note ? ` · ${row.note}` : ""}`}</title>
                    <text
                      x={labelW - 10}
                      y={y + rowH / 2 + 3.5}
                      textAnchor="end"
                      className="kc-axis"
                      style={{ fill: "var(--kc-strong)", fontSize: compact ? "10px" : "11px" }}
                    >
                      {truncate(row.label, compact ? 17 : 30)}
                    </text>
                    <rect
                      x={labelW}
                      y={y + 8}
                      width={plotW}
                      height={rowH - 16}
                      rx={2}
                      fill="var(--kc-grid)"
                    />
                    <rect
                      x={negative ? labelW + plotW - barWidth : labelW}
                      y={y + 8}
                      width={barWidth}
                      height={rowH - 16}
                      rx={2}
                      fill={colorVar(negative ? "clay" : color)}
                      opacity={0.9}
                      className="kc-anim-grow"
                      style={{ animationDelay: `${index * 35}ms` }}
                    />
                    <text
                      x={width - 6}
                      y={y + rowH / 2 + 3.5}
                      textAnchor="end"
                      className="kc-axis"
                      style={{ fill: "var(--kc-strong)", fontSize: compact ? "10px" : "11px" }}
                    >
                      {formatValue(row.value)}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        )}
      </div>
    </ChartShell>
  );
}

/* ---------------- WaterfallChart ---------------- */

export function WaterfallChart({
  items,
  title,
  subtitle,
  footnote,
  name = "kardon-waterfall",
  formatValue = defaultFormat,
  unit = "",
  animateKey = "",
}: {
  items: Array<{ id: string; label: string; value: number; total?: boolean; color?: ChartColor }>;
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
  formatValue?: (value: number) => string;
  unit?: string;
  animateKey?: string | number;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(700);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const compact = width < 540;
  const labelW = compact ? 112 : 190;
  const valueW = compact ? 78 : 110;
  const rowH = compact ? 34 : 36;
  const top = 16;
  const height = Math.max(60, top + items.length * rowH + 8);
  const plotW = Math.max(30, width - labelW - valueW - 18);
  let running = 0;
  const computed = items.map((item) => {
    if (item.total) {
      const start = 0;
      const end = item.value;
      running = end;
      return { ...item, start, end };
    }
    const start = running;
    const end = running + item.value;
    running = end;
    return { ...item, start, end };
  });
  const maxValue = Math.max(1e-9, ...computed.map((item) => Math.max(item.start, item.end)));
  const xScale = (value: number) => labelW + (value / maxValue) * plotW;
  const csv: CsvRows = [["label", "value", "cumulative"], ...computed.map((item) => [item.label, item.value, item.end])];

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {items.length === 0 ? (
          <div className="kc-empty">Нет данных для графика</div>
        ) : (
          <div className="kc-plot-wrap" style={{ height }}>
            <svg
              ref={svgRef}
              className="kc-svg"
              width={width}
              height={height}
              viewBox={`0 0 ${width} ${height}`}
              role="img"
              aria-label={title || "Формирование стоимости"}
            >
              <style>{SVG_CSS}</style>
              <rect className="kc-bg" width={width} height={height} />
              {unit ? <text x={4} y={11} className="kc-axis-title">{unit}</text> : null}
              {computed.map((item, index) => {
                const y = top + index * rowH;
                const left = Math.min(xScale(item.start), xScale(item.end));
                const barWidth = Math.max(2, Math.abs(xScale(item.end) - xScale(item.start)));
                const color = item.total ? "pollen" : chartColor(item.color, index);
                const previous = index > 0 ? computed[index - 1] : null;
                return (
                  <g key={`${animateKey}-${item.id}`}>
                    <title>{`${item.label}: ${formatValue(item.value)}${unit ? ` ${unit}` : ""}`}</title>
                    {previous && !item.total ? (
                      <line
                        x1={xScale(previous.end)}
                        x2={xScale(previous.end)}
                        y1={top + (index - 1) * rowH + rowH - 7}
                        y2={y + 8}
                        className="kc-zero"
                        strokeDasharray="2 3"
                      />
                    ) : null}
                    <text x={labelW - 10} y={y + rowH / 2 + 3.5} textAnchor="end" className="kc-axis" style={{ fill: "var(--kc-strong)", fontSize: compact ? "10px" : "11px" }}>
                      {truncate(item.label, compact ? 17 : 30)}
                    </text>
                    <rect x={labelW} y={y + 8} width={plotW} height={rowH - 16} rx={2} fill="var(--kc-grid)" />
                    <rect
                      x={left}
                      y={y + 8}
                      width={barWidth}
                      height={rowH - 16}
                      rx={2}
                      fill={colorVar(color)}
                      opacity={item.total ? 0.95 : 0.86}
                      className="kc-anim-grow"
                      style={{ animationDelay: `${index * 40}ms` }}
                    />
                    <text x={width - 6} y={y + rowH / 2 + 3.5} textAnchor="end" className="kc-axis" style={{ fill: "var(--kc-strong)", fontSize: compact ? "10px" : "11px" }}>
                      {formatValue(item.value)}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
        )}
      </div>
    </ChartShell>
  );
}

/* ---------------- HeatmapChart ---------------- */

function mixColor(a: [number, number, number], b: [number, number, number], t: number): string {
  const clamped = Math.max(0, Math.min(1, t));
  const r = Math.round(a[0] + (b[0] - a[0]) * clamped);
  const g = Math.round(a[1] + (b[1] - a[1]) * clamped);
  const bl = Math.round(a[2] + (b[2] - a[2]) * clamped);
  return `rgb(${r},${g},${bl})`;
}

function rampSequential(t: number): string {
  if (t <= 0.5) return mixColor([21, 32, 27], [73, 115, 95], t / 0.5);
  return mixColor([73, 115, 95], [227, 178, 90], (t - 0.5) / 0.5);
}

function rampDiverging(value: number): string {
  if (value < 0) return mixColor([48, 55, 51], [208, 103, 74], Math.min(1, -value));
  return mixColor([48, 55, 51], [106, 160, 165], Math.min(1, value));
}

function textColorFor(rgb: string): string {
  const match = rgb.match(/\d+/g);
  if (!match) return "#ebe5d9";
  const [r, g, b] = match.map(Number);
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return luminance > 150 ? "#171a17" : "#f2eee5";
}

export function HeatmapChart({
  xLabels,
  yLabels,
  matrix,
  cellNotes,
  xTitle,
  yTitle,
  domain,
  colorMode = "sequential",
  formatValue = defaultFormat,
  showValues = true,
  onCellClick,
  title,
  subtitle,
  footnote,
  name = "kardon-heatmap",
  animateKey = "",
  height: fixedHeight,
  labelEvery = 1,
}: {
  xLabels: string[];
  yLabels: string[];
  matrix: Array<Array<number | null>>;
  cellNotes?: Array<Array<string | null>>;
  xTitle?: string;
  yTitle?: string;
  domain?: [number, number];
  colorMode?: "sequential" | "diverging";
  formatValue?: (value: number) => string;
  showValues?: boolean;
  onCellClick?: (row: number, col: number) => void;
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
  animateKey?: string | number;
  height?: number;
  labelEvery?: number;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(700);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<{ row: number; col: number; px: number; py: number } | null>(null);
  const compact = width < 480;
  const rows = yLabels.length;
  const cols = xLabels.length;
  const values = matrix.flat().filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  const computedDomain: [number, number] =
    domain ??
    (colorMode === "diverging"
      ? [-1, 1]
      : values.length
        ? [Math.min(...values), Math.max(...values)]
        : [0, 1]);
  const [vMin, vMax] = computedDomain;
  const span = vMax - vMin || 1;
  const maxYLabel = compact ? 16 : 22;
  const labelW = Math.min(compact ? 108 : 178, Math.max(...yLabels.map((label) => Math.min(label.length, maxYLabel)), 6) * (compact ? 5.2 : 5.7) + 10);
  const padLeft = labelW + 10;
  const padRight = 10;
  const padTop = 22;
  const padBottom = 38;
  const usableW = Math.max(60, width - padLeft - padRight);
  const cellW = Math.min(colorMode === "diverging" ? 58 : 64, usableW / Math.max(1, cols));
  const cellH = colorMode === "diverging" ? Math.min(cellW, compact ? 26 : 34) : Math.max(15, Math.min(compact ? 20 : 26, 360 / Math.max(1, rows)));
  const gridH = cellH * rows;
  const height = fixedHeight ?? Math.max(110, padTop + gridH + padBottom);
  const hasNotes = Boolean(cellNotes);
  const csv: CsvRows = [
    ["", ...xLabels],
    ...yLabels.map((label, row) => [label, ...xLabels.map((_, col) => matrix[row]?.[col] ?? "")]),
  ];
  const onMove = (event: React.PointerEvent<SVGSVGElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;
    const col = Math.floor((px - padLeft) / cellW);
    const row = Math.floor((py - padTop) / cellH);
    if (col < 0 || col >= cols || row < 0 || row >= rows) {
      setHover(null);
      return;
    }
    setHover({ row, col, px, py });
  };
  const hoverValue = hover ? matrix[hover.row]?.[hover.col] : null;
  const step = Math.max(1, labelEvery, cellW < 20 ? 2 : 1);

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {(xTitle || yTitle) ? (
          <div className="kc-axis-caption">
            {yTitle ? <span>Вертикальная ось: {yTitle}</span> : null}
            {xTitle ? <span>Горизонтальная ось: {xTitle}</span> : null}
          </div>
        ) : null}
        {rows === 0 || cols === 0 || values.length === 0 ? (
          <div className="kc-empty">Нет данных для графика</div>
        ) : (
          <>
            <div className="kc-plot-wrap" style={{ height }}>
              <svg
                ref={svgRef}
                className="kc-svg"
                width={width}
                height={height}
                viewBox={`0 0 ${width} ${height}`}
                role="img"
                aria-label={title || "Тепловая карта"}
                onPointerMove={onMove}
                onPointerLeave={() => setHover(null)}
                onClick={() => {
                  if (hover && onCellClick) onCellClick(hover.row, hover.col);
                }}
                style={{ cursor: onCellClick ? "pointer" : "default" }}
              >
                <style>{SVG_CSS}</style>
                <rect className="kc-bg" width={width} height={height} />
                {(xTitle || yTitle) ? (
                  <text x={4} y={12} className="kc-axis-title kc-export-only">
                    {[yTitle ? `Y: ${yTitle}` : "", xTitle ? `X: ${xTitle}` : ""].filter(Boolean).join(" · ")}
                  </text>
                ) : null}
                {yLabels.map((label, row) =>
                  padTop + row * cellH + cellH / 2 + 3.5 > height - padBottom + 4 ? null : (
                    <text
                      key={`y-${row}`}
                      x={padLeft - 8}
                      y={padTop + row * cellH + cellH / 2 + 3.5}
                      textAnchor="end"
                      className="kc-axis"
                      style={{ fontSize: compact ? "9px" : "10px" }}
                    >
                      {truncate(label, maxYLabel)}
                    </text>
                  ),
                )}
                {xLabels.map((label, col) => {
                  if (col % step !== 0 && cols > 10) return null;
                  return (
                    <text
                      key={`x-${col}`}
                      x={padLeft + col * cellW + cellW / 2}
                      y={padTop + gridH + 15}
                      textAnchor="middle"
                      className="kc-axis"
                      style={{ fontSize: compact ? "9px" : "10px" }}
                    >
                      {truncate(label, compact ? 8 : 12)}
                    </text>
                  );
                })}
                {yLabels.map((_, row) =>
                  xLabels.map((_, col) => {
                    const value = matrix[row]?.[col];
                    if (value == null || !Number.isFinite(value)) {
                      return (
                        <rect
                          key={`${row}-${col}`}
                          x={padLeft + col * cellW + 1}
                          y={padTop + row * cellH + 1}
                          width={Math.max(1, cellW - 2)}
                          height={Math.max(1, cellH - 2)}
                          fill="var(--kc-grid)"
                          rx={2}
                        />
                      );
                    }
                    const t = (value - vMin) / span;
                    const fill = colorMode === "diverging" ? rampDiverging(value) : rampSequential(Math.max(0, Math.min(1, t)));
                    const showLabel = showValues && cellW >= 24 && cellH >= 15;
                    return (
                      <g key={`${animateKey}-${row}-${col}`}>
                        <rect
                          x={padLeft + col * cellW + 1}
                          y={padTop + row * cellH + 1}
                          width={Math.max(1, cellW - 2)}
                          height={Math.max(1, cellH - 2)}
                          rx={2}
                          fill={fill}
                          className="kc-cell kc-anim-fade"
                          style={{
                            animationDelay: `${Math.min(260, (row + col) * 10)}ms`,
                            opacity: hover && (hover.row !== row || hover.col !== col) ? 0.72 : 1,
                          }}
                        />
                        {showLabel ? (
                          <text
                            x={padLeft + col * cellW + cellW / 2}
                            y={padTop + row * cellH + cellH / 2 + 3.3}
                            textAnchor="middle"
                            className="kc-axis"
                            style={{ fill: textColorFor(fill), fontSize: cellW < 34 ? "8px" : "9.5px", pointerEvents: "none" }}
                          >
                            {formatValue(value)}
                          </text>
                        ) : null}
                      </g>
                    );
                  }),
                )}
              </svg>
              {hover && hoverValue != null ? (
                <div className="kc-tooltip" style={tooltipStyle(hover.px, hover.py, width)} role="status">
                  <b>{yLabels[hover.row]} × {xLabels[hover.col]}</b>
                  <span className="kc-tip-row">
                    <span>{formatValue(hoverValue)}</span>
                  </span>
                  {hasNotes && cellNotes?.[hover.row]?.[hover.col] ? <em>{cellNotes[hover.row][hover.col]}</em> : null}
                </div>
              ) : null}
            </div>
            <div className="kc-heat-legend" aria-hidden="true">
              <span>{formatValue(Math.min(...values))}</span>
              <i style={{ background: colorMode === "diverging" ? "linear-gradient(90deg, rgb(208,103,74), rgb(48,55,51), rgb(106,160,165))" : "linear-gradient(90deg, rgb(21,32,27), rgb(73,115,95), rgb(227,178,90))" }} />
              <span>{formatValue(Math.max(...values))}</span>
            </div>
          </>
        )}
      </div>
    </ChartShell>
  );
}

/* ---------------- DistributionChart ---------------- */

type GroupDistribution = {
  id: string;
  name: string;
  color?: ChartColor;
  values: number[];
  labels?: string[];
  ci?: [number, number] | null;
};

function quantile(sorted: number[], q: number): number {
  if (sorted.length === 0) return 0;
  if (sorted.length === 1) return sorted[0];
  const position = (sorted.length - 1) * q;
  const lower = Math.floor(position);
  const upper = Math.ceil(position);
  if (lower === upper) return sorted[lower];
  return sorted[lower] + (sorted[upper] - sorted[lower]) * (position - lower);
}

function jitter(index: number, salt: number): number {
  const raw = Math.sin((index + 1) * 12.9898 + salt * 78.233) * 43758.5453;
  return (raw - Math.floor(raw)) * 2 - 1;
}

export function DistributionChart({
  groups,
  title,
  subtitle,
  footnote,
  name = "kardon-distribution",
  unit = "",
  formatY = defaultFormat,
  height = 300,
  animateKey = "",
  onSelectGroup,
}: {
  groups: GroupDistribution[];
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
  unit?: string;
  formatY?: (value: number) => string;
  height?: number;
  animateKey?: string | number;
  onSelectGroup?: (id: string) => void;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(720);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hoverGroup, setHoverGroup] = useState<string | null>(null);
  const compact = width < 540;
  const prepared = groups
    .map((group, index) => {
      const sorted = [...group.values].filter(Number.isFinite).sort((a, b) => a - b);
      return { ...group, sorted, color: chartColor(group.color, index) };
    })
    .filter((group) => group.sorted.length > 0);
  const allValues = prepared.flatMap((group) => group.sorted);
  const ticks = niceTicks(Math.min(...allValues), Math.max(...allValues), compact ? 4 : 5);
  const yMin = ticks[0];
  const yMax = ticks[ticks.length - 1];
  const pad = { left: compact ? 44 : 56, right: 14, top: 22, bottom: compact ? 48 : 40 };
  const plotW = Math.max(40, width - pad.left - pad.right);
  const plotH = Math.max(40, height - pad.top - pad.bottom);
  const band = plotW / Math.max(1, prepared.length);
  const yScale = (value: number) => pad.top + (1 - (value - yMin) / (yMax - yMin || 1)) * plotH;
  const csv: CsvRows = [
    ["group", "plant", "value"],
    ...prepared.flatMap((group) =>
      group.sorted.map((value, index) => [group.name, group.labels?.[index] ?? "", value]),
    ),
  ];

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {prepared.length === 0 ? (
          <div className="kc-empty">Нет значений для распределения</div>
        ) : (
          <>
            <div className="kc-plot-wrap" style={{ height }}>
              <svg
                ref={svgRef}
                className="kc-svg"
                width={width}
                height={height}
                viewBox={`0 0 ${width} ${height}`}
                role="img"
                aria-label={title || "Распределение значений по группам"}
              >
                <style>{SVG_CSS}</style>
                <rect className="kc-bg" width={width} height={height} />
                {unit ? <text x={pad.left} y={12} className="kc-axis-title">{unit}</text> : null}
                {ticks.map((tick) => (
                  <g key={tick}>
                    <line x1={pad.left} x2={width - pad.right} y1={yScale(tick)} y2={yScale(tick)} className="kc-grid" />
                    <text x={pad.left - 7} y={yScale(tick) + 3.5} textAnchor="end" className="kc-axis">{formatY(tick)}</text>
                  </g>
                ))}
                <line x1={pad.left} x2={width - pad.right} y1={height - pad.bottom} y2={height - pad.bottom} className="kc-axis-line" />
                {prepared.map((group, groupIndex) => {
                  const center = pad.left + groupIndex * band + band / 2;
                  const n = group.sorted.length;
                  const q1 = quantile(group.sorted, 0.25);
                  const median = quantile(group.sorted, 0.5);
                  const q3 = quantile(group.sorted, 0.75);
                  const min = group.sorted[0];
                  const max = group.sorted[n - 1];
                  const mean = group.sorted.reduce((sum, value) => sum + value, 0) / n;
                  const boxW = Math.min(46, Math.max(14, band * 0.34));
                  const halfViolin = Math.min(band * 0.42, 52);
                  let violinPath = "";
                  if (n >= 8) {
                    const variance = group.sorted.reduce((sum, value) => sum + (value - mean) ** 2, 0) / Math.max(1, n - 1);
                    const sd = Math.sqrt(variance);
                    const bandwidth = Math.max(1e-6, 1.06 * sd * n ** -0.2);
                    const steps = 32;
                    const density = Array.from({ length: steps + 1 }, (_, step) => {
                      const yValue = min + ((max - min) * step) / steps;
                      const sum = group.sorted.reduce((acc, value) => acc + Math.exp(-0.5 * ((yValue - value) / bandwidth) ** 2), 0);
                      return sum / (n * bandwidth * Math.sqrt(2 * Math.PI));
                    });
                    const peak = Math.max(...density, 1e-9);
                    const right = density.map((value, step) => {
                      const yValue = min + ((max - min) * step) / steps;
                      return `${step === 0 ? "M" : "L"}${(center + (value / peak) * halfViolin).toFixed(1)},${yScale(yValue).toFixed(1)}`;
                    });
                    const left = [...density].reverse().map((value, reverseIndex) => {
                      const step = steps - reverseIndex;
                      const yValue = min + ((max - min) * step) / steps;
                      return `L${(center - (value / peak) * halfViolin).toFixed(1)},${yScale(yValue).toFixed(1)}`;
                    });
                    violinPath = `${right.join(" ")} ${left.join(" ")} Z`;
                  }
                  const ci = group.ci;
                  const active = hoverGroup == null || hoverGroup === group.id;
                  return (
                    <g
                      key={`${animateKey}-${group.id}`}
                      opacity={active ? 1 : 0.5}
                      onMouseEnter={() => setHoverGroup(group.id)}
                      onMouseLeave={() => setHoverGroup(null)}
                      onClick={() => onSelectGroup?.(group.id)}
                      style={{ cursor: onSelectGroup ? "pointer" : "default" }}
                    >
                      {violinPath ? <path d={violinPath} fill={colorVar(group.color)} opacity={0.16} /> : null}
                      <line x1={center} x2={center} y1={yScale(max)} y2={yScale(min)} stroke={colorVar(group.color)} strokeWidth={1.2} opacity={0.7} />
                      <line x1={center - boxW * 0.25} x2={center + boxW * 0.25} y1={yScale(max)} y2={yScale(max)} stroke={colorVar(group.color)} strokeWidth={1.2} />
                      <line x1={center - boxW * 0.25} x2={center + boxW * 0.25} y1={yScale(min)} y2={yScale(min)} stroke={colorVar(group.color)} strokeWidth={1.2} />
                      <rect
                        x={center - boxW / 2}
                        y={yScale(q3)}
                        width={boxW}
                        height={Math.max(2, yScale(q1) - yScale(q3))}
                        fill={colorVar(group.color)}
                        fillOpacity={0.24}
                        stroke={colorVar(group.color)}
                        strokeWidth={1.3}
                        rx={2}
                      />
                      <line x1={center - boxW / 2} x2={center + boxW / 2} y1={yScale(median)} y2={yScale(median)} stroke="var(--kc-strong)" strokeWidth={1.8} />
                      {ci && Number.isFinite(ci[0]) && Number.isFinite(ci[1]) ? (
                        <line x1={center} x2={center} y1={yScale(ci[1])} y2={yScale(ci[0])} stroke="var(--kc-strong)" strokeWidth={1.4} opacity={0.8} />
                      ) : null}
                      <rect
                        x={center - 3.5}
                        y={yScale(mean) - 3.5}
                        width={7}
                        height={7}
                        transform={`rotate(45 ${center} ${yScale(mean)})`}
                        fill="var(--kc-strong)"
                      >
                        <title>{`${group.name}: среднее ${formatY(mean)}${unit ? ` ${unit}` : ""}, n=${n}`}</title>
                      </rect>
                      {group.sorted.map((value, pointIndex) => {
                        const offset = jitter(pointIndex, groupIndex + 1) * Math.min(band * 0.26, 26);
                        return (
                          <circle
                            key={`${value}-${pointIndex}`}
                            cx={center + offset}
                            cy={yScale(value)}
                            r={compact ? 2.2 : 2.7}
                            fill={colorVar(group.color)}
                            opacity={0.76}
                            stroke="var(--kc-bg)"
                            strokeWidth={0.8}
                          >
                            <title>{`${group.labels?.[pointIndex] || group.name}: ${formatY(value)}${unit ? ` ${unit}` : ""}`}</title>
                          </circle>
                        );
                      })}
                      <text x={center} y={height - pad.bottom + 15} textAnchor="middle" className="kc-axis" style={{ fill: "var(--kc-strong)", fontSize: compact ? "9.5px" : "10.5px" }}>
                        {truncate(group.name, compact ? 10 : 18)}
                      </text>
                      <text x={center} y={height - pad.bottom + 28} textAnchor="middle" className="kc-axis" style={{ fontSize: "9px" }}>
                        n={n}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>
            <div className="kc-stats-row">
              {prepared.map((group) => {
                const n = group.sorted.length;
                const mean = group.sorted.reduce((sum, value) => sum + value, 0) / n;
                const sd = Math.sqrt(group.sorted.reduce((sum, value) => sum + (value - mean) ** 2, 0) / Math.max(1, n - 1));
                return (
                  <button
                    key={group.id}
                    type="button"
                    className={`kc-stat-chip${hoverGroup === group.id ? " is-active" : ""}`}
                    onMouseEnter={() => setHoverGroup(group.id)}
                    onMouseLeave={() => setHoverGroup(null)}
                    onClick={() => onSelectGroup?.(group.id)}
                  >
                    <i style={{ background: colorVar(group.color) }} />
                    <span>{group.name}</span>
                    <b>{formatY(mean)} ± {formatY(sd)}</b>
                    <em>n={n}{n < 3 ? " · мало данных" : ""}</em>
                  </button>
                );
              })}
            </div>
          </>
        )}
      </div>
    </ChartShell>
  );
}

/* ---------------- ForestPlot ---------------- */

export function ForestPlot({
  rows,
  title,
  subtitle,
  footnote,
  name = "kardon-forest",
  formatX = defaultFormat,
  unit = "",
}: {
  rows: Array<{
    id: string;
    label: string;
    estimate: number | null;
    low: number | null;
    high: number | null;
    available: boolean;
    note?: string;
  }>;
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
  formatX?: (value: number) => string;
  unit?: string;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(700);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const compact = width < 560;
  const available = rows.filter((row) => row.available && row.estimate != null && row.low != null && row.high != null);
  const values = available.flatMap((row) => [row.low as number, row.high as number, row.estimate as number, 0]);
  const minValue = values.length ? Math.min(...values) : -1;
  const maxValue = values.length ? Math.max(...values) : 1;
  const ticks = niceTicks(minValue, maxValue, compact ? 4 : 5);
  const xMin = Math.min(minValue, ticks[0]);
  const xMax = Math.max(maxValue, ticks[ticks.length - 1]);
  const labelW = compact ? 132 : 230;
  const pad = { left: labelW + 8, right: 16, top: 18, bottom: 32 };
  const plotW = Math.max(40, width - pad.left - pad.right);
  const rowH = compact ? 30 : 32;
  const height = Math.max(70, pad.top + rows.length * rowH + pad.bottom);
  const xScale = (value: number) => pad.left + ((value - xMin) / (xMax - xMin || 1)) * plotW;
  const csv: CsvRows = [
    ["label", "estimate", "low", "high", "available", "note"],
    ...rows.map((row) => [row.label, row.estimate ?? "", row.low ?? "", row.high ?? "", row.available ? "yes" : "no", row.note ?? ""]),
  ];

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {rows.length === 0 ? (
          <div className="kc-empty">Нет сравнений для графика</div>
        ) : (
          <div className="kc-plot-wrap" style={{ height }}>
            <svg
              ref={svgRef}
              className="kc-svg"
              width={width}
              height={height}
              viewBox={`0 0 ${width} ${height}`}
              role="img"
              aria-label={title || "Размер эффекта и 95% интервал"}
            >
              <style>{SVG_CSS}</style>
              <rect className="kc-bg" width={width} height={height} />
              {unit ? <text x={4} y={11} className="kc-axis-title">{unit}</text> : null}
              {ticks.map((tick) => (
                <g key={tick}>
                  <line x1={xScale(tick)} x2={xScale(tick)} y1={pad.top - 2} y2={height - pad.bottom} className="kc-grid" />
                  <text x={xScale(tick)} y={height - pad.bottom + 15} textAnchor="middle" className="kc-axis">{formatX(tick)}</text>
                </g>
              ))}
              {xMin <= 0 && xMax >= 0 ? <line x1={xScale(0)} x2={xScale(0)} y1={pad.top - 2} y2={height - pad.bottom} className="kc-zero" /> : null}
              {rows.map((row, index) => {
                const y = pad.top + index * rowH + rowH / 2;
                const ok = row.available && row.estimate != null && row.low != null && row.high != null;
                const crossesZero = ok && (row.low as number) <= 0 && (row.high as number) >= 0;
                return (
                  <g key={row.id} opacity={hover == null || hover === index ? 1 : 0.55} onMouseEnter={() => setHover(index)} onMouseLeave={() => setHover(null)}>
                    <title>{`${row.label}: ${ok ? `${formatX(row.estimate as number)} [${formatX(row.low as number)}; ${formatX(row.high as number)}]${unit ? ` ${unit}` : ""}` : row.note || "нет данных"}`}</title>
                    <text x={labelW} y={y + 3.5} textAnchor="end" className="kc-axis" style={{ fill: "var(--kc-strong)", fontSize: compact ? "9.5px" : "10.5px" }}>
                      {truncate(row.label, compact ? 23 : 38)}
                    </text>
                    {ok ? (
                      <>
                        <line
                          x1={xScale(row.low as number)}
                          x2={xScale(row.high as number)}
                          y1={y}
                          y2={y}
                          stroke={colorVar(crossesZero ? "steel" : "pollen")}
                          strokeWidth={1.8}
                        />
                        <circle
                          cx={xScale(row.estimate as number)}
                          cy={y}
                          r={4.2}
                          fill={colorVar(crossesZero ? "steel" : "pollen")}
                          className="kc-dot"
                        />
                      </>
                    ) : (
                      <text x={pad.left + 4} y={y + 3.5} className="kc-axis">{row.note || "мало данных"}</text>
                    )}
                  </g>
                );
              })}
            </svg>
          </div>
        )}
      </div>
    </ChartShell>
  );
}

/* ---------------- ScatterChart (2D) ---------------- */

export function ScatterChart({
  points,
  xLabel,
  yLabel,
  title,
  subtitle,
  footnote,
  name = "kardon-scatter",
  formatX = defaultFormat,
  formatY = defaultFormat,
  height = 300,
  groups,
}: {
  points: Array<{ x: number; y: number; group: string; label?: string }>;
  xLabel: string;
  yLabel: string;
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
  formatX?: (value: number) => string;
  formatY?: (value: number) => string;
  height?: number;
  groups?: Array<{ id: string; name: string; color?: ChartColor }>;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(700);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<{ point: (typeof points)[number]; px: number; py: number } | null>(null);
  const compact = width < 540;
  const groupIds = groups ? groups.map((group) => group.id) : Array.from(new Set(points.map((point) => point.group)));
  const groupMeta = groupIds.map((id, index) => {
    const meta = groups?.find((group) => group.id === id);
    return { id, name: meta?.name || id || "—", color: chartColor(meta?.color, index) };
  });
  const colorFor = (groupId: string) => colorVar(groupMeta.find((group) => group.id === groupId)?.color ?? chartColor(undefined, groupIds.indexOf(groupId)));
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const xTicks = niceTicks(Math.min(...xs), Math.max(...xs), compact ? 4 : 5);
  const yTicks = niceTicks(Math.min(...ys), Math.max(...ys), compact ? 4 : 5);
  const xMin = xTicks[0];
  const xMax = xTicks[xTicks.length - 1];
  const yMin = yTicks[0];
  const yMax = yTicks[yTicks.length - 1];
  const pad = { left: compact ? 44 : 54, right: 14, top: 22, bottom: 36 };
  const plotW = Math.max(40, width - pad.left - pad.right);
  const plotH = Math.max(40, height - pad.top - pad.bottom);
  const xScale = (value: number) => pad.left + ((value - xMin) / (xMax - xMin || 1)) * plotW;
  const yScale = (value: number) => pad.top + (1 - (value - yMin) / (yMax - yMin || 1)) * plotH;
  const csv: CsvRows = [["x", "y", "group", "label"], ...points.map((point) => [point.x, point.y, point.group, point.label ?? ""])];

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {points.length === 0 ? (
          <div className="kc-empty">Нет точек для графика</div>
        ) : (
          <>
            <div className="kc-legend">
              {groupMeta.map((group) => (
                <span key={group.id}>
                  <i style={{ background: colorVar(group.color) }} />
                  {group.name}
                </span>
              ))}
            </div>
            <div className="kc-plot-wrap" style={{ height }}>
              <svg ref={svgRef} className="kc-svg" width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={title || "Диаграмма рассеяния"} onPointerLeave={() => setHover(null)}>
                <style>{SVG_CSS}</style>
                <rect className="kc-bg" width={width} height={height} />
                <text x={pad.left} y={12} className="kc-axis-title">{yLabel}</text>
                <text x={width - pad.right} y={height - 4} textAnchor="end" className="kc-axis-title">{xLabel}</text>
                {xTicks.map((tick) => (
                  <g key={`x-${tick}`}>
                    <line x1={xScale(tick)} x2={xScale(tick)} y1={pad.top} y2={height - pad.bottom} className="kc-grid" />
                    <text x={xScale(tick)} y={height - pad.bottom + 15} textAnchor="middle" className="kc-axis">{formatX(tick)}</text>
                  </g>
                ))}
                {yTicks.map((tick) => (
                  <g key={`y-${tick}`}>
                    <line x1={pad.left} x2={width - pad.right} y1={yScale(tick)} y2={yScale(tick)} className="kc-grid" />
                    <text x={pad.left - 7} y={yScale(tick) + 3.5} textAnchor="end" className="kc-axis">{formatY(tick)}</text>
                  </g>
                ))}
                {xMin <= 0 && xMax >= 0 ? <line x1={xScale(0)} x2={xScale(0)} y1={pad.top} y2={height - pad.bottom} className="kc-zero" /> : null}
                {yMin <= 0 && yMax >= 0 ? <line x1={pad.left} x2={width - pad.right} y1={yScale(0)} y2={yScale(0)} className="kc-zero" /> : null}
                {points.map((point, index) => (
                  <circle
                    key={`${point.group}-${point.label || index}-${index}`}
                    cx={xScale(point.x)}
                    cy={yScale(point.y)}
                    r={compact ? 3.4 : 4}
                    fill={colorFor(point.group)}
                    fillOpacity={0.82}
                    stroke="var(--kc-bg)"
                    strokeWidth={1}
                    onPointerEnter={(event) => {
                      const rect = event.currentTarget.ownerSVGElement?.getBoundingClientRect();
                      if (!rect) return;
                      setHover({ point, px: event.clientX - rect.left, py: event.clientY - rect.top });
                    }}
                  >
                    <title>{`${point.label || point.group}: (${formatX(point.x)}, ${formatY(point.y)})`}</title>
                  </circle>
                ))}
              </svg>
              {hover ? (
                <div className="kc-tooltip" style={tooltipStyle(hover.px, hover.py, width)} role="status">
                  <b>{hover.point.label || groupMeta.find((group) => group.id === hover.point.group)?.name}</b>
                  <span className="kc-tip-row">
                    <span>{xLabel}</span>
                    <strong>{formatX(hover.point.x)}</strong>
                  </span>
                  <span className="kc-tip-row">
                    <span>{yLabel}</span>
                    <strong>{formatY(hover.point.y)}</strong>
                  </span>
                </div>
              ) : null}
            </div>
          </>
        )}
      </div>
    </ChartShell>
  );
}

/* ---------------- ReliabilityChart ---------------- */

export function ReliabilityChart({
  bins,
  title,
  subtitle,
  footnote,
  name = "kardon-reliability",
}: {
  bins: Array<{ low: number; high: number; count: number; accuracy: number | null; confidence: number | null; gap?: number | null }>;
  title?: string;
  subtitle?: string;
  footnote?: string;
  name?: string;
}) {
  const [containerRef, width] = useWidth<HTMLDivElement>(620);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const compact = width < 500;
  const height = 270;
  const pad = { left: compact ? 42 : 50, right: 16, top: 24, bottom: 38 };
  const plotW = Math.max(40, width - pad.left - pad.right);
  const plotH = Math.max(40, height - pad.top - pad.bottom);
  const xScale = (value: number) => pad.left + value * plotW;
  const yScale = (value: number) => pad.top + (1 - value) * plotH;
  const active = bins.filter((bin) => bin.count > 0 && bin.accuracy != null);
  const maxCount = Math.max(1, ...bins.map((bin) => bin.count));
  const linePath = active
    .map((bin, index) => {
      const center = ((bin.confidence ?? (bin.low + bin.high) / 2) || 0);
      const x = xScale(center);
      const y = yScale(bin.accuracy as number);
      return `${index === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const csv: CsvRows = [
    ["low", "high", "count", "mean_confidence", "accuracy", "gap"],
    ...bins.map((bin) => [bin.low, bin.high, bin.count, bin.confidence ?? "", bin.accuracy ?? "", bin.gap ?? ""]),
  ];

  return (
    <ChartShell title={title} subtitle={subtitle} footnote={footnote} name={name} csv={csv} svgRef={svgRef}>
      <div className="kc-canvas-wrap" ref={containerRef}>
        {active.length === 0 ? (
          <div className="kc-empty">Нет данных надёжности</div>
        ) : (
          <div className="kc-plot-wrap" style={{ height }}>
            <svg ref={svgRef} className="kc-svg" width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Диаграмма надёжности калибровки">
              <style>{SVG_CSS}</style>
              <rect className="kc-bg" width={width} height={height} />
              <text x={pad.left} y={12} className="kc-axis-title">Наблюдаемая точность</text>
              <text x={width - pad.right} y={height - 4} textAnchor="end" className="kc-axis-title">Уверенность модели</text>
              {[0, 0.25, 0.5, 0.75, 1].map((tick) => (
                <g key={tick}>
                  <line x1={pad.left} x2={width - pad.right} y1={yScale(tick)} y2={yScale(tick)} className="kc-grid" />
                  <line x1={xScale(tick)} x2={xScale(tick)} y1={pad.top} y2={height - pad.bottom} className="kc-grid" />
                  <text x={pad.left - 7} y={yScale(tick) + 3.5} textAnchor="end" className="kc-axis">{Math.round(tick * 100)}%</text>
                  <text x={xScale(tick)} y={height - pad.bottom + 15} textAnchor="middle" className="kc-axis">{Math.round(tick * 100)}%</text>
                </g>
              ))}
              {bins.map((bin, index) => {
                const countHeight = (bin.count / maxCount) * plotH * 0.35;
                return (
                  <rect
                    key={`bar-${index}`}
                    x={xScale(bin.low) + 1}
                    y={height - pad.bottom - countHeight}
                    width={Math.max(1, xScale(bin.high) - xScale(bin.low) - 2)}
                    height={countHeight}
                    fill="var(--kc-grid)"
                    rx={1}
                  />
                );
              })}
              <line x1={xScale(0)} y1={yScale(0)} x2={xScale(1)} y2={yScale(1)} className="kc-zero" strokeDasharray="4 5" />
              <path d={linePath} className="kc-line kc-line-draw" pathLength={1} style={{ stroke: "var(--kc-pollen)" }} />
              {active.map((bin, index) => {
                const center = bin.confidence ?? (bin.low + bin.high) / 2;
                return (
                  <circle
                    key={`${bin.low}-${bin.high}`}
                    cx={xScale(center)}
                    cy={yScale(bin.accuracy as number)}
                    r={hover === index ? 5 : 3.6}
                    className="kc-dot"
                    fill="var(--kc-pollen)"
                    onMouseEnter={() => setHover(index)}
                    onMouseLeave={() => setHover(null)}
                  >
                    <title>{`Уверенность ${Math.round((bin.confidence ?? center) * 100)}% · точность ${Math.round((bin.accuracy as number) * 100)}% · n=${bin.count}`}</title>
                  </circle>
                );
              })}
              <g transform={`translate(${width - pad.right - 108}, ${pad.top + 4})`}>
                <line x1={0} x2={16} y1={0} y2={0} className="kc-zero" strokeDasharray="4 4" />
                <text x={20} y={3.5} className="kc-axis">идеальная калибровка</text>
              </g>
            </svg>
          </div>
        )}
      </div>
    </ChartShell>
  );
}
