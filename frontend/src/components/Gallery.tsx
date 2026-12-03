import { useEffect, useRef, useState, type CSSProperties } from "react";
import { percent } from "../lib/format";
import type { LayerMode } from "../lib/layers";
import {
  GALLERY,
  GALLERY_FRAME_ASPECT,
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
  return "Детектор отметил область как дым. Рамка не является границей распространения.";
}

function prepareImage(images: Map<string, Promise<void>>, src?: string) {
  if (!src) return Promise.resolve();
  const cached = images.get(src);
  if (cached) return cached;
  const image = new Image();
  image.src = src;
  const decode = image.decode().catch(() => { images.delete(src); });
  images.set(src, decode);
  return decode;
}

export function Gallery() {
  const [index, setIndex] = useState(() => {
    const example = new URLSearchParams(window.location.search).get("case");
    return Math.max(0, GALLERY.findIndex((item) => item.id === example));
  });
  const [modeState, setModeState] = useState<LayerMode>(() => GALLERY[index].frames_available ? "frames" : "vegetation");
  const [zoomed, setZoomed] = useState(false);
  const [outgoing, setOutgoing] = useState<{ src: string; scale: number; origin: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const tabs = useRef<Array<HTMLButtonElement | null>>([]);
  const section = useRef<HTMLElement>(null);
  const images = useRef(new Map<string, Promise<void>>());
  const request = useRef(0);
  const item = GALLERY[index];
  const focusDetection = primaryDetection(item);
  const focus = focusDetection ? detectionFocus(item, focusDetection) : null;

  const disabledModes: LayerMode[] = [];
  if (!item.frames_available) disabledModes.push("frames");
  if (!item.mask_available) disabledModes.push("vegetation");

  const mode = modeState;
  const isZoomed = zoomed && Boolean(focusDetection);

  useEffect(() => {
    const element = section.current;
    if (!element) return;
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      for (const example of GALLERY.slice(1)) {
        void prepareImage(images.current, example.images.original);
        void prepareImage(images.current, example.images.frames);
      }
    }, { rootMargin: "360px 0px" });
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const stopMotion = () => { if (motion.matches) setOutgoing(null); };
    motion.addEventListener("change", stopMotion);
    observer.observe(element);
    return () => {
      motion.removeEventListener("change", stopMotion);
      observer.disconnect();
      request.current += 1;
    };
  }, []);

  const choose = async (next: number) => {
    const bounded = (next + GALLERY.length) % GALLERY.length;
    const ticket = ++request.current;
    tabs.current[bounded]?.focus({ preventScroll: true });
    if (bounded === index) {
      setBusy(false);
      return;
    }

    const nextItem = GALLERY[bounded];
    setBusy(true);
    await Promise.all([
      prepareImage(images.current, nextItem.images.original),
      prepareImage(images.current, nextItem.images.frames),
    ]);
    if (ticket !== request.current) return;

    if (window.matchMedia("(prefers-reduced-motion: no-preference)").matches) {
      setOutgoing((previous) => previous ?? {
        src: item.images[mode] ?? item.images.original,
        scale: isZoomed && focus ? focus.zoom : 1,
        origin: focus ? `${focus.originX}% ${focus.originY}%` : "center",
      });
    } else {
      setOutgoing(null);
    }
    setIndex(bounded);
    setModeState(nextItem.frames_available ? "frames" : "original");
    setZoomed(false);
    setBusy(false);
  };

  const toggleZoom = () => {
    if (!item.frames_available) return;
    if (!zoomed) setModeState("frames");
    setZoomed(!zoomed);
  };

  const selectLayer = (next: LayerMode) => {
    setModeState(next);
    if (next !== "frames") setZoomed(false);
  };

  const stageStyle = {
    aspectRatio: GALLERY_FRAME_ASPECT,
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
    <section className="gallery" ref={section} id="gallery" aria-labelledby="gallery-title">
      <div className="gallery-inner shell">
        <div className="section-head">
          <h2 className="display display-lg" id="gallery-title">
            Примеры анализа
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
            aria-busy={busy}
            aria-labelledby={`gallery-tab-${item.id}`}
          >
            <div className="gallery-visual">
              <figure className="gallery-frame">
                <div className="gallery-media-stack">
                  {outgoing && (
                    <img
                      className="gallery-outgoing"
                      src={outgoing.src}
                      alt=""
                      style={{ transform: `scale(${outgoing.scale})`, transformOrigin: outgoing.origin }}
                    />
                  )}
                  <div
                    className={`gallery-print${outgoing ? " is-entering" : ""}`}
                    key={item.id}
                    style={stageStyle}
                    onAnimationEnd={(event) => {
                      if (event.animationName === "gallery-enter") setOutgoing(null);
                    }}
                  >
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
                </div>
                <figcaption className="gallery-frame-bar">
                  <span className="gallery-source">{item.source.replace(" PublicDataset", " · ")}</span>
                </figcaption>
              </figure>
              <div className="gallery-actions">
                <LayerToggle
                  value={mode}
                  onChange={selectLayer}
                  label="Слои выбранного кадра"
                  disabledModes={disabledModes}
                />
                {item.frames_available && (
                  <button
                    type="button"
                    className={`gallery-zoom ${isZoomed ? "is-active" : ""}`}
                    aria-pressed={isZoomed}
                    onClick={toggleZoom}
                  >
                    {isZoomed ? "Вернуться к кадру" : "Рассмотреть рамку"}
                  </button>
                )}
              </div>
            </div>

            <div className="gallery-reading">
              <h3 className="gallery-result-title">{verdictLabel(item)}</h3>
              <p className="gallery-verdict-note">{verdictNote(item)}</p>

              <dl className="gallery-metrics">
                <div><dt>Классификатор</dt><dd>{percent(item.confidence, 0)}</dd></div>
                <div><dt>Детектор</dt><dd>{focusDetection ? percent(focusDetection.confidence, 0) : "Без рамок"}</dd></div>
                {item.mask_available && (
                  <div><dt>Растительность по RGB</dt><dd>{percent(item.vegetation.fraction, 1)}</dd></div>
                )}
              </dl>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
