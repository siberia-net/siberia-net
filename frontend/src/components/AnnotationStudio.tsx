import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import {
  getAnnotation,
  getAnnotationVersions,
  restoreAnnotationVersion,
  saveAnnotation,
  type AnnotationDocument,
  type AnnotationPayload,
  type AnnotationShape,
  type AnnotationVersion,
} from "../lib/api";
import { shortDate } from "../lib/format";

type FrameOption = {
  analysis_id?: string | null;
  source_name: string;
  series_name?: string;
  summary?: { image_url?: string; thumb_url?: string } | null;
};

type Tool = "select" | "rect" | "line" | "text";

type Drag = {
  mode: "draw" | "move" | "resize";
  start: { x: number; y: number };
  before: AnnotationShape[];
  id?: string;
  handle?: string;
  origin?: AnnotationShape;
};

const COLORS = ["#f2b84b", "#e8776a", "#7fc8a9", "#8ab4f8", "#d7a8f5", "#f3efe8"];

function clamp(value: number): number {
  return Math.max(0, Math.min(1, value));
}

function uid(): string {
  return Math.random().toString(36).slice(2, 10);
}

function textDiff(left: string[], right: string[]): { added: string[]; removed: string[] } {
  const a = new Set(left);
  const b = new Set(right);
  return {
    added: right.filter((item) => !a.has(item)),
    removed: left.filter((item) => !b.has(item)),
  };
}

export function AnnotationStudio({
  ready,
  initialAnalysisId,
  onNotice,
}: {
  ready: FrameOption[];
  initialAnalysisId?: string | null;
  onNotice?: (message: string) => void;
}) {
  const [selectedId, setSelectedId] = useState(
    initialAnalysisId || ready.find((item) => item.analysis_id)?.analysis_id || "",
  );
  const [doc, setDoc] = useState<AnnotationDocument | null>(null);
  const [shapes, setShapes] = useState<AnnotationShape[]>([]);
  const [history, setHistory] = useState<AnnotationShape[][]>([]);
  const [redo, setRedo] = useState<AnnotationShape[][]>([]);
  const [tool, setTool] = useState<Tool>("select");
  const [color, setColor] = useState(COLORS[0]);
  const [lineWidth, setLineWidth] = useState(4);
  const [fontSize, setFontSize] = useState(28);
  const [text, setText] = useState("");
  const [selectedShape, setSelectedShape] = useState<string | null>(null);
  const [draft, setDraft] = useState<AnnotationShape | null>(null);
  const [zoom, setZoom] = useState(100);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [versions, setVersions] = useState<AnnotationVersion[]>([]);
  const [compareVersion, setCompareVersion] = useState<string | null>(null);
  const [comparePos, setComparePos] = useState(50);
  const [note, setNote] = useState("");
  const drag = useRef<Drag | null>(null);
  const svg = useRef<SVGSVGElement | null>(null);

  const frame = useMemo(
    () => ready.find((item) => item.analysis_id === selectedId) || null,
    [ready, selectedId],
  );
  const width = doc?.width || 1600;
  const height = doc?.height || 900;
  const selected = shapes.find((shape) => shape.id === selectedShape) || null;
  const currentTexts = shapes.filter((shape) => shape.type === "text").map((shape) => shape.text);
  const comparedVersion = versions.find((version) => version.id === compareVersion) || null;
  const diff = comparedVersion ? textDiff(comparedVersion.texts, currentTexts) : null;

  useEffect(() => {
    if (!selectedId) {
      const first = ready.find((item) => item.analysis_id)?.analysis_id || "";
      if (first) setSelectedId(first);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError("");
    setCompareVersion(null);
    Promise.all([getAnnotation(selectedId), getAnnotationVersions(selectedId)])
      .then(([document, historyData]) => {
        if (cancelled) return;
        setDoc(document);
        setShapes(document.payload.shapes || []);
        setHistory([]);
        setRedo([]);
        setSelectedShape(null);
        setVersions(historyData.items);
        setStatus(document.exists ? "Загружена сохранённая разметка" : "Новый документ");
      })
      .catch((exc) => {
        if (!cancelled) setError(String(exc));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, ready]);

  function pushHistory(before: AnnotationShape[]) {
    setHistory((stack) => [...stack.slice(-39), before]);
    setRedo([]);
  }

  function commit(next: AnnotationShape[], before = shapes) {
    setShapes(next);
    pushHistory(before);
    setStatus("Есть несохранённые изменения");
  }

  function point(event: ReactPointerEvent<SVGSVGElement> | ReactPointerEvent<SVGElement>) {
    const target = svg.current;
    if (!target) return { x: 0, y: 0 };
    const rect = target.getBoundingClientRect();
    return {
      x: clamp((event.clientX - rect.left) / Math.max(rect.width, 1)),
      y: clamp((event.clientY - rect.top) / Math.max(rect.height, 1)),
    };
  }

  function startDraw(event: ReactPointerEvent<SVGSVGElement>) {
    if (!doc) return;
    if (tool === "select") {
      setSelectedShape(null);
      return;
    }
    const at = point(event);
    if (tool === "text") {
      const value = text.trim();
      if (!value) {
        setError("Введите текст комментария в поле над холстом.");
        return;
      }
      const shape: AnnotationShape = {
        id: uid(),
        type: "text",
        x: at.x,
        y: at.y,
        text: value.slice(0, 500),
        color,
        font: fontSize,
      };
      commit([...shapes, shape]);
      setSelectedShape(shape.id);
      setStatus("Комментарий добавлен");
      return;
    }
    svg.current?.setPointerCapture(event.pointerId);
    const id = uid();
    drag.current = {
      mode: "draw",
      start: at,
      before: shapes,
      id,
    };
    setDraft(
      tool === "rect"
        ? { id, type: "rect", x: at.x, y: at.y, w: 0, h: 0, color, width: lineWidth }
        : { id, type: "line", x1: at.x, y1: at.y, x2: at.x, y2: at.y, color, width: lineWidth },
    );
  }

  function startMove(event: ReactPointerEvent<SVGElement>, shape: AnnotationShape) {
    if (tool !== "select" || !doc) return;
    event.stopPropagation();
    setSelectedShape(shape.id);
    svg.current?.setPointerCapture(event.pointerId);
    drag.current = {
      mode: "move",
      start: point(event),
      before: shapes,
      id: shape.id,
      origin: shape,
    };
  }

  function startResize(event: ReactPointerEvent<SVGElement>, shape: AnnotationShape, handle: string) {
    if (shape.type !== "rect" || tool !== "select") return;
    event.stopPropagation();
    setSelectedShape(shape.id);
    svg.current?.setPointerCapture(event.pointerId);
    drag.current = {
      mode: "resize",
      start: point(event),
      before: shapes,
      id: shape.id,
      handle,
      origin: shape,
    };
  }

  function move(event: ReactPointerEvent<SVGSVGElement>) {
    const active = drag.current;
    if (!active) return;
    const at = point(event);
    if (active.mode === "draw" && active.id) {
      const dx = at.x - active.start.x;
      const dy = at.y - active.start.y;
      setDraft((current) => {
        if (!current) return current;
        if (current.type === "rect") {
          return {
            ...current,
            x: dx < 0 ? at.x : active.start.x,
            y: dy < 0 ? at.y : active.start.y,
            w: Math.abs(dx),
            h: Math.abs(dy),
          };
        }
        if (current.type === "line") {
          return { ...current, x2: at.x, y2: at.y };
        }
        return current;
      });
      return;
    }
    const origin = active.origin;
    if (!active.id || !origin) return;
    const dx = at.x - active.start.x;
    const dy = at.y - active.start.y;
    setShapes((current) =>
      current.map((shape) => {
        if (shape.id !== active.id) return shape;
        if (active.mode === "move") {
          if (origin.type === "rect") {
            const x = clamp(origin.x + dx);
            const y = clamp(origin.y + dy);
            return {
              ...shape,
              x,
              y,
              w: Math.max(0.01, Math.min(origin.w, 1 - x)),
              h: Math.max(0.01, Math.min(origin.h, 1 - y)),
            };
          }
          if (origin.type === "line") {
            return {
              ...shape,
              x1: clamp(origin.x1 + dx),
              y1: clamp(origin.y1 + dy),
              x2: clamp(origin.x2 + dx),
              y2: clamp(origin.y2 + dy),
            };
          }
          if (origin.type === "text") {
            return {
              ...shape,
              x: clamp(origin.x + dx),
              y: clamp(origin.y + dy),
            };
          }
        }
        if (active.mode === "resize" && origin.type === "rect" && shape.type === "rect") {
          const handle = active.handle || "se";
          let { x, y, w, h } = origin;
          if (handle.includes("e")) w = clamp(origin.x + origin.w + dx) - x;
          if (handle.includes("s")) h = clamp(origin.y + origin.h + dy) - y;
          if (handle.includes("w")) {
            x = clamp(origin.x + dx);
            w = origin.x + origin.w - x;
          }
          if (handle.includes("n")) {
            y = clamp(origin.y + dy);
            h = origin.y + origin.h - y;
          }
          return { ...shape, x: clamp(x), y: clamp(y), w: Math.max(0.01, w), h: Math.max(0.01, h) };
        }
        return shape;
      }),
    );
  }

  function finish(event: ReactPointerEvent<SVGSVGElement>) {
    const active = drag.current;
    if (!active) return;
    drag.current = null;
    const currentDraft = draft;
    if (active.mode === "draw" && currentDraft) {
      let tiny = true;
      if (currentDraft.type === "rect") {
        tiny = currentDraft.w < 0.006 || currentDraft.h < 0.006;
      } else if (currentDraft.type === "line") {
        tiny = Math.hypot(currentDraft.x2 - currentDraft.x1, currentDraft.y2 - currentDraft.y1) < 0.01;
      }
      if (!tiny) {
        commit([...active.before, currentDraft], active.before);
        setSelectedShape(currentDraft.id);
        setStatus("Пометка добавлена");
      }
      setDraft(null);
    } else if (active.mode === "move" || active.mode === "resize") {
      pushHistory(active.before);
      setStatus("Пометка изменена");
    }
    try {
      svg.current?.releasePointerCapture(event.pointerId);
    } catch {
      // pointer capture may be released automatically
    }
  }

  function undo() {
    setHistory((stack) => {
      if (!stack.length) return stack;
      const previous = stack[stack.length - 1];
      setRedo((forward) => [...forward, shapes]);
      setShapes(previous);
      setSelectedShape(null);
      setStatus("Действие отменено");
      return stack.slice(0, -1);
    });
  }

  function redoLast() {
    setRedo((stack) => {
      if (!stack.length) return stack;
      const next = stack[stack.length - 1];
      setHistory((back) => [...back, shapes]);
      setShapes(next);
      setSelectedShape(null);
      setStatus("Действие повторено");
      return stack.slice(0, -1);
    });
  }

  function removeSelected() {
    if (!selectedShape) return;
    commit(shapes.filter((shape) => shape.id !== selectedShape));
    setSelectedShape(null);
  }

  function updateSelected(patch: Partial<AnnotationShape>) {
    if (!selectedShape) return;
    const next = shapes.map((shape) =>
      shape.id === selectedShape ? ({ ...shape, ...patch } as AnnotationShape) : shape,
    );
    commit(next);
  }

  async function save() {
    if (!doc) return;
    setLoading(true);
    setError("");
    try {
      const payload: AnnotationPayload = { version: 1, width, height, shapes };
      const saved = await saveAnnotation(selectedId, payload, note, frame?.source_name || doc.source_id);
      setDoc(saved);
      setShapes(saved.payload.shapes);
      setHistory([]);
      setRedo([]);
      setStatus(`Сохранено ${new Date().toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}`);
      const historyData = await getAnnotationVersions(selectedId);
      setVersions(historyData.items);
      setNote("");
      onNotice?.("Разметка сохранена.");
    } catch (exc) {
      setError(String(exc));
    } finally {
      setLoading(false);
    }
  }

  async function restore(versionId: string) {
    setLoading(true);
    try {
      const restored = await restoreAnnotationVersion(versionId);
      setDoc(restored);
      setShapes(restored.payload.shapes);
      setHistory([]);
      setRedo([]);
      setStatus("Версия восстановлена");
      const historyData = await getAnnotationVersions(selectedId);
      setVersions(historyData.items);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return;
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
        event.preventDefault();
        if (event.shiftKey) redoLast();
        else undo();
      } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "y") {
        event.preventDefault();
        redoLast();
      } else if (event.key === "Delete" || event.key === "Backspace") {
        if (selectedShape) {
          event.preventDefault();
          removeSelected();
        }
      } else if (event.key === "Escape") {
        setTool("select");
        setDraft(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  if (!ready.length) {
    return (
      <section className="workspace-section">
        <div className="workspace-empty">
          <h3>Нет готовых кадров</h3>
          <p>Дождитесь обработки снимков в проекте — затем откройте разметку.</p>
        </div>
      </section>
    );
  }

  return (
    <section className="workspace-section annotation-studio" aria-labelledby="annotation-title">
      <div className="workspace-section-head">
        <div>
          <h2 id="annotation-title">Разметка материалов</h2>
          <p>Ручные области, линии и комментарии для отчёта. Результат модели не меняется.</p>
        </div>
        <div className="annotation-doc-picker">
          <label>
            Кадр
            <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>
              {ready.map((item) => (
                <option key={item.analysis_id} value={item.analysis_id || ""}>
                  {item.source_name}{item.series_name ? ` · ${item.series_name}` : ""}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {error && (
        <p className="workspace-alert" role="alert">
          {error}
          <button type="button" onClick={() => setError("")}>Закрыть</button>
        </p>
      )}

      <div className="annotation-toolbar" role="toolbar" aria-label="Инструменты разметки">
        <div className="annotation-tools">
          {(
            [
              ["select", "Выбор"],
              ["rect", "Область"],
              ["line", "Линия"],
              ["text", "Текст"],
            ] as Array<[Tool, string]>
          ).map(([value, label]) => (
            <button
              key={value}
              type="button"
              className={tool === value ? "is-active" : ""}
              onClick={() => setTool(value)}
              aria-pressed={tool === value}
            >
              {label}
            </button>
          ))}
        </div>
        <label className="annotation-color">
          Цвет
          <input
            type="color"
            value={color}
            onChange={(event) => {
              setColor(event.target.value);
              if (selected) updateSelected({ color: event.target.value });
            }}
          />
        </label>
        <label>
          Толщина
          <select
            value={lineWidth}
            onChange={(event) => {
              const value = Number(event.target.value);
              setLineWidth(value);
              if (selected && selected.type !== "text") updateSelected({ width: value });
            }}
          >
            {[2, 3, 4, 6, 8, 10].map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        {tool === "text" && (
          <>
            <label>
              Размер
              <select
                value={fontSize}
                onChange={(event) => setFontSize(Number(event.target.value))}
              >
                {[18, 24, 28, 36, 48].map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </label>
            <input
              className="annotation-text-input"
              value={text}
              maxLength={500}
              onChange={(event) => setText(event.target.value)}
              placeholder="Текст комментария, затем щёлкните по кадру"
            />
          </>
        )}
        <span className="annotation-spacer" />
        <button type="button" onClick={undo} disabled={!history.length}>Отменить</button>
        <button type="button" onClick={redoLast} disabled={!redo.length}>Повторить</button>
        <button type="button" onClick={removeSelected} disabled={!selectedShape}>Удалить</button>
        <div className="annotation-zoom">
          <button type="button" onClick={() => setZoom((value) => Math.max(25, value - 25))} aria-label="Уменьшить">−</button>
          <span>{zoom}%</span>
          <button type="button" onClick={() => setZoom((value) => Math.min(300, value + 25))} aria-label="Увеличить">+</button>
          <button type="button" onClick={() => setZoom(100)}>100%</button>
        </div>
      </div>

      <div className="annotation-workspace">
        <div className="annotation-scroll">
          {loading && !doc ? (
            <div className="annotation-loading">Открываем кадр…</div>
          ) : doc ? (
            <div
              className="annotation-stage"
              style={{ width: `${zoom}%`, aspectRatio: `${width} / ${height}` }}
            >
              <img src={doc.image_url} alt={frame?.source_name || doc.source_id} draggable={false} />
              <svg
                ref={svg}
                viewBox={`0 0 ${width} ${height}`}
                preserveAspectRatio="none"
                className={`annotation-canvas is-${tool}`}
                onPointerDown={startDraw}
                onPointerMove={move}
                onPointerUp={finish}
                onPointerCancel={finish}
              >
                {shapes.map((shape) => {
                  const active = shape.id === selectedShape;
                  if (shape.type === "rect") {
                    return (
                      <rect
                        key={shape.id}
                        data-shape={shape.id}
                        x={shape.x * width}
                        y={shape.y * height}
                        width={shape.w * width}
                        height={shape.h * height}
                        fill={active ? `${shape.color}22` : "transparent"}
                        stroke={shape.color}
                        strokeWidth={Math.max(2, shape.width * width / 1000)}
                        onPointerDown={(event) => startMove(event, shape)}
                        className="annotation-shape"
                      />
                    );
                  }
                  if (shape.type === "line") {
                    return (
                      <line
                        key={shape.id}
                        data-shape={shape.id}
                        x1={shape.x1 * width}
                        y1={shape.y1 * height}
                        x2={shape.x2 * width}
                        y2={shape.y2 * height}
                        stroke={shape.color}
                        strokeWidth={Math.max(2, shape.width * width / 1000)}
                        onPointerDown={(event) => startMove(event, shape)}
                        className="annotation-shape"
                      />
                    );
                  }
                  return (
                    <text
                      key={shape.id}
                      data-shape={shape.id}
                      x={shape.x * width}
                      y={shape.y * height + shape.font * height / 1000}
                      fill={shape.color}
                      stroke="#101014"
                      strokeWidth={Math.max(1, 2 * width / 1000)}
                      paintOrder="stroke"
                      fontSize={shape.font * height / 1000}
                      fontFamily="IBM Plex Sans, sans-serif"
                      onPointerDown={(event) => startMove(event, shape)}
                      className="annotation-shape"
                    >
                      {shape.text}
                    </text>
                  );
                })}
                {draft?.type === "rect" && (
                  <rect
                    x={draft.x * width}
                    y={draft.y * height}
                    width={draft.w * width}
                    height={draft.h * height}
                    fill={`${draft.color}22`}
                    stroke={draft.color}
                    strokeDasharray="8 5"
                    strokeWidth={Math.max(2, draft.width * width / 1000)}
                  />
                )}
                {draft?.type === "line" && (
                  <line
                    x1={draft.x1 * width}
                    y1={draft.y1 * height}
                    x2={draft.x2 * width}
                    y2={draft.y2 * height}
                    stroke={draft.color}
                    strokeDasharray="8 5"
                    strokeWidth={Math.max(2, draft.width * width / 1000)}
                  />
                )}
                {selected?.type === "rect" &&
                  [
                    ["nw", selected.x, selected.y],
                    ["ne", selected.x + selected.w, selected.y],
                    ["sw", selected.x, selected.y + selected.h],
                    ["se", selected.x + selected.w, selected.y + selected.h],
                  ].map(([handle, x, y]) => (
                    <rect
                      key={String(handle)}
                      x={Number(x) * width - 7}
                      y={Number(y) * height - 7}
                      width={14}
                      height={14}
                      fill="#fff"
                      stroke={selected.color}
                      strokeWidth={2}
                      className="annotation-handle"
                      onPointerDown={(event) => startResize(event, selected, String(handle))}
                    />
                  ))}
              </svg>
            </div>
          ) : null}
        </div>

        <aside className="annotation-side">
          <div className="annotation-save">
            <label>
              Комментарий к версии
              <input value={note} maxLength={200} onChange={(event) => setNote(event.target.value)} placeholder="Что изменено" />
            </label>
            <button className="btn" type="button" disabled={loading || !doc} onClick={() => void save()}>
              {loading ? "Сохраняю…" : "Сохранить"}
            </button>
            <span className="workspace-note">{status}</span>
          </div>

          <div className="annotation-export">
            <h3>Экспорт</h3>
            <p className="workspace-note">Доступен после сохранения. PNG и PDF содержат только пометки.</p>
            <div className="workspace-actions">
              <a className="chip" href={`/api/annotation-studio/${selectedId}/export?format=png`} target="_blank" rel="noreferrer">PNG</a>
              <a className="chip" href={`/api/annotation-studio/${selectedId}/export?format=pdf`} target="_blank" rel="noreferrer">PDF</a>
              <a className="chip" href={`/api/annotation-studio/${selectedId}/export?format=json`} target="_blank" rel="noreferrer">JSON</a>
            </div>
          </div>

          <div className="annotation-versions">
            <h3>Версии</h3>
            {versions.length === 0 && <p className="workspace-note">Сохранённых версий пока нет.</p>}
            <ul>
              {versions.map((version) => (
                <li key={version.id} className={compareVersion === version.id ? "is-active" : ""}>
                  <button type="button" className="annotation-version" onClick={() => setCompareVersion(version.id)}>
                    <b>{shortDate(version.created_at)}</b>
                    <span>{version.shapes} пометок · {version.texts.length} комментариев</span>
                    {version.note && <em>{version.note}</em>}
                  </button>
                  <button type="button" className="link" onClick={() => void restore(version.id)}>Вернуть</button>
                </li>
              ))}
            </ul>
          </div>
        </aside>
      </div>

      {comparedVersion && (
        <div className="annotation-compare card">
          <div className="workspace-section-head">
            <div>
              <h3>Сравнение с версией {shortDate(comparedVersion.created_at)}</h3>
              <p className="workspace-note">Слева — выбранная версия, справа — текущая разметка.</p>
            </div>
            <button className="chip" type="button" onClick={() => setCompareVersion(null)}>Закрыть</button>
          </div>
          <div className="annotation-compare-frame">
            <img src={`/api/annotation-studio/${selectedId}/export?format=png&v=${Date.now()}`} alt="Текущая разметка" />
            <div className="annotation-compare-clip" style={{ width: `${comparePos}%` }}>
              <img src={`/api/annotation-studio/versions/${comparedVersion.id}/export?format=png`} alt="Версия разметки" />
            </div>
            <input
              type="range"
              min={0}
              max={100}
              value={comparePos}
              onChange={(event) => setComparePos(Number(event.target.value))}
              aria-label="Положение сравнения версий"
            />
          </div>
          {diff && (diff.added.length > 0 || diff.removed.length > 0) && (
            <div className="annotation-diff">
              {diff.added.map((item) => <p key={`a-${item}`} className="is-added">+ {item}</p>)}
              {diff.removed.map((item) => <p key={`r-${item}`} className="is-removed">− {item}</p>)}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
