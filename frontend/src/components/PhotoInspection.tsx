import { useLayoutEffect, useRef, useState } from "react";
import { DEMO_IMAGES } from "../lib/layers";

const areas = [
  { layer: "frames", label: "Дым", x: .70, y: .575 },
  { layer: "vegetation", label: "Растительность", x: .52, y: .79 },
] as const;
const arrows: Record<string, [number, number]> = {
  ArrowUp: [0, -.035], ArrowDown: [0, .035], ArrowLeft: [-.035, 0], ArrowRight: [.035, 0],
};

export function PhotoInspection() {
  const [active, setActive] = useState(0);
  const frame = useRef<HTMLDivElement>(null);
  const aim = useRef<{ x: number; y: number }>({ x: areas[0].x, y: areas[0].y });
  const drag = useRef<number | null>(null);

  const place = (x: number, y: number) => {
    aim.current = { x: Math.max(0, Math.min(1, x)), y: Math.max(0, Math.min(1, y)) };
    const element = frame.current;
    if (!element) return;
    element.style.setProperty("--lens-x", `${element.clientWidth * aim.current.x}px`);
    element.style.setProperty("--lens-y", `${element.clientHeight * aim.current.y}px`);
  };

  const pointAt = (clientX: number, clientY: number) => {
    const rect = frame.current?.getBoundingClientRect();
    if (rect?.width && rect.height) place((clientX - rect.x) / rect.width, (clientY - rect.y) / rect.height);
  };

  useLayoutEffect(() => {
    const element = frame.current;
    if (!element) return;
    const size = () => {
      const { clientWidth: width, clientHeight: height } = element;
      element.style.setProperty("--lens-width", `${width}px`);
      element.style.setProperty("--lens-height", `${height}px`);
      element.style.setProperty("--lens-size", `${Math.min(242, width * .36)}px`);
      place(aim.current.x, aim.current.y);
    };
    size();
    const observer = new ResizeObserver(size);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return (
    <section className="photo-inspection" id="inspect" aria-labelledby="inspection-title">
      <div className="shell inspection-grid">
        <div className="inspection-copy">
          <h2 className="display display-lg" id="inspection-title">Снимок <em>под лупой</em></h2>
          <p id="inspection-help">Нажмите на снимок или перетащите лупу. Стрелки на клавиатуре перемещают её, когда она в фокусе.</p>
          <div className="inspection-modes" role="group" aria-label="Слой внутри лупы">
            {areas.map((area, index) => (
              <button key={area.layer} type="button" aria-pressed={index === active} onClick={() => {
                setActive(index);
                place(area.x, area.y);
              }}>{area.label}</button>
            ))}
          </div>
        </div>
        <figure className="inspection-figure">
          <div
            ref={frame}
            className="inspection-frame"
            onClick={(event) => { if (event.detail > 0) pointAt(event.clientX, event.clientY); }}
            onPointerMove={(event) => { if (event.pointerType === "mouse" || drag.current === event.pointerId) pointAt(event.clientX, event.clientY); }}
          >
            <img className="inspection-original" src={DEMO_IMAGES.original} alt="Дым на лесистом склоне" width={1280} height={960} loading="lazy" decoding="async" draggable={false} />
            <button
              className="inspection-lens"
              type="button"
              aria-label={`Переместить лупу · ${areas[active].label}`}
              aria-describedby="inspection-help"
              onPointerDown={(event) => {
                drag.current = event.pointerId;
                event.currentTarget.setPointerCapture(event.pointerId);
              }}
              onLostPointerCapture={() => { drag.current = null; }}
              onKeyDown={(event) => {
                const delta = arrows[event.key];
                if (!delta) return;
                event.preventDefault();
                place(aim.current.x + delta[0], aim.current.y + delta[1]);
              }}
            >
              {areas.map((area, index) => (
                <img
                  key={area.layer}
                  className={index === active ? "is-current" : ""}
                  src={DEMO_IMAGES[area.layer]}
                  alt=""
                  loading="lazy"
                  decoding="async"
                  draggable={false}
                />
              ))}
            </button>
          </div>
          <figcaption>D-Fire · PublicDataset01276</figcaption>
        </figure>
      </div>
    </section>
  );
}
