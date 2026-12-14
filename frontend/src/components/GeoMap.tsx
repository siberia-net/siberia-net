import { useEffect, useRef, useState } from "react";
import {
  circleMarker,
  control,
  imageOverlay,
  layerGroup,
  map,
  polyline,
  tileLayer,
  type LayerGroup,
  type Map as LeafletMap,
  type LeafletMouseEvent,
} from "leaflet";
import "leaflet/dist/leaflet.css";
import { lanHeaders } from "../lib/api";

export type GeoFeature = {
  type: string;
  geometry: { type: string; coordinates: number[] | number[][] };
  properties: Record<string, unknown>;
};

export type MapProvider = "map" | "satellite";

const PROVIDERS: Record<
  MapProvider,
  { url: string; options: { maxZoom: number; attribution: string }; label: string; aria: string }
> = {
  map: {
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    options: {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    },
    label: "OpenStreetMap",
    aria: "Интерактивная карта OpenStreetMap",
  },
  satellite: {
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    options: {
      maxZoom: 19,
      attribution: "Imagery &copy; Esri, Maxar, Earthstar Geographics, GIS User Community",
    },
    label: "Esri World Imagery",
    aria: "Спутниковая карта Esri World Imagery",
  },
};

type SavedView = { lat: number; lng: number; zoom: number };

function viewKey(projectId: string, provider: MapProvider): string {
  return `kardon.map.view.${projectId}.${provider}`;
}

function readView(key: string): SavedView | null {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SavedView>;
    if (
      typeof parsed.lat === "number" &&
      typeof parsed.lng === "number" &&
      typeof parsed.zoom === "number" &&
      Number.isFinite(parsed.lat) &&
      Number.isFinite(parsed.lng) &&
      Number.isFinite(parsed.zoom) &&
      Math.abs(parsed.lat) <= 90 &&
      Math.abs(parsed.lng) <= 180 &&
      parsed.zoom >= 2 &&
      parsed.zoom <= 20
    ) {
      return { lat: parsed.lat, lng: parsed.lng, zoom: parsed.zoom };
    }
  } catch {
    // localStorage может быть недоступен
  }
  return null;
}

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function buildPopup(feature: GeoFeature, seriesNames: Record<string, string>): HTMLElement {
  const props = feature.properties;
  const coords = feature.geometry.coordinates as number[];
  const root = document.createElement("div");
  root.className = "geo-popup";
  const title = document.createElement("b");
  title.textContent = String(props.source || "Кадр");
  root.append(title);
  const rows: Array<[string, string]> = [];
  const series = seriesNames[String(props.series_id || "")];
  if (series) rows.push(["Серия", series]);
  if (props.taken_at) rows.push(["Снято", formatDateTime(String(props.taken_at))]);
  if (Number.isFinite(coords[0]) && Number.isFinite(coords[1])) {
    rows.push(["Координаты", `${coords[1].toFixed(5)}, ${coords[0].toFixed(5)}`]);
  }
  if (props.category) rows.push(["Категория", String(props.category)]);
  if (typeof props.confidence === "number") {
    rows.push(["Уверенность", `${Math.round(props.confidence * 100)}%`]);
  }
  for (const [label, value] of rows) {
    const row = document.createElement("span");
    const key = document.createElement("i");
    key.textContent = label;
    const text = document.createElement("em");
    text.textContent = value;
    row.append(key, text);
    root.append(row);
  }
  return root;
}

export type ImageryOverlay = {
  id: string;
  url: string;
  bounds: [number, number, number, number];
  name: string;
  visible: boolean;
};

type Props = {
  provider: MapProvider;
  features: GeoFeature[];
  bbox: number[] | null;
  projectId: string;
  seriesNames: Record<string, string>;
  overlays?: ImageryOverlay[];
};

export function GeoMap({ provider, features, bbox, projectId, seriesNames, overlays }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<LeafletMap | null>(null);
  const overlayRef = useRef<LayerGroup | null>(null);
  const imageryRef = useRef<LayerGroup | null>(null);
  const overlaysRef = useRef<ImageryOverlay[]>(overlays ?? []);
  overlaysRef.current = overlays ?? [];
  const [blobUrls, setBlobUrls] = useState<Record<string, string>>({});
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [coords, setCoords] = useState("");
  const config = PROVIDERS[provider];
  const overlayKey = (overlays ?? []).map((item) => `${item.id}:${item.url}`).join("|");

  useEffect(() => {
    const element = container.current;
    if (!element) return;
    setStatus("loading");
    const viewer = map(element, { zoomControl: false, minZoom: 2, worldCopyJump: true });
    viewerRef.current = viewer;
    viewer.createPane("localImagery");
    const imageryPane = viewer.getPane("localImagery");
    if (imageryPane) {
      imageryPane.style.zIndex = "350";
      imageryPane.style.pointerEvents = "none";
    }
    viewer.attributionControl.setPrefix(false);
    control.zoom({ position: "bottomright", zoomInTitle: "Приблизить", zoomOutTitle: "Отдалить" }).addTo(viewer);

    const key = viewKey(projectId, provider);
    const saved = readView(key);
    if (saved) viewer.setView([saved.lat, saved.lng], saved.zoom);
    else viewer.setView([20, 10], 2);

    const tiles = tileLayer(config.url, config.options);
    let received = false;
    let failures = 0;
    const timeout = window.setTimeout(() => {
      if (!received) setStatus("error");
    }, 8000);
    tiles.on("tileload", () => {
      received = true;
      window.clearTimeout(timeout);
      setStatus("ready");
    });
    tiles.on("tileerror", () => {
      failures += 1;
      if (!received && failures >= 3) {
        window.clearTimeout(timeout);
        setStatus("error");
      }
    });
    tiles.on("load", () => {
      if (!received) setStatus("error");
    });
    tiles.addTo(viewer);

    const onMoveEnd = () => {
      const center = viewer.getCenter();
      try {
        const view: SavedView = { lat: center.lat, lng: center.lng, zoom: viewer.getZoom() };
        window.localStorage.setItem(key, JSON.stringify(view));
      } catch {
        // сохранение вида не критично
      }
    };
    const onMouseMove = (event: LeafletMouseEvent) => {
      setCoords(`${event.latlng.lat.toFixed(5)}, ${event.latlng.lng.toFixed(5)}`);
    };
    const onMouseOut = () => setCoords("");
    viewer.on("moveend", onMoveEnd);
    viewer.on("mousemove", onMouseMove);
    viewer.on("mouseout", onMouseOut);

    const observer = new ResizeObserver(() => viewer.invalidateSize({ pan: false }));
    observer.observe(element);
    return () => {
      observer.disconnect();
      window.clearTimeout(timeout);
      tiles.off();
      viewer.off();
      viewer.stop();
      viewer.remove();
      viewerRef.current = null;
      overlayRef.current = null;
      imageryRef.current = null;
    };
  }, [config, projectId, provider]);

  useEffect(() => {
    let cancelled = false;
    const created: string[] = [];
    const current = overlaysRef.current;
    if (!current.length) {
      setBlobUrls({});
      return;
    }
    void (async () => {
      const next: Record<string, string> = {};
      for (const item of current) {
        try {
          const response = await fetch(item.url, { headers: lanHeaders() });
          if (!response.ok) continue;
          const blob = await response.blob();
          if (cancelled) break;
          const objectUrl = URL.createObjectURL(blob);
          created.push(objectUrl);
          next[item.id] = objectUrl;
        } catch {
          // снимок недоступен — остальные накладываются
        }
      }
      if (!cancelled) setBlobUrls(next);
    })();
    return () => {
      cancelled = true;
      for (const objectUrl of created) URL.revokeObjectURL(objectUrl);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [overlayKey]);

  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer) return;
    imageryRef.current?.remove();
    const layer = layerGroup();
    for (const item of overlays ?? []) {
      if (!item.visible) continue;
      const objectUrl = blobUrls[item.id];
      if (!objectUrl) continue;
      const [south, west, north, east] = item.bounds;
      imageOverlay(
        objectUrl,
        [
          [south, west],
          [north, east],
        ],
        { pane: "localImagery", opacity: 0.86, interactive: false, alt: item.name },
      ).addTo(layer);
    }
    layer.addTo(viewer);
    imageryRef.current = layer;
  }, [blobUrls, overlays]);

  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer) return;
    overlayRef.current?.remove();
    const layer = layerGroup();
    for (const feature of features) {
      if (feature.geometry.type !== "LineString") continue;
      const line = (feature.geometry.coordinates as number[][]).map(
        ([lon, lat]) => [lat, lon] as [number, number],
      );
      if (line.length < 2) continue;
      polyline(line, { color: "#E3B25A", weight: 2, opacity: 0.82, dashArray: "4 6", interactive: false }).addTo(layer);
    }
    for (const feature of features) {
      if (feature.geometry.type !== "Point") continue;
      const [lon, lat] = feature.geometry.coordinates as number[];
      if (!Number.isFinite(lon) || !Number.isFinite(lat)) continue;
      const marker = circleMarker([lat, lon], {
        radius: 6,
        color: "#f2ecdd",
        weight: 2,
        fillColor: "#E3B25A",
        fillOpacity: 1,
        className: "geo-map-point",
      });
      marker.bindPopup(buildPopup(feature, seriesNames));
      marker.bindTooltip(String(feature.properties.source || "Кадр"), {
        direction: "top",
        offset: [0, -7],
        className: "geo-map-tip",
      });
      marker.addTo(layer);
    }
    layer.addTo(viewer);
    overlayRef.current = layer;
  }, [features, seriesNames]);

  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer || !bbox || bbox.length !== 4) return;
    if (readView(viewKey(projectId, provider))) return;
    const [minLon, minLat, maxLon, maxLat] = bbox;
    if (minLon === maxLon && minLat === maxLat) {
      viewer.setView([minLat, minLon], 16);
    } else {
      viewer.fitBounds(
        [
          [minLat, minLon],
          [maxLat, maxLat],
        ],
        { padding: [36, 36], maxZoom: 17 },
      );
    }
  }, [bbox, projectId, provider]);

  const resetView = () => {
    const viewer = viewerRef.current;
    if (!viewer) return;
    const key = viewKey(projectId, provider);
    try {
      window.localStorage.removeItem(key);
    } catch {
      // игнорируем
    }
    if (bbox && bbox.length === 4) {
      const [minLon, minLat, maxLon, maxLat] = bbox;
      if (minLon === maxLon && minLat === maxLat) viewer.setView([minLat, minLon], 16);
      else {
        viewer.fitBounds(
          [
            [minLat, minLon],
            [maxLat, maxLat],
          ],
          { padding: [36, 36], maxZoom: 17 },
        );
      }
    } else {
      viewer.setView([20, 10], 2);
    }
  };

  return (
    <div className={`geo-map${status === "error" ? " is-offline" : ""}`}>
      <div className="geo-map-canvas" ref={container} role="region" aria-label={config.aria} />
      {status !== "ready" && (
        <div className="geo-map-status" role="status">
          {status === "loading" ? (
            <p>Загружаем подложку {config.label}…</p>
          ) : (
            <p>
              Подложка {config.label} недоступна: нет сети или сервис не отвечает. Точки и маршруты проекта
              остаются на карте.
            </p>
          )}
        </div>
      )}
      <span className="geo-map-readout" aria-hidden="true">
        {coords || config.label}
      </span>
      <button type="button" className="geo-map-reset" onClick={resetView}>
        Сбросить вид
      </button>
    </div>
  );
}
