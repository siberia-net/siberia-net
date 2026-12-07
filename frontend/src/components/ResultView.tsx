import { useState, type CSSProperties } from "react";
import type { Analysis } from "../lib/api";
import { CATEGORY_RU, STATUS_RU, percent, shortDate } from "../lib/format";
import { CompareSlider } from "./CompareSlider";
import { LayerToggle } from "./LayerToggle";
import type { LayerMode } from "../lib/layers";

type Components = {
  classification?: { probability?: number; threshold?: number; model_id?: string };
  fire_smoke?: {
    probabilities?: Record<string, number>;
    confidence?: number;
    model_id?: string;
    license?: string;
  };
  localization?: {
    boxes?: number;
    model_id?: string;
    metrics?: { test_public?: { AP50?: Record<string, number> } };
  };
  quality?: { score?: number; status?: string };
  vegetation?: { vegetation_fraction?: number; semantic_fraction?: number | null };
  uncertainty?: { score?: number; level?: string };
  decision?: { uncertain?: boolean; rule?: string };
};

const PROBABILITY_LABELS: Record<string, string> = {
  none: "Без признаков",
  fire: "Огонь",
  smoke: "Дым",
  fire_and_smoke: "Огонь и дым",
};

function resultTitle(category: string): string {
  if (category === "fire_and_smoke") return "Огонь и дым";
  return CATEGORY_RU[category] || category;
}

function Media({ analysis, initialLayer }: { analysis: Analysis; initialLayer?: LayerMode }) {
  const [mode, setMode] = useState<LayerMode>(() => {
    if (initialLayer === "vegetation" && analysis.mask_url) return "vegetation";
    if (initialLayer === "frames" && analysis.annotation_url) return "frames";
    return analysis.annotation_url ? "frames" : "original";
  });
  const hasMask = Boolean(analysis.mask_url);
  const ratio = analysis.width > 0 && analysis.height > 0 ? analysis.width / analysis.height : 4 / 3;
  const disabledModes: LayerMode[] = [];
  if (!analysis.annotation_url) disabledModes.push("frames");
  if (!hasMask) disabledModes.push("vegetation");

  return (
    <div className="result-media optical-controls">
      <LayerToggle
        value={mode}
        onChange={setMode}
        label="Слои результата"
        disabledModes={disabledModes}
      />
      <div className="result-image-stage" style={{ "--result-ratio": ratio } as CSSProperties}>
        <div className="result-base compare-media" aria-hidden={mode !== "original"}>
          <img src={analysis.image_url} alt="Исходный кадр" />
        </div>
        {analysis.annotation_url && (
          <div className={`result-pane${mode === "frames" ? " is-active" : ""}`} inert={mode !== "frames"} aria-hidden={mode !== "frames"}>
            <CompareSlider
              before={analysis.image_url || ""}
              after={analysis.annotation_url}
              altBefore="Исходный кадр"
              altAfter="Кадр с рамками найденных областей"
              beforeLabel="Оригинал"
              afterLabel="Рамки"
              initial={48}
            />
          </div>
        )}
        {analysis.mask_url && (
          <div className={`result-pane result-mask compare-media${mode === "vegetation" ? " is-active" : ""}`} inert={mode !== "vegetation"} aria-hidden={mode !== "vegetation"}>
            <img src={analysis.mask_url} alt="Слой растительности по RGB-индексам" />
          </div>
        )}
      </div>
      {(!analysis.annotation_url || !hasMask) && (
        <div className="result-layer-notes mono muted">
          {!analysis.annotation_url && <span>Рамок нет</span>}
          {!hasMask && <span>Слой растительности недоступен</span>}
        </div>
      )}
    </div>
  );
}

export function ResultView({
  analysis,
  source,
  onReset,
  initialLayer,
}: {
  analysis: Analysis;
  source: string;
  onReset: () => void;
  initialLayer?: LayerMode;
}) {
  const [copied, setCopied] = useState(false);
  const components = (analysis.components || {}) as Components;
  const probabilities = components.fire_smoke?.probabilities || {};
  const probabilityEntries = Object.entries(probabilities);
  const detections = analysis.detections || [];
  const qualityScore = components.quality?.score;
  const vegetationFraction = components.vegetation?.vegetation_fraction;
  const uncertainty = components.uncertainty;
  const decision = components.decision;
  const ap50 = components.localization?.metrics?.test_public?.AP50;

  const copyId = async () => {
    try {
      await navigator.clipboard.writeText(analysis.analysis_id);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  };

  return (
    <article className="result-view" aria-live="polite">
      {analysis.degraded && (
        <div className="error-box" style={{ marginBottom: 18 }} role="status">
          <b>Ограниченный режим.</b>{" "}
          {analysis.degraded_note || "Часть моделей недоступна; показан результат доступного анализа."}
        </div>
      )}
      <header className="result-head result-overview">
        <h1 tabIndex={-1}>{resultTitle(analysis.category)}</h1>
        <div className="result-score">
          <b>{percent(analysis.confidence, 1)}</b>
          <span>Уверенность классификатора</span>
        </div>
      </header>

      <Media analysis={analysis} initialLayer={initialLayer} />

      <div className="result-photo-footer">
        <span className="result-photo-source" title={source}>{source || "Загрузка"} · {analysis.width} × {analysis.height}</span>
        <div className="result-actions" aria-label="Действия с результатом" role="group">
          {analysis.pdf_url && (
            <a className="btn btn-primary" href={analysis.pdf_url} download aria-label="Скачать PDF">PDF</a>
          )}
          {analysis.json_url && (
            <a className="btn" href={analysis.json_url} download aria-label="Скачать JSON">JSON</a>
          )}
          <button type="button" className="btn" onClick={onReset}>Новый кадр</button>
        </div>
      </div>

      <div className="limits result-reading-note">
        <p>Классификатор оценивает весь кадр. Отдельный детектор рисует рамки.</p>
        <p>Отсутствие сигнала не доказывает отсутствие пожара.</p>
      </div>

      <details className="result-dossier">
        <summary>Подробности и модели</summary>
        <div className="result-sub">
          <span>Статус: <b>{STATUS_RU[analysis.status] || analysis.status}</b></span>
          <span>Время: <b>{shortDate(analysis.created_at)}</b></span>
        </div>

        <dl className="result-grid">
          <div className="fact">
            <dt>Модель кадра</dt>
            <dd>
              {analysis.model.model_id || "—"}
              <small>{analysis.model.runtime || "локальный runtime"}</small>
            </dd>
          </div>
          <div className="fact">
            <dt>Качество изображения</dt>
            <dd>
              {percent(qualityScore, 0)}
              <small>{components.quality?.status || "эвристика резкости и контраста"}</small>
            </dd>
          </div>
          <div className="fact">
            <dt>Растительность</dt>
            <dd>
              {percent(vegetationFraction, 1)}
              <small>RGB-индексы, не NDVI и не агродиагноз</small>
            </dd>
          </div>
        </dl>

        {probabilityEntries.length > 0 && (
          <section className="detail-block expert-only" aria-labelledby="probabilities-title">
            <div className="detail-head">
              <h2 id="probabilities-title">Распределение fire/smoke</h2>
              <span>{components.fire_smoke?.model_id || "4-class ViT"}</span>
            </div>
            <div className="prob-list">
              {probabilityEntries.map(([key, value]) => (
                <div className="prob" key={key}>
                  <span className="muted">{PROBABILITY_LABELS[key] || key}</span>
                  <span className="bar">
                    <i style={{ width: `${Math.max(1, value * 100)}%` }} />
                  </span>
                  <span className="num">{percent(value, 1)}</span>
                </div>
              ))}
            </div>
          </section>
        )}

        <section className="detail-block" aria-labelledby="detections-title">
          <div className="detail-head">
            <h2 id="detections-title">Найденные области</h2>
            <span>{detections.length ? `${detections.length} · уверенность детектора` : "рамок нет"}</span>
          </div>
          {detections.length === 0 ? (
            <p className="muted" style={{ fontSize: 12, margin: 0 }}>
              Отсутствие рамки не доказывает отсутствие пожара: классификатор оценивает
              кадр целиком, а локальный детектор имеет ограничения.
            </p>
          ) : (
            <div className="det-list">
              {detections.map((detection, index) => (
                <div className="det" key={`${detection.class_name}-${index}`}>
                  <span>
                    <b>{CATEGORY_RU[detection.class_name] || detection.class_name}</b> ·{" "}
                    {Math.round(detection.x1)}, {Math.round(detection.y1)} →{" "}
                    {Math.round(detection.x2)}, {Math.round(detection.y2)}
                  </span>
                  <span>{percent(detection.confidence, 1)}</span>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="detail-block expert-only" aria-labelledby="uncertainty-title">
          <div className="detail-head">
            <h2 id="uncertainty-title">Неопределённость и решение</h2>
            <span>{components.decision?.uncertain ? "нужна проверка" : "решение модели"}</span>
          </div>
          <div className="prob-list">
            <div className="prob">
              <span className="muted">Оценка неопределённости</span>
              <span className="bar">
                <i
                  style={{
                    width: `${Math.max(1, (uncertainty?.score ?? 0) * 100)}%`,
                    background: "var(--steel)",
                  }}
                />
              </span>
              <span className="num">
                {percent(uncertainty?.score, 0)} / {uncertainty?.level || "—"}
              </span>
            </div>
            {ap50 && (
              <div className="det" style={{ marginTop: 8 }}>
                <span>
                  Детектор · AP50 public: fire {ap50.fire?.toFixed(2) ?? "—"}, smoke{" "}
                  {ap50.smoke?.toFixed(2) ?? "—"}
                </span>
                <span>учебная модель</span>
              </div>
            )}
          </div>
          {decision?.rule && (
            <p className="muted" style={{ fontSize: 11, lineHeight: 1.55, marginBottom: 0 }}>
              {decision.rule}
            </p>
          )}
        </section>

        <details className="limits-details">
          <summary>Технические ограничения</summary>
          <ul className="warnings">
            {Array.from(new Set([...analysis.warnings, ...analysis.limitations])).map(
              (warning, index) => <li key={index}>{warning}</li>,
            )}
          </ul>
        </details>
        <button type="button" className="btn result-copy-id" onClick={copyId}>
          {copied ? "ID скопирован" : "Скопировать ID"}
        </button>

        <div className="result-source">
          {analysis.analysis_id} · sha256 {analysis.image_sha256.slice(0, 24)} ·{" "}
          {analysis.model.license || "license unknown"} · изображение не отправлялось в облако
        </div>
      </details>
    </article>
  );
}
