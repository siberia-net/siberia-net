import { lazy, Suspense, useEffect, useMemo, useState, type KeyboardEvent } from "react";
import {
  getMapPacks,
  getProjectCoverage,
  getProjectGeoJson,
  getProjectImagery,
  setSeriesLocation,
  type ImageryItem,
  type Project,
} from "../lib/api";
import { ContourBand } from "./ContourBand";
import { GeoMap, type GeoFeature, type ImageryOverlay, type MapProvider } from "./GeoMap";
import { LocalImagery } from "./LocalImagery";

const NO_OVERLAYS: ImageryOverlay[] = [];

const TerrainPanel = lazy(() => import("./TerrainPanel").then((module) => ({ default: module.TerrainPanel })));

type Tab = "map" | "satellite" | "terrain";

const TABS: Array<{ id: Tab; label: string; hint: string }> = [
  { id: "map", label: "Карта", hint: "OpenStreetMap" },
  { id: "satellite", label: "Спутник", hint: "Esri World Imagery" },
  { id: "terrain", label: "3D-местность", hint: "LAS · LAZ · PLY · OBJ · GLB · GLTF" },
];

const TAB_STORAGE = "kardon.map.tab";

function readTab(): Tab {
  try {
    const value = window.localStorage.getItem(TAB_STORAGE);
    if (value === "map" || value === "satellite" || value === "terrain") return value;
  } catch {
    // localStorage может быть недоступен
  }
  return "map";
}

export function MapPanel({ project, onRefresh }: { project: Project; onRefresh?: () => Promise<void> | void }) {
  const [view, setView] = useState<Tab>(readTab);
  const [data, setData] = useState<{ features: GeoFeature[] } | null>(null);
  const [coverage, setCoverage] = useState<{ points: number; bbox: number[] | null; center?: number[] } | null>(null);
  const [packs, setPacks] = useState<Array<Record<string, unknown>>>([]);
  const [error, setError] = useState("");
  const [pointSeries, setPointSeries] = useState(project.series[0]?.id || "");
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [place, setPlace] = useState(project.series[0]?.location || "");
  const [imagery, setImagery] = useState<ImageryItem[]>([]);
  const [visibleImagery, setVisibleImagery] = useState<Record<string, boolean>>({});

  const loadImagery = () =>
    getProjectImagery(project.id)
      .then((result) => {
        setImagery(result.items);
        setVisibleImagery((previous) => {
          const next = { ...previous };
          for (const item of result.items) {
            if (!(item.id in next)) next[item.id] = true;
          }
          return next;
        });
      })
      .catch(() => undefined);

  const load = () => {
    Promise.all([getProjectGeoJson(project.id), getProjectCoverage(project.id), getMapPacks()])
      .then(([geoData, cover, packData]) => {
        setData(geoData as { features: GeoFeature[] });
        setCoverage(cover);
        setPacks(packData.items);
        setError("");
      })
      .catch((exc: unknown) => setError(exc instanceof Error ? exc.message : String(exc)));
  };

  useEffect(() => {
    load();
    void loadImagery();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project.id]);

  useEffect(() => {
    setPointSeries(project.series[0]?.id || "");
    setPlace(project.series[0]?.location || "");
  }, [project.id]);

  const selectTab = (next: Tab) => {
    setView(next);
    try {
      window.localStorage.setItem(TAB_STORAGE, next);
    } catch {
      // игнорируем
    }
  };

  const onTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const offset = event.key === "ArrowRight" ? 1 : -1;
    const next = TABS[(index + offset + TABS.length) % TABS.length];
    selectTab(next.id);
    document.getElementById(`map-tab-${next.id}`)?.focus();
  };

  const savePoint = async () => {
    if (!pointSeries) return;
    const latValue = Number(lat.replace(",", "."));
    const lonValue = Number(lon.replace(",", "."));
    if (!Number.isFinite(latValue) || !Number.isFinite(lonValue)) {
      setError("Укажите широту и долготу в градусах, например 55.7558 и 37.6173.");
      return;
    }
    if (Math.abs(latValue) > 90 || Math.abs(lonValue) > 180) {
      setError("Широта должна быть от −90 до 90, долгота — от −180 до 180.");
      return;
    }
    try {
      await setSeriesLocation(pointSeries, latValue, lonValue, place);
      setError("");
      load();
      await onRefresh?.();
    } catch (exc: unknown) {
      setError(exc instanceof Error ? exc.message : String(exc));
    }
  };

  const features = useMemo(() => data?.features || [], [data]);
  const points = useMemo(() => features.filter((feature) => feature.geometry.type === "Point"), [features]);
  const routes = useMemo(() => features.filter((feature) => feature.geometry.type === "LineString"), [features]);
  const seriesNames = useMemo(
    () => Object.fromEntries(project.series.map((series) => [series.id, series.name])),
    [project.series],
  );
  const overlays = useMemo<ImageryOverlay[]>(
    () =>
      imagery
        .filter((item) => Array.isArray(item.bounds) && item.bounds.length === 4)
        .map((item) => ({
          id: item.id,
          url: item.url,
          bounds: item.bounds as [number, number, number, number],
          name: item.name,
          visible: visibleImagery[item.id] !== false,
        })),
    [imagery, visibleImagery],
  );

  return (
    <section className="workspace-section studio-panel map-workbench" aria-labelledby="map-title">
      <div className="workspace-section-head">
        <div>
          <h2 id="map-title">Карта и наблюдения</h2>
          <p>
            Координаты кадров из EXIF GPS и точки серий на реальных подложках. GeoJSON выгружается для QGIS.
          </p>
        </div>
        <a className="btn" href={`/api/projects/${project.id}/geojson`} download={`${project.name}-coverage.geojson`}>
          Скачать GeoJSON
        </a>
      </div>

      <div className="map-tabs" role="tablist" aria-label="Представление карты">
        {TABS.map((tab, index) => (
          <button
            key={tab.id}
            id={`map-tab-${tab.id}`}
            type="button"
            role="tab"
            aria-selected={view === tab.id}
            aria-controls="map-tabpanel"
            tabIndex={view === tab.id ? 0 : -1}
            className={view === tab.id ? "is-active" : ""}
            onClick={() => selectTab(tab.id)}
            onKeyDown={(event) => onTabKeyDown(event, index)}
          >
            <b>{tab.label}</b>
            <span>{tab.hint}</span>
          </button>
        ))}
      </div>

      <div id="map-tabpanel" role="tabpanel" aria-labelledby={`map-tab-${view}`} className="map-tabpanel">
        {view === "terrain" ? (
          <Suspense fallback={<div className="studio-empty">Загружаем просмотрщик 3D-данных…</div>}>
            <TerrainPanel />
          </Suspense>
        ) : (
          <>
            <div className="studio-map map-stage">
              <ContourBand tone="steel" className="studio-map-band" seed={37} />
              <GeoMap
                key={`${view}-${project.id}`}
                provider={view as MapProvider}
                features={features}
                bbox={coverage?.bbox ?? null}
                projectId={project.id}
                seriesNames={seriesNames}
                overlays={view === "satellite" ? overlays : NO_OVERLAYS}
              />
              <div className="studio-map-stats">
                <span>{points.length} точек</span>
                <span>{project.series.length} серий</span>
                <span>{routes.length} маршрутов</span>
                <span>{packs.length ? `офлайн-пакетов: ${packs.length}` : "офлайн-пакетов нет"}</span>
              </div>
              {points.length === 0 ? (
                <p className="map-empty-note">
                  В проекте пока нет GPS-привязки. Задайте координаты серии ниже или загрузите снимки с EXIF GPS.
                </p>
              ) : null}
            </div>
            {view === "satellite" ? (
              <LocalImagery
                projectId={project.id}
                items={imagery}
                visible={visibleImagery}
                onToggle={(id, value) => setVisibleImagery((previous) => ({ ...previous, [id]: value }))}
                onChanged={loadImagery}
              />
            ) : null}
          </>
        )}
      </div>

      {error ? <p className="workspace-alert" role="alert">{error}</p> : null}

      {view !== "terrain" ? (
        <>
          <div className="studio-location">
            <select
              value={pointSeries}
              onChange={(event) => setPointSeries(event.target.value)}
              aria-label="Серия для точки"
            >
              {project.series.map((series) => (
                <option key={series.id} value={series.id}>
                  {series.name}
                </option>
              ))}
            </select>
            <input value={lat} onChange={(event) => setLat(event.target.value)} placeholder="Широта, 55.7558" />
            <input value={lon} onChange={(event) => setLon(event.target.value)} placeholder="Долгота, 37.6173" />
            <input value={place} onChange={(event) => setPlace(event.target.value)} placeholder="Место / ориентир" />
            <button className="btn" type="button" onClick={() => void savePoint()}>
              Сохранить точку серии
            </button>
          </div>
          {packs.length ? (
            <ul className="studio-packs">
              {packs.map((pack, index) => (
                <li key={index}>{String(pack.name || pack.id || "Пакет")}</li>
              ))}
            </ul>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
