import { useEffect, useRef, useState, type CSSProperties } from "react";
import { gsap } from "gsap";
import { CATEGORY_RU, percent } from "../lib/format";
import type { LayerMode } from "../lib/layers";
import {
  GALLERY,
  detectionFocus,
  primaryDetection,
  type GalleryItem,
} from "../lib/gallery";
import { LayerToggle } from "./LayerToggle";

function verdictLabel(item: GalleryItem): string {
  if (item.category === "clear") return "Без признаков";
  if (item.category === "uncertain") return "Нужна проверка";
  return "Дым";
}

function verdictNote(item: GalleryItem): string {
  if (item.category === "clear") {
    return "Детектор не выделил область. Это не доказывает отсутствие пожара.";
  }
  if (item.category === "uncertain") {
    return "Детектор отметил область как дым. Нужна проверка человеком.";
  }
  return "Детектор подтвердил дым. Рамка не является границей распространения.";
}

function modeNote(item: GalleryItem, mode: LayerMode): string {
  if (mode === "frames") {
    const top = primaryDetection(item);
    return item.frames_available && top
      ? `Рамки из прогона: ${item.detections.length} обл. · до ${percent(top.confidence, 0)}`
      : "Детектор не выделил область, слой рамок недоступен.";
  }
  if (mode === "vegetation") {
    return item.mask_available
      ? `Растительность ${percent(item.vegetation.fraction, 1)} кадра · RGB-индексы, не NDVI`
      : "Слой растительности недоступен.";
  }
  return "Исходный кадр без наложений.";
}

export function Gallery() {
  const [index, setIndex] = useState(0);
  const [modeState, setModeState] = useState<LayerMode>("frames");
  const [zoomed, setZoomed] = useState(false);
  const tabs = useRef<Array<HTMLButtonElement | null>>([]);
  const stage = useRef<HTMLDivElement | null>(null);
  const flight = useRef<gsap.core.Tween | null>(null);
  const flightNode = useRef<HTMLDivElement | null>(null);
  const item = GALLERY[index];
  const focusDetection = primaryDetection(item);
  const focus = focusDetection ? detectionFocus(item, focusDetection) : null;

  const disabledModes: LayerMode[] = [];
  if (!item.frames_available) disabledModes.push("frames");
  if (!item.mask_available) disabledModes.push("vegetation");

  // Resolve before paint so switching to a frame without annotations never
  // flashes an empty print while the effect below catches up.
  const mode = disabledModes.includes(modeState)
    ? item.frames_available
      ? "frames"
      : "original"
    : modeState;
  const isZoomed = zoomed && Boolean(focusDetection) && item.frames_available;

  useEffect(() => {
    setZoomed(false);
    setModeState(item.frames_available ? "frames" : "original");
  }, [item.id, item.frames_available]);

  useEffect(() => {
    if (disabledModes.includes(modeState)) {
      setModeState(item.frames_available ? "frames" : "original");
    }
  }, [disabledModes, item.frames_available, modeState]);

  useEffect(
    () => () => {
      flight.current?.kill();
      flightNode.current?.remove();
    },
    [],
  );

  const startFlight = (next: number) => {
    const target = stage.current?.querySelector<HTMLElement>(".gallery-print");
    const source = tabs.current[next]?.querySelector<HTMLImageElement>("img");
    if (!target || !source) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const from = source.getBoundingClientRect();
    const to = target.getBoundingClientRect();
    if (from.width < 2 || to.width < 2) return;

    flight.current?.kill();
    flightNode.current?.remove();

    const node = document.createElement("div");
    node.className = "gallery-flight";
    node.style.left = `${from.left}px`;
    node.style.top = `${from.top}px`;
    node.style.width = `${from.width}px`;
    node.style.height = `${from.height}px`;

    const image = document.createElement("img");
    image.src = GALLERY[next].images.original;
    image.alt = "";
    node.appendChild(image);
    document.body.appendChild(node);
    flightNode.current = node;

    flight.current = gsap.fromTo(
      node,
      {
        left: from.left,
        top: from.top,
        width: from.width,
        height: from.height,
      },
      {
        left: to.left,
        top: to.top,
        width: to.width,
        height: to.height,
        duration: 0.58,
        ease: "power3.inOut",
        onComplete: () => {
          node.remove();
          if (flightNode.current === node) flightNode.current = null;
        },
      },
    );
  };

  const choose = (next: number) => {
    const bounded = (next + GALLERY.length) % GALLERY.length;
    if (bounded === index) return;
    startFlight(bounded);
    setIndex(bounded);
    tabs.current[bounded]?.focus();
  };

  const toggleZoom = () => {
    if (!item.frames_available) return;
    setZoomed((value) => {
      if (!value) setModeState("frames");
      return !value;
    });
  };

  const stageStyle = {
    "--zoom": isZoomed && focus ? focus.zoom : 1,
    "--origin-x": focus ? `${focus.originX}%` : "50%",
    "--origin-y": focus ? `${focus.originY}%` : "50%",
  } as CSSProperties;

  const layers: Array<{ key: LayerMode; src?: string }> = [
    { key: "original", src: item.images.original },
    { key: "frames", src: item.images.frames },
    { key: "vegetation", src: item.images.vegetation },
  ];

  return (
    <section className="gallery" id="gallery" aria-labelledby="gallery-title">
      <div className="gallery-inner shell">
        <div className="section-head">
          <h2 className="display display-lg" id="gallery-title">
            Три кадра — три результата
          </h2>
        </div>

      <div className="gallery-grid">
        <div className="gallery-thumbs" role="tablist" aria-label="Примеры снимков">
          {GALLERY.map((entry, entryIndex) => (
            <button
              key={entry.id}
              ref={(element) => {
                tabs.current[entryIndex] = element;
              }}
              type="button"
              id={`gallery-tab-${entry.id}`}
              role="tab"
              aria-selected={entryIndex === index}
              aria-controls="gallery-stage"
              tabIndex={entryIndex === index ? 0 : -1}
              className={`gallery-thumb ${entryIndex === index ? "is-active" : ""}`}
              onClick={() => choose(entryIndex)}
              onKeyDown={(event) => {
                if (event.key === "ArrowDown" || event.key === "ArrowRight") {
                  event.preventDefault();
                  choose(entryIndex + 1);
                } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
                  event.preventDefault();
                  choose(entryIndex - 1);
                } else if (event.key === "Home") {
                  event.preventDefault();
                  choose(0);
                } else if (event.key === "End") {
                  event.preventDefault();
                  choose(GALLERY.length - 1);
                }
              }}
            >
              <span className="gallery-thumb-media">
                <img
                  src={entry.images.original}
                  alt=""
                  loading="lazy"
                  decoding="async"
                  width={entry.width}
                  height={entry.height}
                />
              </span>
              <span className="gallery-thumb-title">{entry.title}</span>
            </button>
          ))}
        </div>

        <div
          className="gallery-stage"
          id="gallery-stage"
          role="tabpanel"
          aria-labelledby={`gallery-tab-${item.id}`}
          ref={stage}
        >
          <figure className="gallery-frame">
            <div className="gallery-frame-bar">
              <span className="gallery-source">{item.source}</span>
              {!item.frames_available && <span className="gallery-no-frame">Рамок нет</span>}
            </div>

            <div className="gallery-print" key={item.id} style={stageStyle}>
              {layers.map((layer) =>
                layer.src ? (
                  <img
                    key={layer.key}
                    className={`gallery-layer is-${layer.key} ${
                      layer.key === mode ? "is-visible" : ""
                    }`}
                    src={layer.src}
                    alt={
                      layer.key === mode
                        ? layer.key === "frames"
                          ? `${item.title}: кадр с рамками детектора`
                          : layer.key === "vegetation"
                            ? `${item.title}: слой растительности`
                            : `${item.title}: исходный кадр`
                        : ""
                    }
                    aria-hidden={layer.key === mode ? undefined : true}
                    loading="lazy"
                    decoding="async"
                    width={item.width}
                    height={item.height}
                  />
                ) : null,
              )}
              {isZoomed && focusDetection && (
                <span className="gallery-zoom-hint" aria-hidden="true">
                  Рамка · {percent(focusDetection.confidence, 0)}
                </span>
              )}
            </div>
          </figure>

          <div className="gallery-actions">
            <span className={`gallery-verdict is-${item.category}`}>
              {item.category === "uncertain" && (
                <span className="gallery-verdict-mark" aria-hidden="true">
                  !
                </span>
              )}
              {verdictLabel(item)}
            </span>
            <LayerToggle
              value={mode}
              onChange={setModeState}
              label="Слои выбранного кадра"
              disabledModes={disabledModes}
            />
            {item.frames_available ? (
              <button
                type="button"
                className={`gallery-zoom ${isZoomed ? "is-active" : ""}`}
                aria-pressed={isZoomed}
                onClick={toggleZoom}
              >
                {isZoomed ? "Вернуться к кадру" : "Рассмотреть рамку"}
              </button>
            ) : (
              <span className="gallery-no-frame">Рамок нет</span>
            )}
          </div>

          <div className="gallery-info">
            <p className="gallery-meta">
              <span>
                Класс: <b>{CATEGORY_RU[item.category] || item.category}</b> ·{" "}
                {percent(item.confidence, 0)}
              </span>
              <span>
                Детектор:{" "}
                <b>{focusDetection ? percent(focusDetection.confidence, 0) : "область не найдена"}</b>
              </span>
              <span>
                Растительность:{" "}
                <b>{item.mask_available ? percent(item.vegetation.fraction, 1) : "нет слоя"}</b>
              </span>
            </p>
            <p className="gallery-verdict-note">{verdictNote(item)}</p>
            <p className="gallery-note" aria-live="polite">
              {modeNote(item, mode)}
            </p>
          </div>

          <p className="gallery-credit">
            {item.source} · {item.analysis_id} · реальный локальный прогон, учебная
            модель
          </p>
        </div>
        </div>
      </div>
    </section>
  );
}