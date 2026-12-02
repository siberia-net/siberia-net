import { useEffect, useRef, useState } from "react";
import { control, map, tileLayer, type Map as LeafletMap } from "leaflet";
import "leaflet/dist/leaflet.css";

const HOME: [number, number] = [48.8566, 2.3522];
const ZOOM = 12;

export default function StreetMap({ onOpenScheme }: { onOpenScheme: () => void }) {
  const element = useRef<HTMLDivElement>(null);
  const instance = useRef<LeafletMap | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    if (!element.current) return;
    const viewer = map(element.current, { zoomControl: false, zoomAnimation: false }).setView(HOME, ZOOM);
    instance.current = viewer;
    viewer.attributionControl.setPrefix(false);
    control.zoom({ position: "bottomleft", zoomInTitle: "Приблизить", zoomOutTitle: "Отдалить" }).addTo(viewer);

    const tiles = tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    });
    let receivedTile = false;
    const timeout = window.setTimeout(() => {
      if (!receivedTile) setStatus("error");
    }, 7500);
    tiles.on("tileload", () => {
      receivedTile = true;
      window.clearTimeout(timeout);
      setStatus("ready");
    });
    tiles.on("load", () => {
      if (!receivedTile) setStatus("error");
    });
    tiles.addTo(viewer);

    const observer = new ResizeObserver(() => viewer.invalidateSize({ pan: false }));
    observer.observe(element.current);
    return () => {
      observer.disconnect();
      window.clearTimeout(timeout);
      tiles.off();
      viewer.stop();
      viewer.remove();
      instance.current = null;
    };
  }, []);

  return (
    <div className="k3-street-map">
      <div className="k3-street-surface" ref={element} role="region" aria-label="Интерактивная карта OpenStreetMap" />
      {status === "ready" && (
        <button className="k3-street-reset" type="button" onClick={() => instance.current?.setView(HOME, ZOOM, { animate: false })}>
          Исходный вид
        </button>
      )}
      {status !== "ready" && (
        <div className="k3-street-status">
          <p role="status">{status === "error" ? "Не удалось загрузить OpenStreetMap" : "Загружаем OpenStreetMap…"}</p>
          {status === "error" && <button type="button" onClick={onOpenScheme}>Открыть схему</button>}
        </div>
      )}
    </div>
  );
}
