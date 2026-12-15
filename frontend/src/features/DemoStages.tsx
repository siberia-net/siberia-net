import { useEffect, useMemo, useState } from "react";
import { HBarChart } from "../charts/core";
import { CompareSlider } from "../components/CompareSlider";
import { friendlyError } from "../lib/format";
import {
  demoBackend,
  demoBackendUrl,
  demoMaterialUrl,
  runDemoInference,
  type DemoCatalog,
  type DemoMaterial,
  type DemoScenario,
  type DemoSummary,
} from "../lib/demoApi";
import { Icon, LoadingBlock, Notice, Spinner } from "./shared";

type StageProps = {
  scenario: DemoScenario;
  catalog: DemoCatalog;
  summary: DemoSummary;
  initialMaterial?: string;
};

type DemoAnalysis = {
  analysis_id: string;
  category: string;
  confidence: number | null;
  width: number;
  height: number;
  detections: Array<{ class_name: string; confidence: number; x1: number; y1: number; x2: number; y2: number }>;
  components?: Record<string, Record<string, unknown> | null>;
  vegetation?: Record<string, unknown>;
  warnings?: string[];
  limitations?: string[];
  image_url?: string;
  annotation_url?: string | null;
  mask_url?: string | null;
  quality?: Record<string, unknown>;
  source_id?: string;
};

const OBJECT_CLASS_RU: Record<string, string> = {
  person: "человек",
  car: "автомобиль",
  truck: "грузовик",
  bus: "автобус",
  motorcycle: "мотоцикл",
  bicycle: "велосипед",
};

const CATEGORY_RU: Record<string, string> = {
  fire_and_smoke: "Признаки огня и дыма",
  fire: "Признаки огня",
  smoke: "Признаки дыма",
  clear: "Признаков огня и дыма не обнаружено",
  uncertain: "Неопределённый результат",
  unavailable: "Анализ недоступен",
  vegetation: "Растительность по RGB",
  objects: "Находки в кадре",
};

const ROLE_RU: Record<string, string> = {
  showcase: "Показательный",
  healthy: "Здоровый / норма",
  hard: "Сложный случай",
  uncertain: "Неопределённый случай",
  low_quality: "Низкое качество",
  positive_fire: "Положительный: огонь",
  positive_smoke: "Положительный: дым",
  hard_haze: "Сложный случай: дымка",
  negative: "Отрицательный",
  stress_example: "Стресс / засуха",
  out_of_scope: "Вне классов модели",
  material: "Материал",
};

function roleLabel(role?: string): string {
  if (!role) return "";
  return ROLE_RU[role] || role;
}

function pct(value: unknown, digits = 1): string {
  const num = typeof value === "number" ? value : null;
  if (num === null || !Number.isFinite(num)) return "—";
  return `${(num * 100).toLocaleString("ru-RU", { maximumFractionDigits: digits })}%`;
}

function num(value: unknown, digits = 2): string {
  const n = typeof value === "number" ? value : null;
  if (n === null || !Number.isFinite(n)) return "—";
  return n.toLocaleString("ru-RU", { maximumFractionDigits: digits });
}

function materialById(catalog: DemoCatalog, id: string): DemoMaterial | undefined {
  return catalog.materials.find((item) => item.id === id);
}

type MaterialEntry = {
  ref: { id: string; role: string; note?: string; title?: string };
  material: DemoMaterial;
};

function scenarioMaterials(catalog: DemoCatalog, scenario: DemoScenario): MaterialEntry[] {
  const result: MaterialEntry[] = [];
  for (const ref of scenario.materials) {
    const material = materialById(catalog, ref.id);
    if (material) result.push({ ref, material });
  }
  return result;
}

function qualityText(quality: unknown): string {
  if (!quality || typeof quality !== "object") return "—";
  const q = quality as { note?: string; advice?: string; status?: string };
  return q.note || q.advice || q.status || "—";
}

function qualityLevel(quality: unknown): string {
  if (!quality || typeof quality !== "object") return "";
  const q = quality as { level?: string; status?: string };
  return q.level || q.status || "";
}

function useMaterialSelection(catalog: DemoCatalog, scenario: DemoScenario, initial?: string, filter?: string) {
  const list = useMemo(() => {
    const items = scenarioMaterials(catalog, scenario);
    return filter ? items.filter((item) => item.material.category === filter) : items;
  }, [catalog, scenario, filter]);
  const [selected, setSelected] = useState(() => {
    if (initial && list.some((item) => item.material.id === initial)) return initial;
    return list[0]?.material.id || "";
  });
  useEffect(() => {
    if (list.some((item) => item.material.id === selected)) return;
    if (initial && list.some((item) => item.material.id === initial)) setSelected(initial);
    else setSelected(list[0]?.material.id || "");
  }, [list, selected, initial]);
  return { list, selected, setSelected };
}

function MaterialRail({
  items,
  selected,
  onSelect,
  compact = false,
}: {
  items: Array<{ material: DemoMaterial; ref: { role: string; note?: string } }>;
  selected: string;
  onSelect: (id: string) => void;
  compact?: boolean;
}) {
  return (
    <div className={`demo-rail${compact ? " is-compact" : ""}`} role="listbox" aria-label="Демонстрационные материалы">
      {items.map(({ material, ref }) => (
        <button
          key={material.id}
          type="button"
          role="option"
          aria-selected={material.id === selected}
          className={`demo-thumb-item${material.id === selected ? " is-active" : ""}`}
          onClick={() => onSelect(material.id)}
        >
          <span className="demo-thumb-media">
            <img src={demoMaterialUrl(material.id)} alt="" loading="lazy" />
          </span>
          <span className="demo-thumb-copy">
            <b>{material.title}</b>
            <small>{roleLabel(ref.role)}</small>
          </span>
        </button>
      ))}
    </div>
  );
}

function BoxOverlay({
  analysis,
  labels,
}: {
  analysis: DemoAnalysis;
  labels: Record<string, string>;
}) {
  if (!analysis.width || !analysis.height || !analysis.detections?.length) return null;
  const colors = ["#e3b25a", "#8fb07a", "#d0674a", "#90a9ba", "#d7a5e0"];
  return (
    <div className="demo-box-layer" aria-hidden="true">
      {analysis.detections.map((det, index) => {
        const left = Math.max(0, Math.min(100, (det.x1 / analysis.width) * 100));
        const top = Math.max(0, Math.min(100, (det.y1 / analysis.height) * 100));
        const width = Math.max(0.5, Math.min(100 - left, ((det.x2 - det.x1) / analysis.width) * 100));
        const height = Math.max(0.5, Math.min(100 - top, ((det.y2 - det.y1) / analysis.height) * 100));
        const color = colors[index % colors.length];
        return (
          <div
            key={`${det.class_name}-${index}`}
            className="demo-box"
            style={{ left: `${left}%`, top: `${top}%`, width: `${width}%`, height: `${height}%`, borderColor: color }}
          >
            <span style={{ background: color }}>{labels[det.class_name] || det.class_name} · {pct(det.confidence, 0)}</span>
          </div>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ objects */

export function ObjectsStage({ scenario, catalog, initialMaterial }: StageProps) {
  const { list, selected, setSelected } = useMaterialSelection(catalog, scenario, initialMaterial);
  const [results, setResults] = useState<Record<string, { analysis: DemoAnalysis; elapsed: number }>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const current = list.find((item) => item.material.id === selected);
  const result = results[selected];

  const run = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    const started = performance.now();
    try {
      const analysis = await runDemoInference<DemoAnalysis>("/api/analyze/objects", [selected]);
      setResults((prev) => ({ ...prev, [selected]: { analysis, elapsed: Math.round(performance.now() - started) } }));
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const counts = useMemo(() => {
    const countsMap: Record<string, number> = {};
    for (const det of result?.analysis.detections || []) {
      countsMap[det.class_name] = (countsMap[det.class_name] || 0) + 1;
    }
    return countsMap;
  }, [result]);

  return (
    <div className="demo-stage-grid">
      <aside className="demo-stage-side">
        <MaterialRail items={list} selected={selected} onSelect={(id) => { setSelected(id); setError(""); }} />
      </aside>
      <div className="demo-stage-main">
        {current ? (
          <>
            <div className="demo-stage-head">
              <div>
                <span className="demo-eyebrow mono">{roleLabel(current.ref.role)} · YOLOS-tiny · Apache-2.0</span>
                <h2>{current.material.title}</h2>
                <p>{current.material.description}</p>
                {current.material.model_output_note ? <p className="demo-note">{String(current.material.model_output_note)}</p> : null}
              </div>
              <button type="button" className="k2-btn is-primary" disabled={busy} onClick={() => void run()}>
                {busy ? <Spinner label="Анализируем…" /> : "Запустить анализ"}
              </button>
            </div>
            {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
            <div className="demo-media-card">
              <div className="demo-media-frame">
                <img src={demoMaterialUrl(selected)} alt={current.material.title} />
                {result ? <BoxOverlay analysis={result.analysis} labels={OBJECT_CLASS_RU} /> : null}
              </div>
              {!result && !busy ? (
                <div className="demo-media-placeholder">
                  <Icon name="info" size={18} />
                  <span>Нажмите «Запустить анализ» — KARDON выполнит реальный инференс установленной модели YOLOS-tiny.</span>
                </div>
              ) : null}
            </div>
            {result ? (
              <div className="demo-results-grid">
                <section className="demo-panel">
                  <div className="demo-panel-head">
                    <h3>Результат инференса</h3>
                    <span className="demo-chip is-ok">реальный запуск · {result.elapsed} мс</span>
                  </div>
                  <div className="demo-metrics-row">
                    <div><span>Найдено объектов</span><b>{result.analysis.detections.length}</b></div>
                    <div><span>Классов</span><b>{Object.keys(counts).length}</b></div>
                    <div><span>Модель</span><b className="mono">hustvl/yolos-tiny</b></div>
                    <div><span>Время анализа</span><b>{result.elapsed} мс</b></div>
                  </div>
                  {result.analysis.detections.length ? (
                    <div className="k2-table-wrap">
                      <table className="k2-table">
                        <thead><tr><th>Объект</th><th>Класс COCO</th><th className="is-num">Уверенность</th><th>Рамка, px</th></tr></thead>
                        <tbody>
                          {result.analysis.detections
                            .slice()
                            .sort((a, b) => b.confidence - a.confidence)
                            .map((det, index) => (
                              <tr key={`${det.class_name}-${index}`}>
                                <td>{OBJECT_CLASS_RU[det.class_name] || det.class_name}</td>
                                <td className="mono">{det.class_name}</td>
                                <td className="is-num">{pct(det.confidence, 1)}</td>
                                <td className="mono">{Math.round(det.x1)}, {Math.round(det.y1)} → {Math.round(det.x2)}, {Math.round(det.y2)}</td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <Notice tone="info">Среди шести поддерживаемых гражданских классов объектов не найдено. Это честный результат: детектор не распознаёт животных, растения и большинство видов техники.</Notice>
                  )}
                  <ul className="demo-notes">
                    {(result.analysis.limitations || []).map((line) => <li key={line}>{line}</li>)}
                  </ul>
                </section>
                <section className="demo-panel">
                  <HBarChart
                    title="Найденные классы"
                    subtitle="Количество рамок выше порога 0.85"
                    rows={Object.entries(counts).map(([key, value], index) => ({
                      id: key,
                      label: OBJECT_CLASS_RU[key] || key,
                      value,
                      color: (["pollen", "chlorophyll", "clay", "steel"] as const)[index % 4],
                    }))}
                    formatValue={(value) => String(Math.round(value))}
                    unit="Объектов"
                    name={`demo-objects-${selected}`}
                    animateKey={`${selected}-${result.elapsed}`}
                    footnote="Уверенность относится к отдельной рамке. Без геометок, идентификации людей, трекинга и видео."
                  />
                  <div className="demo-legend-note">
                    <b>Как читать:</b> модель обучена на COCO и выводит только 6 классов: человек, автомобиль,
                    грузовик, автобус, мотоцикл, велосипед. Трактор или комбайн могут быть отнесены к грузовику —
                    это ограничение модели, а не ручная разметка.
                  </div>
                </section>
              </div>
            ) : null}
          </>
        ) : <LoadingBlock label="Выберите материал…" />}
      </div>
    </div>
  );
}

/* --------------------------------------------------------------------- fire */

export function FireStage({ scenario, catalog, initialMaterial }: StageProps) {
  const { list, selected, setSelected } = useMaterialSelection(catalog, scenario, initialMaterial);
  const [results, setResults] = useState<Record<string, { analysis: DemoAnalysis; elapsed: number }>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const current = list.find((item) => item.material.id === selected);
  const result = results[selected];

  const run = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    const started = performance.now();
    try {
      const analysis = await runDemoInference<DemoAnalysis>("/api/analyze", [selected]);
      setResults((prev) => ({ ...prev, [selected]: { analysis, elapsed: Math.round(performance.now() - started) } }));
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const fs = result?.analysis.components?.fire_smoke as
    | { class?: string; confidence?: number; probabilities?: Record<string, number>; model_id?: string; license?: string }
    | undefined;
  const wildfire = result?.analysis.components?.classification as
    | { model_id?: string; probability?: number; threshold?: number; status?: string }
    | undefined;
  const localization = result?.analysis.components?.localization as
    | { status?: string; boxes?: number; model_id?: string; license?: string }
    | undefined;
  const decision = result?.analysis.components?.decision as
    | { uncertain?: boolean; disagreement?: boolean; rule?: string }
    | undefined;
  const probLabels: Record<string, string> = {
    none: "Нет огня и дыма",
    fire: "Огонь",
    smoke: "Дым",
    fire_and_smoke: "Огонь и дым",
  };

  return (
    <div className="demo-stage-grid">
      <aside className="demo-stage-side">
        <MaterialRail items={list} selected={selected} onSelect={(id) => { setSelected(id); setError(""); }} />
      </aside>
      <div className="demo-stage-main">
        {current ? (
          <>
            <div className="demo-stage-head">
              <div>
                <span className="demo-eyebrow mono">{roleLabel(current.ref.role)} · 3 локальные модели</span>
                <h2>{current.material.title}</h2>
                <p>{current.material.description}</p>
                {current.material.model_output_note ? <p className="demo-note">{String(current.material.model_output_note)}</p> : null}
              </div>
              <button type="button" className="k2-btn is-primary" disabled={busy} onClick={() => void run()}>
                {busy ? <Spinner label="Анализируем кадр…" /> : "Запустить анализ"}
              </button>
            </div>
            {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
            <div className="demo-media-card">
              <div className="demo-media-frame">
                <img src={demoMaterialUrl(selected)} alt={current.material.title} />
                {result ? <BoxOverlay analysis={result.analysis} labels={{ fire: "огонь", smoke: "дым" }} /> : null}
              </div>
              {!result && !busy ? (
                <div className="demo-media-placeholder">
                  <Icon name="info" size={18} />
                  <span>Нажмите «Запустить анализ»: PyroVision RexNet, ViT fire/smoke и RetinaNet отработают локально на CPU.</span>
                </div>
              ) : null}
            </div>
            {result ? (
              <div className="demo-results-grid">
                <section className="demo-panel">
                  <div className="demo-panel-head">
                    <h3>Итог экологического анализа</h3>
                    <span className={`demo-chip ${result.analysis.category === "clear" ? "is-ok" : "is-risk"}`}>
                      {CATEGORY_RU[result.analysis.category] || result.analysis.category}
                    </span>
                  </div>
                  <div className="demo-metrics-row">
                    <div><span>Итоговая категория</span><b>{CATEGORY_RU[result.analysis.category] || result.analysis.category}</b></div>
                    <div><span>Уверенность</span><b>{pct(result.analysis.confidence, 1)}</b></div>
                    <div><span>Рамок RetinaNet</span><b>{result.analysis.detections.length}</b></div>
                    <div><span>Время анализа</span><b>{result.elapsed} мс</b></div>
                  </div>
                  {decision?.uncertain || decision?.disagreement ? (
                    <Notice tone="warn">
                      Неопределённый результат: {decision.uncertain ? "низкая уверенность или малый отрыв" : ""}
                      {decision.uncertain && decision.disagreement ? " · " : ""}
                      {decision.disagreement ? "модели расходятся" : ""}. Требуется проверка человеком.
                    </Notice>
                  ) : null}
                  <div className="demo-model-list">
                    <article>
                      <span className="mono">PyroVision RexNet · wildfire</span>
                      <b>Вероятность wildfire: {pct(wildfire?.probability, 1)}</b>
                      <small>Порог {num(wildfire?.threshold)} · модель {wildfire?.model_id || "pyronear/rexnet1_0x"} · Apache-2.0</small>
                    </article>
                    <article>
                      <span className="mono">ViT fire/smoke · 4 класса</span>
                      <b>{probLabels[String(fs?.class || "none")] || fs?.class} · {pct(fs?.confidence, 1)}</b>
                      <small>Независимый классификатор изображения целиком, без рамок · Apache-2.0</small>
                    </article>
                    <article>
                      <span className="mono">RetinaNet · рамки огня и дыма</span>
                      <b>Найдено рамок: {result.analysis.detections.length}</b>
                      <small>Статус локализации: {String(localization?.status || "—")} · {localization?.model_id || "kardon/fire-smoke-retinanet"}</small>
                    </article>
                  </div>
                  {result.analysis.detections.length ? (
                    <div className="k2-table-wrap">
                      <table className="k2-table">
                        <thead><tr><th>Класс</th><th className="is-num">Уверенность</th><th>Рамка, px</th></tr></thead>
                        <tbody>
                          {result.analysis.detections.map((det, index) => (
                            <tr key={`${det.class_name}-${index}`}>
                              <td>{det.class_name === "fire" ? "огонь" : det.class_name === "smoke" ? "дым" : det.class_name}</td>
                              <td className="is-num">{pct(det.confidence, 1)}</td>
                              <td className="mono">{Math.round(det.x1)}, {Math.round(det.y1)} → {Math.round(det.x2)}, {Math.round(det.y2)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : null}
                  <ul className="demo-notes">
                    {(result.analysis.warnings || []).slice(0, 3).map((line) => <li key={line}>{line}</li>)}
                    {(result.analysis.limitations || []).slice(0, 3).map((line) => <li key={line}>{line}</li>)}
                  </ul>
                  <p className="demo-note">Демонстрационная система не является сертифицированным противопожарным оборудованием и не заменяет службу наблюдения.</p>
                </section>
                <section className="demo-panel">
                  <HBarChart
                    title="Вероятности ViT fire/smoke"
                    subtitle="Классы: нет огня и дыма · огонь · дым · огонь и дым"
                    rows={Object.entries(fs?.probabilities || {}).map(([key, value], index) => ({
                      id: key,
                      label: probLabels[key] || key,
                      value: Math.round(Number(value) * 1000) / 10,
                      color: (["steel", "clay", "pollen", "chlorophyll"] as const)[index % 4],
                    }))}
                    formatValue={(value) => `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })}%`}
                    unit="Вероятность"
                    name={`demo-fire-${selected}`}
                    animateKey={`${selected}-${result.elapsed}`}
                    footnote="Отдельный компонент: не заменяет wildfire-классификатор и не даёт координат."
                  />
                  <div className="demo-legend-note">
                    <b>Сложные случаи включены намеренно:</b> дымка над озером, водопад и пшеничное поле
                    помогают увидеть, где модели ошибаются или дают неопределённый результат. Это не подборка
                    «только правильных ответов» и не независимый научный тест.
                  </div>
                </section>
              </div>
            ) : null}
          </>
        ) : <LoadingBlock label="Выберите материал…" />}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------- plants */

type AgroDiagnosis = {
  crop?: string;
  disease?: string;
  confidence?: number;
  raw_confidence?: number;
  alternatives?: Array<{ label: string; confidence: number }>;
  needs_review?: boolean;
  model?: string;
  calibration?: Record<string, unknown> | null;
  guidance?: { band?: string; title?: string; summary?: string } | null;
};

type ObservationDetail = {
  id: string;
  crop: string;
  disease: string;
  confidence: number;
  review_status: string;
  corrected_crop?: string;
  corrected_disease?: string;
  reviewer?: string;
  review_note?: string;
  model?: string;
  payload?: Record<string, unknown>;
  history?: Array<{ decision?: string; crop?: string; disease?: string; reviewer?: string; note?: string; created_at?: string }>;
  evidence?: {
    state?: string;
    label?: string;
    reasons?: string[];
    source_quality?: { level?: string; note?: string; score?: number | null };
    assessment?: {
      label?: string;
      reasons?: string[];
      recommended_action?: string;
      specialist_review_required?: boolean;
      confidence?: { value?: number | null; raw?: number | null; calibrated?: boolean; guidance?: { title?: string; summary?: string } | null; threshold_note?: string };
      quality?: { status?: string; score?: number | null; advice?: string; usable?: boolean | null };
      applicability?: { label?: string; reasons?: string[]; domain?: { label?: string; intended?: string; not_intended?: string }; note?: string };
      provenance?: Record<string, unknown>;
    };
  };
  image_url?: string;
};

type AgroModelInfo = {
  available?: boolean;
  model?: string;
  note?: string;
  metrics?: {
    classes?: number;
    test_accuracy?: number;
    test_macro_f1?: number;
    test_images?: number;
    dataset?: string;
    architecture?: string;
  };
  calibration?: { temperature?: number } | null;
};

const FIELD_MODEL = "plantdoc-efficientnet-b0-clean";
const LAB_MODEL = "plantvillage-mobilenetv3";

export function PlantsStage({ scenario, catalog, initialMaterial }: StageProps) {
  const initialLab = Boolean(initialMaterial?.startsWith("plant_lab_"));
  const [tab, setTab] = useState<"field" | "lab">(initialLab ? "lab" : "field");
  const category = tab === "field" ? "plants_field" : "plants_lab";
  const modelId = tab === "field" ? FIELD_MODEL : LAB_MODEL;
  const { list, selected, setSelected } = useMaterialSelection(
    catalog,
    scenario,
    initialMaterial && ((initialLab && tab === "lab") || (!initialLab && tab === "field")) ? initialMaterial : undefined,
    category,
  );
  const [modelInfo, setModelInfo] = useState<AgroModelInfo | null>(null);
  const [result, setResult] = useState<{ observation: ObservationDetail; diagnosis: AgroDiagnosis; elapsed: number; materialId: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [batch, setBatch] = useState<{ elapsed: number; rows: Array<{ material: DemoMaterial; crop?: string; disease?: string; confidence?: number; error?: string }> } | null>(null);
  const [batchBusy, setBatchBusy] = useState(false);
  const [correctOpen, setCorrectOpen] = useState(false);
  const [correctCrop, setCorrectCrop] = useState("");
  const [correctDisease, setCorrectDisease] = useState("");
  const [notice, setNotice] = useState("");
  const current = list.find((item) => item.material.id === selected);
  const currentRef = scenario.materials.find((ref) => ref.id === selected);

  useEffect(() => {
    let cancelled = false;
    setModelInfo(null);
    demoBackend("/api/agro/models/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model: modelId }),
    })
      .then(() => demoBackend<AgroModelInfo>("/api/agro/model"))
      .then((data) => { if (!cancelled) setModelInfo(data); })
      .catch(() => undefined);
    return () => { cancelled = true; };
  }, [modelId]);

  useEffect(() => {
    setResult(null);
    setBatch(null);
    setError("");
    setNotice("");
    setCorrectOpen(false);
  }, [selected, tab]);

  useEffect(() => () => {
    // Return the demo profile to the documented field model when the stage closes.
    void demoBackend("/api/agro/models/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model: FIELD_MODEL }),
    }).catch(() => undefined);
  }, []);

  const run = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    setNotice("");
    setCorrectOpen(false);
    const started = performance.now();
    try {
      await demoBackend("/api/agro/models/select", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model: modelId }),
      });
      const diagnosisResponse = await runDemoInference<{ observation_id: string; diagnosis: AgroDiagnosis }>("/api/agro/diagnose", [selected], {
        sector_id: "demo-live",
        source: "Демонстрация KARDON · учебный материал упаковки",
      });
      const observation = await demoBackend<ObservationDetail>(`/api/agro/observations/${encodeURIComponent(diagnosisResponse.observation_id)}`);
      setResult({ observation, diagnosis: diagnosisResponse.diagnosis, elapsed: Math.round(performance.now() - started), materialId: selected });
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const runBatch = async () => {
    const picks = list.slice(0, 4).map((item) => item.material);
    if (!picks.length) return;
    setBatchBusy(true);
    setError("");
    const started = performance.now();
    try {
      await demoBackend("/api/agro/models/select", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model: modelId }),
      });
      const response = await runDemoInference<{ items: Array<{ file?: string; observation_id?: string; diagnosis?: AgroDiagnosis; error?: string }> }>(
        "/api/agro/diagnose/batch",
        picks.map((item) => item.id),
        { sector_id: "demo-batch", source: "Пакетная демонстрация KARDON" },
      );
      const rows = response.items.map((item) => {
        const stem = String(item.file || "").replace(/\.[^.]+$/, "");
        const material = picks.find((entry) => entry.id === stem) || picks.find((entry) => String(item.file || "").startsWith(entry.id)) || picks[0];
        return {
          material,
          crop: item.diagnosis?.crop,
          disease: item.diagnosis?.disease,
          confidence: item.diagnosis?.confidence,
          error: item.error,
        };
      });
      setBatch({ elapsed: Math.round(performance.now() - started), rows });
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBatchBusy(false);
    }
  };

  const review = async (action: "confirm" | "correct" | "defer") => {
    if (!result) return;
    setBusy(true);
    setError("");
    try {
      const payload: Record<string, string> = {
        action,
        reviewer: "Учебный агроном",
        note: "Учебное действие в демонстрационном профиле; не полевое наблюдение.",
      };
      if (action === "correct") {
        if (!correctCrop.trim() || !correctDisease.trim()) {
          setError("Укажите культуру и болезнь для исправления.");
          setBusy(false);
          return;
        }
        payload.crop = correctCrop.trim();
        payload.disease = correctDisease.trim();
      }
      await demoBackend(`/api/intelligence/queue/${encodeURIComponent(`agro:${result.observation.id}`)}/action`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const observation = await demoBackend<ObservationDetail>(`/api/agro/observations/${encodeURIComponent(result.observation.id)}`);
      setResult({ ...result, observation });
      setCorrectOpen(false);
      setNotice(action === "confirm" ? "Наблюдение подтверждено. Решение и история сохранены." : action === "correct" ? "Наблюдение исправлено. Исходный прогноз сохранён в истории." : "Наблюдение отложено для дополнительной проверки.");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const evidence = result?.observation.evidence;
  const assessment = evidence?.assessment;
  const quality = assessment?.quality || evidence?.source_quality;
  const guidance = assessment?.confidence?.guidance || result?.diagnosis.guidance;

  return (
    <div className="demo-plants">
      <div className="demo-stage-toolbar">
        <div className="demo-tabs" role="tablist" aria-label="Модель диагностики">
          <button type="button" role="tab" aria-selected={tab === "field"} className={tab === "field" ? "is-active" : ""} onClick={() => { setTab("field"); setSelected(""); }}>
            Полевая · PlantDoc Clean
          </button>
          <button type="button" role="tab" aria-selected={tab === "lab"} className={tab === "lab" ? "is-active" : ""} onClick={() => { setTab("lab"); setSelected(""); }}>
            Лаборатория · PlantVillage
          </button>
        </div>
        <div className="demo-model-badge">
          {modelInfo ? (
            <>
              <b>{modelInfo.model || modelId}</b>
              {modelInfo.metrics ? (
                <span>
                  {modelInfo.metrics.classes || "—"} классов · accuracy {pct(modelInfo.metrics.test_accuracy, 1)} · macro-F1 {pct(modelInfo.metrics.test_macro_f1, 1)}
                </span>
              ) : null}
            </>
          ) : <span>Загружаем сведения о модели…</span>}
        </div>
      </div>
      {modelInfo?.note ? <p className="demo-model-note">{modelInfo.note}</p> : null}
      <div className="demo-stage-grid">
        <aside className="demo-stage-side">
          <MaterialRail items={list} selected={selected} onSelect={(id) => setSelected(id)} />
          <button type="button" className="k2-btn is-small demo-batch-btn" disabled={batchBusy || busy || !list.length} onClick={() => void runBatch()}>
            {batchBusy ? <Spinner label="Пакет…" /> : `Пакетный анализ · ${list.length ? Math.min(4, list.length) : 0} фото`}
          </button>
        </aside>
        <div className="demo-stage-main">
          {current ? (
            <>
              <div className="demo-stage-head">
                <div>
                  <span className="demo-eyebrow mono">{roleLabel(currentRef?.role || current.material.role)} · {tab === "field" ? "PlantDoc Clean" : "PlantVillage Clean"}</span>
                  <h2>{current.material.title}</h2>
                  <p>{current.material.description}</p>
                  <p className="demo-note">
                    Ожидаемая метка открытого датасета: <b>{current.material.true_class || "—"}</b>. Демонстрационная подборка включает сложные и низкокачественные случаи и не является независимым научным тестом.
                  </p>
                </div>
                <button type="button" className="k2-btn is-primary" disabled={busy} onClick={() => void run()}>
                  {busy ? <Spinner label="Диагностика…" /> : "Запустить анализ"}
                </button>
              </div>
              {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
              {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
              <div className="demo-plants-media">
                <div className="demo-media-frame is-square">
                  <img src={demoMaterialUrl(selected)} alt={current.material.title} />
                </div>
                {result ? (
                  <div className="demo-diagnosis">
                    <div className="demo-diagnosis-top">
                      <span className={`k2-tag ${result.observation.review_status === "pending" ? "is-demo" : ""}`}>
                        {result.observation.review_status === "confirmed" ? "подтверждено" : result.observation.review_status === "corrected" ? "исправлено" : result.observation.review_status === "pending" ? "ожидает проверки" : result.observation.review_status}
                      </span>
                      <span className="demo-chip">{result.elapsed} мс</span>
                    </div>
                    <span className="demo-diagnosis-label">Предположение модели</span>
                    <h3>{result.diagnosis.crop || result.observation.crop}<br />{result.diagnosis.disease || result.observation.disease}</h3>
                    <div className="demo-confidence">
                      <div className="demo-confidence-head">
                        <span>Калиброванная уверенность</span>
                        <b>{pct(result.diagnosis.confidence ?? result.observation.confidence, 1)}</b>
                      </div>
                      <div className="demo-confidence-bar"><span style={{ width: `${Math.max(2, Math.min(100, (result.diagnosis.confidence ?? result.observation.confidence) * 100))}%` }} /></div>
                      {result.diagnosis.raw_confidence != null ? (
                        <small>До калибровки: {pct(result.diagnosis.raw_confidence, 1)}{typeof result.diagnosis.calibration?.temperature === "number" ? ` · T=${num(result.diagnosis.calibration.temperature, 3)}` : ""}</small>
                      ) : null}
                    </div>
                    {result.diagnosis.alternatives?.length ? (
                      <ul className="demo-alternatives">
                        {result.diagnosis.alternatives.map((alt) => (
                          <li key={alt.label}><span>{alt.label}</span><b>{pct(alt.confidence, 1)}</b></li>
                        ))}
                      </ul>
                    ) : null}
                    <div className="demo-diagnosis-facts">
                      {guidance ? <p><b>{guidance.title || "Интерпретация"}:</b> {guidance.summary || ""}</p> : null}
                      {quality ? (
                        <p><b>Качество кадра:</b> {qualityText(quality)}
                          {"score" in quality && typeof quality.score === "number" ? ` · оценка ${num(quality.score, 2)}` : ""}
                          {qualityLevel(quality) ? ` · ${qualityLevel(quality)}` : ""}
                        </p>
                      ) : null}
                      {assessment?.applicability?.domain ? (
                        <p><b>Область применимости:</b> {assessment.applicability.label || assessment.applicability.domain.label}. {assessment.applicability.domain.not_intended || ""}</p>
                      ) : null}
                      {assessment?.reasons?.length ? (
                        <ul className="demo-notes">{assessment.reasons.slice(0, 3).map((line) => <li key={line}>{line}</li>)}</ul>
                      ) : null}
                    </div>
                    <Notice tone="warn">Результат — предположение модели. Проверка специалистом обязательна; подтвердите или исправьте наблюдение.</Notice>
                    <div className="demo-review-actions">
                      <button type="button" className="k2-btn is-small" disabled={busy} onClick={() => void review("confirm")}>Подтвердить</button>
                      <button type="button" className="k2-btn is-small" disabled={busy} onClick={() => { setCorrectOpen((value) => !value); setCorrectCrop(result.observation.crop); setCorrectDisease(result.observation.disease); }}>Исправить</button>
                      <button type="button" className="k2-btn is-ghost is-small" disabled={busy} onClick={() => void review("defer")}>Отложить</button>
                    </div>
                    {correctOpen ? (
                      <div className="demo-correct-form">
                        <label className="k2-field"><span>Культура</span><input value={correctCrop} onChange={(event) => setCorrectCrop(event.target.value)} /></label>
                        <label className="k2-field"><span>Болезнь / состояние</span><input value={correctDisease} onChange={(event) => setCorrectDisease(event.target.value)} /></label>
                        <button type="button" className="k2-btn is-primary is-small" disabled={busy} onClick={() => void review("correct")}>Сохранить исправление</button>
                      </div>
                    ) : null}
                    {result.observation.history?.length ? (
                      <details className="demo-history">
                        <summary>История проверки ({result.observation.history.length})</summary>
                        <ul>
                          {result.observation.history.map((entry, index) => (
                            <li key={index}>
                              <b>{entry.decision}</b> {entry.crop ? `· ${entry.crop} ${entry.disease || ""}` : ""} <small>{entry.reviewer} · {entry.created_at}</small>
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : null}
                    <a className="k2-btn is-ghost is-small" href={demoBackendUrl(`/api/agro/observations/${result.observation.id}/history`)} target="_blank" rel="noreferrer">История JSON</a>
                  </div>
                ) : (
                  <div className="demo-diagnosis is-empty">
                    <Icon name="leaf" size={22} />
                    <p>Нажмите «Запустить анализ», чтобы получить прогноз установленной модели, калиброванную уверенность, качество кадра и Evidence.</p>
                  </div>
                )}
              </div>
              {batch ? (
                <section className="demo-panel">
                  <div className="demo-panel-head">
                    <h3>Пакетный анализ</h3>
                    <span className="demo-chip is-ok">реальный запуск · {batch.elapsed} мс</span>
                  </div>
                  <div className="k2-table-wrap">
                    <table className="k2-table">
                      <thead><tr><th>Материал</th><th>Культура</th><th>Состояние</th><th className="is-num">Уверенность</th></tr></thead>
                      <tbody>
                        {batch.rows.map((row, index) => (
                          <tr key={`${row.material.id}-${index}`}>
                            <td>{row.material.title}</td>
                            <td>{row.error ? "—" : row.crop}</td>
                            <td>{row.error ? `Ошибка: ${row.error}` : row.disease}</td>
                            <td className="is-num">{pct(row.confidence, 1)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="demo-note">Пакетный режим обрабатывает до 20 фото за раз; здесь показаны первые 4 материала выбранной модели.</p>
                </section>
              ) : null}
            </>
          ) : <LoadingBlock label="Выберите материал…" />}
        </div>
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- satellite */

type ImageryItem = {
  id: string;
  project_id: string;
  name: string;
  filename: string;
  format: string;
  size: number;
  width: number;
  height: number;
  sha256: string;
  source: string;
  imported_at: string;
  url: string;
};

export function SatelliteStage({ scenario, catalog, summary }: StageProps) {
  const [items, setItems] = useState<ImageryItem[] | null>(null);
  const [selected, setSelected] = useState("");
  const [compareWith, setCompareWith] = useState("");
  const [compareMode, setCompareMode] = useState(false);
  const [error, setError] = useState("");
  const projectId = summary.project_id || "";

  useEffect(() => {
    let cancelled = false;
    if (!projectId) {
      setItems([]);
      return;
    }
    demoBackend<{ items: ImageryItem[] }>(`/api/projects/${encodeURIComponent(projectId)}/imagery`)
      .then((data) => {
        if (cancelled) return;
        const list = data.items || [];
        setItems(list);
        setSelected(list[0]?.id || "");
        setCompareWith(list[1]?.id || list[0]?.id || "");
      })
      .catch((exc) => { if (!cancelled) setError(friendlyError(exc)); });
    return () => { cancelled = true; };
  }, [projectId]);

  const metaByImagery = useMemo(() => {
    const map: Record<string, DemoMaterial> = {};
    for (const item of summary.imagery || []) {
      const material = catalog.materials.find((entry) => entry.id === item.material_id);
      if (material && item.id) map[item.id] = material;
    }
    return map;
  }, [catalog, summary]);

  const current = items?.find((item) => item.id === selected);
  const other = items?.find((item) => item.id === compareWith);
  const meta = current ? metaByImagery[current.id] : undefined;
  const scenarioRefs = new Set(scenario.materials.map((ref) => ref.id));

  return (
    <div className="demo-satellite">
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {!items ? <LoadingBlock label="Открываем локальную библиотеку снимков…" /> : null}
      {items && items.length === 0 ? <Notice tone="warn">Локальные снимки ещё не подготовлены. Сбросьте демонстрацию, чтобы восстановить исходный набор.</Notice> : null}
      {items && items.length > 0 ? (
        <>
          <div className="demo-stage-head">
            <div>
              <span className="demo-eyebrow mono">Локальная библиотека · {items.length} снимка · работает офлайн</span>
              <h2>Спутниковые материалы сельхозугодий</h2>
              <p>Открытые снимки Landsat (NASA/USGS, public domain) импортированы существующей системой локальных изображений. Онлайн-подложка карты не требуется.</p>
            </div>
            {items.length > 1 ? (
              <button type="button" className="k2-btn is-small" onClick={() => setCompareMode((value) => !value)}>
                {compareMode ? "Обычный просмотр" : "Сравнить два снимка"}
              </button>
            ) : null}
          </div>
          <div className="demo-sat-tabs">
            {items.map((item) => (
              <button
                key={item.id}
                type="button"
                className={item.id === selected ? "is-active" : ""}
                onClick={() => { setSelected(item.id); setCompareMode(false); }}
              >
                <img src={item.url} alt="" loading="lazy" />
                <span>{metaByImagery[item.id]?.title || item.name}</span>
              </button>
            ))}
          </div>
          {compareMode && current && other && items.length > 1 ? (
            <div className="demo-panel">
              <div className="demo-compare-selects">
                <label className="k2-field">
                  <span>Снимок A</span>
                  <select value={selected} onChange={(event) => setSelected(event.target.value)}>
                    {items.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                  </select>
                </label>
                <label className="k2-field">
                  <span>Снимок B</span>
                  <select value={compareWith} onChange={(event) => setCompareWith(event.target.value)}>
                    {items.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                  </select>
                </label>
              </div>
              <CompareSlider
                before={current.url}
                after={other.url}
                altBefore={current.name}
                altAfter={other.name}
                beforeLabel="Снимок A"
                afterLabel="Снимок B"
              />
              <p className="demo-note">Сравнение локальных снимков разных дат, сезонов и облачности. Оно не является измерением NDVI и не показывает динамику урожайности; для анализа каждого снимка используйте его собственные метаданные.</p>
            </div>
          ) : current ? (
            <div className="demo-sat-layout">
              <div className="demo-sat-image">
                <img src={current.url} alt={current.name} />
              </div>
              <aside className="demo-panel">
                <span className="demo-eyebrow mono">Метаданные локального снимка</span>
                <h3>{meta?.title || current.name}</h3>
                <dl className="demo-meta-list">
                  <div><dt>Источник</dt><dd>{meta?.author || "—"}</dd></div>
                  <div><dt>Лицензия</dt><dd>{meta?.license || "—"}</dd></div>
                  <div><dt>Сенсор / дата</dt><dd>{String(meta?.sensor || "Landsat")}{meta?.acquired ? ` · ${String(meta.acquired)}` : ""}</dd></div>
                  <div><dt>Место</dt><dd>{String(meta?.location || "—")}</dd></div>
                  <div><dt>Импортирован</dt><dd>{current.imported_at?.slice(0, 10)}</dd></div>
                  <div><dt>Размер</dt><dd>{current.width} × {current.height} px · {Math.round(current.size / 1024)} КБ</dd></div>
                  <div><dt>SHA-256</dt><dd className="mono demo-hash">{current.sha256}</dd></div>
                </dl>
                <p className="demo-note">{meta?.description || current.source}</p>
                <div className="demo-meta-actions">
                  <a className="k2-btn is-small" href={current.url} target="_blank" rel="noreferrer">Открыть оригинал</a>
                  {meta?.source_url ? <a className="k2-btn is-ghost is-small" href={meta.source_url} target="_blank" rel="noreferrer">Описание источника ↗</a> : null}
                </div>
                <p className="demo-note">Файл хранится локально в профиле демонстрации. Доступ к онлайн-картам не требуется; список снимков проекта также доступен в рабочем пространстве «Поля → проект → спутниковые снимки».</p>
                <p className="demo-note is-muted">Сценарий содержит {scenario.materials.filter((ref) => scenarioRefs.has(ref.id)).length} подготовленных снимков; все они входят в поставку.</p>
              </aside>
            </div>
          ) : null}
        </>
      ) : null}
    </div>
  );
}

/* --------------------------------------------------------------- vegetation */

export function VegetationStage({ scenario, catalog, initialMaterial }: StageProps) {
  const { list, selected, setSelected } = useMaterialSelection(catalog, scenario, initialMaterial);
  const [results, setResults] = useState<Record<string, { analysis: DemoAnalysis; elapsed: number; vegetation: Record<string, unknown> }>>({});
  const [compareWith, setCompareWith] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const current = list.find((item) => item.material.id === selected);
  const result = results[selected];

  const run = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    const started = performance.now();
    try {
      const analysis = await runDemoInference<DemoAnalysis>("/api/analyze", [selected]);
      const vegetation = (analysis.vegetation || {}) as Record<string, unknown>;
      setResults((prev) => ({ ...prev, [selected]: { analysis, elapsed: Math.round(performance.now() - started), vegetation } }));
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const veg = result?.vegetation || {};
  const otherMaterial = list.find((item) => item.material.id === compareWith)?.material;
  const currentMaterial = current?.material;
  const comparedRows = Object.entries(results)
    .map(([id, entry]) => {
      const material = catalog.materials.find((item) => item.id === id);
      const fraction = typeof entry.vegetation.vegetation_fraction === "number" ? entry.vegetation.vegetation_fraction : 0;
      return { id, label: material?.title || id, value: Math.round(fraction * 1000) / 10 };
    })
    .sort((a, b) => b.value - a.value);

  return (
    <div className="demo-stage-grid">
      <aside className="demo-stage-side">
        <MaterialRail items={list} selected={selected} onSelect={(id) => { setSelected(id); setError(""); }} />
      </aside>
      <div className="demo-stage-main">
        {current && currentMaterial ? (
          <>
            <div className="demo-stage-head">
              <div>
                <span className="demo-eyebrow mono">{roleLabel(currentRefRole(scenario, selected))} · RGB ExG / VARI / GLI · не NDVI</span>
                <h2>{currentMaterial.title}</h2>
                <p>{currentMaterial.description}</p>
              </div>
              <button type="button" className="k2-btn is-primary" disabled={busy} onClick={() => void run()}>
                {busy ? <Spinner label="Считаем индексы…" /> : "Запустить анализ"}
              </button>
            </div>
            {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
            <div className="demo-media-card">
              {result?.analysis.mask_url ? (
                <CompareSlider
                  before={demoMaterialUrl(selected)}
                  after={result.analysis.mask_url}
                  altBefore={currentMaterial.title}
                  altAfter="Маска видимой растительности ExG"
                  beforeLabel="Оригинал"
                  afterLabel="Маска ExG"
                />
              ) : (
                <div className="demo-media-frame">
                  <img src={demoMaterialUrl(selected)} alt={currentMaterial.title} />
                  {!busy ? (
                    <div className="demo-media-placeholder is-overlay">
                      <Icon name="leaf" size={18} />
                      <span>Нажмите «Запустить анализ», чтобы увидеть реальную маску ExG и индексы.</span>
                    </div>
                  ) : null}
                </div>
              )}
            </div>
            {result ? (
              <div className="demo-results-grid">
                <section className="demo-panel">
                  <div className="demo-panel-head">
                    <h3>Реальный расчёт по кадру</h3>
                    <span className="demo-chip is-ok">реальный запуск · {result.elapsed} мс</span>
                  </div>
                  <div className="demo-metrics-row">
                    <div><span>Доля видимой растительности</span><b>{pct(veg.vegetation_fraction, 1)}</b></div>
                    <div><span>ExG средний</span><b>{num(veg.exg_mean, 3)}</b></div>
                    <div><span>ExG на растительности</span><b>{num(veg.exg_mean_on_vegetation, 3)}</b></div>
                    <div><span>VARI средний</span><b>{num(veg.vari_mean, 3)}</b></div>
                    <div><span>GLI средний</span><b>{num(veg.gli_mean, 3)}</b></div>
                    <div><span>Низкая жизненность</span><b>{pct(veg.low_vigor_fraction, 1)}</b></div>
                  </div>
                  <p className="demo-note">{String(veg.disclaimer || "RGB-индексы не являются NDVI и не заменяют наземную проверку.")}</p>
                  <p className="demo-note is-muted">{String(veg.mask_note || "Маска построена по RGB-индексу ExG.")}</p>
                  <div className="demo-compare-selects">
                    <label className="k2-field">
                      <span>Сравнить с другим материалом</span>
                      <select value={compareWith} onChange={(event) => setCompareWith(event.target.value)}>
                        <option value="">Не сравнивать</option>
                        {list.filter((item) => item.material.id !== selected).map((item) => (
                          <option key={item.material.id} value={item.material.id}>{item.material.title}</option>
                        ))}
                      </select>
                    </label>
                  </div>
                  {otherMaterial ? (
                    <CompareSlider
                      before={demoMaterialUrl(selected)}
                      after={demoMaterialUrl(otherMaterial.id)}
                      altBefore={currentMaterial.title}
                      altAfter={otherMaterial.title}
                      beforeLabel={currentMaterial.title}
                      afterLabel={otherMaterial.title}
                    />
                  ) : null}
                </section>
                <section className="demo-panel">
                  <HBarChart
                    title="RGB-индексы текущего кадра"
                    subtitle="ExG · VARI · GLI; масштаб условный, сравнение только при сопоставимых условиях"
                    rows={[
                      { id: "exg", label: "ExG", value: Number(veg.exg_mean ?? 0), color: "chlorophyll" },
                      { id: "vari", label: "VARI", value: Number(veg.vari_mean ?? 0), color: "pollen" },
                      { id: "gli", label: "GLI", value: Number(veg.gli_mean ?? 0), color: "steel" },
                    ]}
                    formatValue={(value) => value.toLocaleString("ru-RU", { maximumFractionDigits: 3 })}
                    name={`demo-veg-${selected}`}
                    animateKey={`${selected}-${result.elapsed}`}
                    footnote="Это не NDVI и не мультиспектральное измерение. Освещение, камера и ракурс влияют на значения."
                  />
                  {comparedRows.length ? (
                    <HBarChart
                      title="Доля видимой растительности по проанализированным кадрам"
                      subtitle="Сравнение разных снимков — иллюстративное, не агрономический рейтинг"
                      rows={comparedRows.map((row, index) => ({
                        id: row.id,
                        label: row.label,
                        value: row.value,
                        color: (["chlorophyll", "pollen", "steel", "clay"] as const)[index % 4],
                      }))}
                      formatValue={(value) => `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })}%`}
                      unit="Доля"
                      name="demo-veg-compare"
                      animateKey={comparedRows.map((row) => row.value).join("-")}
                      footnote="Кадры получены разными камерами и в разных условиях; значения ExG/VARI/GLI не калиброваны."
                    />
                  ) : null}
                  <div className="demo-legend-note">
                    <b>Ограничения:</b> почва, сухая растительность, тени и постройки влияют на долю ExG.
                    Не обозначайте RGB-индексы как NDVI. Для точных выводов нужны сопоставимые условия съёмки и наземная проверка.
                  </div>
                </section>
              </div>
            ) : null}
          </>
        ) : <LoadingBlock label="Выберите материал…" />}
      </div>
    </div>
  );
}

function currentRefRole(scenario: DemoScenario, id: string): string {
  return scenario.materials.find((ref) => ref.id === id)?.role || "material";
}

/* ----------------------------------------------------------------- evidence */

type QueueObservation = ObservationDetail & {
  field_id?: string;
  created_at?: string;
  sector_id?: string;
  needs_review?: boolean;
  source?: string;
  image_sha256?: string;
};

export function EvidenceStage({ catalog, summary, initialMaterial }: StageProps) {
  const observations = summary.observations || [];
  const catalogMaterials = catalog.materials;
  const [selectedObs, setSelectedObs] = useState(() => {
    if (initialMaterial) {
      const match = observations.find((item) => item.material_id === initialMaterial);
      if (match) return match.observation_id;
    }
    const hard = observations.find((item) => item.review_action === "correct");
    return hard?.observation_id || observations[0]?.observation_id || "";
  });
  const [detail, setDetail] = useState<QueueObservation | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [correctOpen, setCorrectOpen] = useState(false);
  const [correctCrop, setCorrectCrop] = useState("");
  const [correctDisease, setCorrectDisease] = useState("");
  const [taskCreated, setTaskCreated] = useState("");

  const load = async (id: string) => {
    if (!id) { setLoading(false); return; }
    setLoading(true);
    setError("");
    try {
      setDetail(await demoBackend<QueueObservation>(`/api/agro/observations/${encodeURIComponent(id)}`));
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setNotice("");
    setCorrectOpen(false);
    setTaskCreated("");
    void load(selectedObs);
  }, [selectedObs]);

  useEffect(() => {
    if (selectedObs && observations.some((item) => item.observation_id === selectedObs)) return;
    setSelectedObs(observations[0]?.observation_id || "");
  }, [selectedObs, observations]);

  if (!observations.length) {
    return <Notice tone="warn">Наблюдения ещё не подготовлены. Сбросьте демонстрацию, чтобы восстановить исходный профиль.</Notice>;
  }

  const currentSummary = observations.find((item) => item.observation_id === selectedObs);
  const material = currentSummary ? catalogMaterials.find((item) => item.id === currentSummary.material_id) : undefined;
  const evidence = detail?.evidence;
  const assessment = evidence?.assessment;
  const quality = assessment?.quality || evidence?.source_quality;
  const domain = assessment?.applicability?.domain;
  const history = detail?.history || [];
  const limitations = Array.from(new Set([
    ...(assessment?.reasons || []),
    ...(assessment?.applicability?.reasons || []),
    assessment?.applicability?.note || "",
    domain?.not_intended ? `Не предназначено: ${domain.not_intended}` : "",
    "Прогноз модели — предположение, а не диагноз. Нужна проверка специалистом.",
  ].filter(Boolean)));

  const review = async (action: "confirm" | "correct" | "defer") => {
    if (!detail) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const payload: Record<string, string> = {
        action,
        reviewer: "Учебный агроном",
        note: "Учебное действие в демонстрационном профиле; исправления не обучают production-модели автоматически.",
      };
      if (action === "correct") {
        if (!correctCrop.trim() || !correctDisease.trim()) {
          setError("Укажите культуру и болезнь для исправления.");
          setBusy(false);
          return;
        }
        payload.crop = correctCrop.trim();
        payload.disease = correctDisease.trim();
      }
      await demoBackend(`/api/intelligence/queue/${encodeURIComponent(`agro:${detail.id}`)}/action`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      await load(detail.id);
      setCorrectOpen(false);
      setNotice(action === "confirm" ? "Наблюдение подтверждено — создана запись в истории." : action === "correct" ? "Наблюдение исправлено — исправленная метка доступна в экспорте." : "Наблюдение отложено до дополнительной проверки.");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const createTask = async () => {
    if (!detail) return;
    setBusy(true);
    setError("");
    try {
      const response = await demoBackend<{ task: { id: string; title: string } }>("/api/tasks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: `Проверить наблюдение: ${detail.corrected_crop || detail.crop} · ${detail.corrected_disease || detail.disease}`,
          description: "Учебная задача создана из сценария Evidence; проверьте исходник и примите решение.",
          kind: "review",
          field_id: detail.field_id || currentSummary?.field || "",
          project_id: summary.project_id || "",
          priority: 1,
          source_kind: "observation",
          source_id: detail.id,
        }),
      });
      setTaskCreated(response.task?.id || "");
      setNotice(`Учебная задача создана: ${response.task?.title || response.task?.id}`);
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="demo-evidence">
      <div className="demo-evidence-switch">
        <span className="demo-eyebrow mono">Проверяемость · {observations.length} учебных наблюдений</span>
        <div className="demo-evidence-list">
          {observations.map((item) => {
            const mat = catalogMaterials.find((entry) => entry.id === item.material_id);
            return (
              <button
                key={item.observation_id}
                type="button"
                className={item.observation_id === selectedObs ? "is-active" : ""}
                onClick={() => setSelectedObs(item.observation_id)}
              >
                <b>{mat?.title || item.material_id}</b>
                <small>{item.crop} · {item.disease}</small>
              </button>
            );
          })}
        </div>
      </div>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      {loading && !detail ? <LoadingBlock label="Открываем наблюдение…" /> : null}
      {detail ? (
        <div className="demo-evidence-grid">
          <div className="demo-evidence-media">
            <div className="demo-media-frame">
              <img src={detail.image_url || (currentSummary ? demoMaterialUrl(currentSummary.material_id) : "")} alt={material?.title || "Наблюдение"} />
            </div>
            <dl className="demo-meta-list">
              <div><dt>Наблюдение</dt><dd className="mono">{detail.id}</dd></div>
              <div><dt>Материал</dt><dd>{material?.title || currentSummary?.material_id}</dd></div>
              <div><dt>Метка открытого датасета</dt><dd>{material?.true_class || "—"}</dd></div>
              <div><dt>SHA-256 изображения</dt><dd className="mono demo-hash">{detail.image_sha256 || material?.sha256 || "—"}</dd></div>
              <div><dt>Статус проверки</dt><dd>{detail.review_status}{detail.reviewer ? ` · ${detail.reviewer}` : ""}</dd></div>
            </dl>
            <p className="demo-note">Метка датасета приведена для учебного сопоставления; это не независимый научный тест и не разметка реального поля.</p>
          </div>
          <div className="demo-evidence-body">
            <section className="demo-panel">
              <div className="demo-panel-head">
                <h3>Прогноз модели</h3>
                <span className={`demo-chip ${detail.review_status === "confirmed" || detail.review_status === "corrected" ? "is-ok" : "is-warn"}`}>
                  {detail.review_status === "confirmed" ? "подтверждено" : detail.review_status === "corrected" ? "исправлено" : detail.review_status === "pending" ? "ожидает проверки" : detail.review_status}
                </span>
              </div>
              <div className="demo-metrics-row">
                <div><span>Культура</span><b>{detail.crop}</b></div>
                <div><span>Состояние</span><b>{detail.disease}</b></div>
                <div><span>Уверенность</span><b>{pct(detail.confidence, 1)}</b></div>
                <div><span>Evidence</span><b>{evidence?.label || evidence?.state || "—"}</b></div>
              </div>
              {detail.review_status === "corrected" ? (
                <Notice tone="ok">Исправленный результат специалиста: <b>{detail.corrected_crop} · {detail.corrected_disease}</b>. Исходный прогноз модели сохранён в истории.</Notice>
              ) : null}
              <div className="demo-evidence-columns">
                <div>
                  <h4>Качество и уверенность</h4>
                  <ul className="demo-notes">
                    {quality ? (
                      <li>
                        Качество: {qualityText(quality)}
                        {"score" in quality && typeof quality.score === "number" ? ` · оценка ${num(quality.score, 2)}` : ""}
                        {qualityLevel(quality) ? ` · ${qualityLevel(quality)}` : ""}
                      </li>
                    ) : <li>Качество кадра не оценено.</li>}
                    {assessment?.confidence?.calibrated != null ? <li>Калибровка уверенности: {assessment.confidence.calibrated ? "применена (temperature scaling)" : "не применялась"}</li> : null}
                    {assessment?.confidence?.guidance?.title ? <li>{assessment.confidence.guidance.title}: {assessment.confidence.guidance.summary}</li> : null}
                    {assessment?.recommended_action ? <li>Рекомендуемое действие: {assessment.recommended_action}</li> : null}
                  </ul>
                </div>
                <div>
                  <h4>Ограничения и применимость</h4>
                  <ul className="demo-notes">
                    {limitations.slice(0, 6).map((line) => <li key={line}>{line}</li>)}
                  </ul>
                </div>
              </div>
            </section>
            <section className="demo-panel">
              <div className="demo-panel-head"><h3>Действие специалиста</h3></div>
              <div className="demo-review-actions">
                <button type="button" className="k2-btn is-small" disabled={busy} onClick={() => void review("confirm")}>Подтвердить прогноз</button>
                <button type="button" className="k2-btn is-small" disabled={busy} onClick={() => { setCorrectOpen((value) => !value); setCorrectCrop(detail.corrected_crop || detail.crop); setCorrectDisease(detail.corrected_disease || detail.disease); }}>Исправить</button>
                <button type="button" className="k2-btn is-ghost is-small" disabled={busy} onClick={() => void review("defer")}>Отложить</button>
                <button type="button" className="k2-btn is-ghost is-small" disabled={busy} onClick={() => void createTask()}>Создать задачу</button>
              </div>
              {correctOpen ? (
                <div className="demo-correct-form">
                  <label className="k2-field"><span>Культура</span><input value={correctCrop} onChange={(event) => setCorrectCrop(event.target.value)} /></label>
                  <label className="k2-field"><span>Болезнь / состояние</span><input value={correctDisease} onChange={(event) => setCorrectDisease(event.target.value)} /></label>
                  <button type="button" className="k2-btn is-primary is-small" disabled={busy} onClick={() => void review("correct")}>Сохранить исправление</button>
                </div>
              ) : null}
              {taskCreated ? <p className="demo-note">Задача <span className="mono">{taskCreated}</span> появилась в разделе «Задачи» демо-профиля.</p> : null}
              <div className="demo-export-row">
                <a className="k2-btn is-ghost is-small" href={demoBackendUrl("/api/agro/training/export?format=csv")}>Экспорт исправленной разметки · CSV</a>
                <a className="k2-btn is-ghost is-small" href={demoBackendUrl("/api/agro/training/export?format=jsonl")}>JSONL</a>
              </div>
              <p className="demo-note">Учебные исправления хранятся только в изолированном демо-профиле и не используются для автоматического обучения production-моделей.</p>
            </section>
            <section className="demo-panel">
              <div className="demo-panel-head"><h3>История проверки</h3></div>
              {history.length ? (
                <ul className="demo-history-list">
                  {history.map((entry, index) => (
                    <li key={index}>
                      <b>{entry.decision === "confirm" ? "Подтверждено" : entry.decision === "correct" ? "Исправлено" : entry.decision === "defer" ? "Отложено" : entry.decision === "needs_survey" ? "Нужно обследование" : entry.decision}</b>
                      {entry.crop || entry.disease ? <span> · {entry.crop} {entry.disease}</span> : null}
                      <small>{entry.reviewer || "—"} · {entry.created_at || ""} {entry.note ? `· ${entry.note}` : ""}</small>
                    </li>
                  ))}
                </ul>
              ) : <p className="demo-note">Решений пока нет — подтвердите, исправьте или отложите наблюдение.</p>}
            </section>
          </div>
        </div>
      ) : null}
    </div>
  );
}
