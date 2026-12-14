import Panzoom, { type PanzoomObject } from "@panzoom/panzoom";
import { useEffect, useRef, type ReactNode } from "react";

export function FlatMap({ children, label, reduced }: { children: ReactNode; label: string; reduced: boolean }) {
  const viewport = useRef<HTMLDivElement>(null);
  const layer = useRef<HTMLDivElement>(null);
  const controls = useRef<PanzoomObject | null>(null);

  useEffect(() => {
    if (!viewport.current || !layer.current) return;
    const surface = viewport.current;
    const map = Panzoom(layer.current, { contain: "outside", startScale: 1.15, minScale: 1, maxScale: 5 });
    controls.current = map;
    const wheel = (event: WheelEvent) => map.zoomWithWheel(event);
    surface.addEventListener("wheel", wheel, { passive: false });
    // Размер сцены меняется вместе с окном — пересчитываем вписывание карты.
    const observer = new ResizeObserver(() => map.reset({ animate: false }));
    observer.observe(surface);
    return () => {
      observer.disconnect();
      surface.removeEventListener("wheel", wheel);
      map.destroy();
      map.resetStyle();
      controls.current = null;
    };
  }, []);

  const animate = !reduced;
  return (
    <>
      <div
        className="k3-flat-viewport"
        ref={viewport}
        role="region"
        tabIndex={0}
        aria-label={`${label}. Стрелки перемещают карту, плюс и минус меняют масштаб.`}
        onKeyDown={(event) => {
          const map = controls.current;
          if (!map || event.target !== event.currentTarget) return;
          const { x, y } = map.getPan();
          const step = 38 / map.getScale();
          switch (event.key) {
            case "ArrowLeft": map.pan(x + step, y); break;
            case "ArrowRight": map.pan(x - step, y); break;
            case "ArrowUp": map.pan(x, y + step); break;
            case "ArrowDown": map.pan(x, y - step); break;
            case "+": case "=": map.zoomIn({ animate }); break;
            case "-": map.zoomOut({ animate }); break;
            case "Home": map.reset({ animate }); break;
            default: return;
          }
          event.preventDefault();
        }}
      >
        <div className="k3-flat-layer" ref={layer}>{children}</div>
      </div>
      <div className="k3-viewbar" role="group" aria-label="Масштаб карты">
        <button type="button" aria-label="Приблизить" onClick={() => controls.current?.zoomIn({ animate })}>+</button>
        <button type="button" aria-label="Отдалить" onClick={() => controls.current?.zoomOut({ animate })}>−</button>
        <button type="button" onClick={() => controls.current?.reset({ animate })}>Общий вид</button>
      </div>
    </>
  );
}
