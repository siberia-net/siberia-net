import {
  lazy,
  Suspense,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import "../styles-console.css";
import "../styles-console-k3.css";
import type { ConsolePart, ConsoleView } from "./ConsoleScene";
import type { LocalModel } from "../lib/local-model";
import type { TerrainCommand } from "./TerrainScene";
import { revealMedia } from "../lib/reveal";

const StreetMap = lazy(() => import("./StreetMap"));
import { FlatMap } from "./FlatMap";
import {
  batteryTone,
  getSwarmState,
  statusMeta,
  stepSwarm,
  type SwarmDrone,
  type SwarmState,
} from "../lib/swarm";

type Props = {
  onNavigate: (path: string) => void;
};

const ConsoleScene = lazy(() =>
  import("./ConsoleScene").then((module) => ({ default: module.ConsoleScene })),
);
const TerrainScene = lazy(() =>
  import("./TerrainScene").then((module) => ({ default: module.TerrainScene })),
);

const PARTS: { id: ConsolePart; label: string; view: ConsoleView; description: string }[] = [
  { id: "shell", label: "Корпус", view: "perspective", description: "Корпус связывает четыре луча модели и закрывает условный отсек." },
  { id: "rotors", label: "Винты", view: "top", description: "Вид сверху показывает расположение четырёх винтов. Для осмотра они остановлены." },
  { id: "camera", label: "Камера", view: "perspective", description: "Фронтальный модуль обозначает место камеры в этой модели." },
];

const VIEWS: { id: ConsoleView; label: string }[] = [
  { id: "perspective", label: "Перспектива" },
  { id: "side", label: "Сбоку" },
  { id: "top", label: "Сверху" },
];

let initialLoad: Promise<SwarmState> | null = null;

function loadInitial() {
  if (!initialLoad) {
    initialLoad = getSwarmState().then((state) =>
      state.metrics.tick === 0 ? stepSwarm(10) : state,
    );
  }
  return initialLoad;
}

function hasWebGL() {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl2") || canvas.getContext("webgl")),
    );
  } catch {
    return false;
  }
}

function DroneFallback({ view, loading }: { view: ConsoleView; loading?: boolean }) {
  return (
    <div className={`k3-fallback is-${view}`}>
      <svg viewBox="0 0 400 320" role="img" aria-label="Статичная схема демонстрационного аппарата">
        <g className="fb-persp">
          <ellipse className="fb-shadow" cx="205" cy="245" rx="112" ry="20" />
          <path className="fb-body" d="M126 152 165 133 232 130 271 151 254 183 177 205 136 185Z" />
          <path className="fb-arm" d="M146 154 96 116M254 154l50-38M146 176l-50 38M254 176l50 38" />
          <g className="fb-rotor">
            <ellipse cx="92" cy="112" rx="35" ry="8" />
            <ellipse cx="308" cy="112" rx="35" ry="8" />
            <ellipse cx="92" cy="218" rx="35" ry="8" />
            <ellipse cx="308" cy="218" rx="35" ry="8" />
          </g>
          <path className="fb-canopy" d="M157 151l79-14 8 6-80 16Z" />
          <circle className="fb-lens" cx="194" cy="190" r="9" />
        </g>
        <g className="fb-side">
          <ellipse className="fb-shadow" cx="200" cy="250" rx="118" ry="15" />
          <path className="fb-arm" d="M112 176 64 134M288 176l48-42" />
          <path className="fb-body" d="M111 174 133 150h113l43 20-14 30H128Z" />
          <path className="fb-canopy" d="M139 154h104l17 8H137Z" />
          <g className="fb-rotor">
            <ellipse cx="58" cy="128" rx="38" ry="6" />
            <ellipse cx="342" cy="128" rx="38" ry="6" />
            <path d="M20 128h76M304 128h76" />
          </g>
          <circle className="fb-lens" cx="256" cy="186" r="9" />
          <path className="fb-arm" d="M154 206v28M246 206v28M130 236h48M222 236h48" />
        </g>
        <g className="fb-top">
          <ellipse className="fb-shadow" cx="200" cy="172" rx="120" ry="86" />
          <path className="fb-arm" d="M154 132 92 82M246 132l62-50M154 208l-62 50M246 208l62 50" />
          <path className="fb-body" d="M174 109h52l20 32v59l-20 34h-52l-20-34v-59Z" />
          <path className="fb-canopy" d="M195 119h10v92h-10Z" />
          <circle className="fb-lens" cx="200" cy="140" r="8" />
          <g className="fb-rotor">
            <circle cx="80" cy="68" r="38" />
            <circle cx="320" cy="68" r="38" />
            <circle cx="80" cy="272" r="38" />
            <circle cx="320" cy="272" r="38" />
            <path d="M52 68h56M292 68h56M52 272h56M292 272h56" />
          </g>
        </g>
      </svg>
      <span className="k3-fallback-label">
        {loading ? "Готовим сцену" : "Статичный вид · WebGL недоступен"}
      </span>
    </div>
  );
}

function TerrainFallback({ drones, selectedId, onSelect }: { drones: SwarmDrone[]; selectedId: string; onSelect: (id: string) => void }) {
  return (
    <div className="k3-terrain-fallback">
      <svg viewBox="0 0 1000 700" role="group" aria-label="Схема условной местности">
        <rect width="1000" height="700" fill="#dbd6c5" />
        <path d="M-30 118C126 164 203 94 319 91C441 85 541 167 652 158C534 103 413 25 319 39C180 60 88 34 -30 59Z" fill="#c6c6b0" />
        <path d="M0 470C180 350 300 430 430 330C620 190 780 300 1000 170V700H0Z" fill="#bbbda5" />
        <path d="M0 520C220 420 360 510 520 400C700 280 840 360 1000 270V700H0Z" fill="#acae96" />
        <path d="M0 600C180 520 320 590 470 500C650 390 820 470 1000 390V700H0Z" fill="#c5c6ad" />
        <g fill="none" stroke="#726b55" strokeOpacity=".35" strokeWidth="1.15">
          {Array.from({ length: 10 }, (_, index) => (
            <path key={index} transform={`translate(0 ${index * 22 - 60})`}
              d="M-50 386C108 278 189 343 298 309S470 195 601 199S833 228 1050 105" />
          ))}
        </g>
        <path d="M-40 690C180 520 250 590 390 470C540 340 650 430 810 300C900 220 960 220 1040 180" fill="none" stroke="#e1dfce" strokeWidth="48" strokeLinecap="round" />
        <path d="M-40 690C180 520 250 590 390 470C540 340 650 430 810 300C900 220 960 220 1040 180" fill="none" stroke="#577983" strokeWidth="30" strokeLinecap="round" />
        {drones.map((drone, index) => {
          const positions: [number, number][] = [
            [238, 436],
            [354, 510],
            [468, 566],
            [626, 402],
            [758, 306],
          ];
          const [x, y] = positions[index % positions.length];
          const selected = drone.drone_id === selectedId;
          const anchor = x < 500 ? "start" : "end";
          return (
            <g key={drone.drone_id} className="panzoom-exclude k3-scheme-marker" role="button" tabIndex={0}
              aria-pressed={selected} aria-label={`Выбрать ${drone.drone_id}`}
              onClick={() => onSelect(drone.drone_id)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  onSelect(drone.drone_id);
                }
              }}
            >
              <circle cx={x} cy={y} r={32} fill="transparent" className="k3-scheme-hit" />
              <circle cx={x} cy={y} r={selected ? 15 : 10} className="k3-scheme-dot" />
              <text x={anchor === "start" ? x + 23 : x - 23} y={y + 6} textAnchor={anchor}>{drone.drone_id}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function ConsolePage({ onNavigate }: Props) {
  const [state, setState] = useState<SwarmState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [mode, setMode] = useState<"map" | "drone">("map");
  const [relief, setRelief] = useState(false);
  const [mapSource, setMapSource] = useState<"scheme" | "terrain" | "satellite" | "osm">("satellite");
  const [terrainCommand, setTerrainCommand] = useState<TerrainCommand | null>(null);
  const [mapFocus, setMapFocus] = useState(false);
  const [view, setView] = useState<ConsoleView>("perspective");
  const [part, setPart] = useState<ConsolePart | null>(null);
  const [drawer, setDrawer] = useState(false);
  const [webgl, setWebgl] = useState<boolean | null>(null);
  const [reduced, setReduced] = useState(false);
  const [localModel, setLocalModel] = useState<LocalModel | null>(null);
  const [modelBusy, setModelBusy] = useState(false);
  const [modelError, setModelError] = useState<string | null>(null);
  const modelRequest = useRef(0);

  useEffect(() => () => localModel?.dispose(), [localModel]);
  useEffect(() => () => { modelRequest.current += 1; }, []);

  const openLocalModel = async (file: File) => {
    const request = ++modelRequest.current;
    setModelBusy(true);
    setModelError(null);
    try {
      const { loadLocalModel } = await import("../lib/local-model");
      const next = await loadLocalModel(file);
      if (request !== modelRequest.current) {
        next.dispose();
        return;
      }
      setPart(null);
      setView("perspective");
      setLocalModel(next);
    } catch (error) {
      if (request === modelRequest.current) {
        setModelError(error instanceof Error && error.name === "ModelFileError"
          ? error.message
          : "Не удалось открыть модель. Экспортируйте GLB 2.0 со встроенными текстурами.");
      }
    } finally {
      if (request === modelRequest.current) setModelBusy(false);
    }
  };
  const drawerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let live = true;
    loadInitial()
      .then((next) => {
        if (!live) return;
        setState(next);
        setSelectedId(next.drones[0]?.drone_id ?? null);
      })
      .catch((reason: Error) => live && setError(reason.message));
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    setWebgl(hasWebGL());
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);

  useEffect(() => {
    if (!drawer) return;
    const root = drawerRef.current;
    const focusables = () =>
      Array.from(
        root?.querySelectorAll<HTMLElement>(
          'button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
        ) ?? [],
      );
    const selected = root?.querySelector<HTMLElement>('[data-selected="true"]');
    (selected ?? focusables()[0])?.focus();
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setDrawer(false);
        triggerRef.current?.focus();
        return;
      }
      if (event.key !== "Tab") return;
      const nodes = focusables();
      if (nodes.length === 0) return;
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      document.removeEventListener("keydown", onKey);
    };
  }, [drawer]);

  const activeDrone: SwarmDrone | null = useMemo(() => {
    if (!state) return null;
    return state.drones.find((drone) => drone.drone_id === selectedId) ?? state.drones[0] ?? null;
  }, [state, selectedId]);

  if (error && !state) {
    return (
      <main className="k3-console" id="main">
        <div className="k3-boot">
          <p>{error}</p>
          <button className="k3-primary" onClick={() => window.location.reload()}>
            Повторить
          </button>
        </div>
      </main>
    );
  }

  if (!state || !activeDrone) {
    return (
      <main className="k3-console" id="main">
        <div className="k3-boot">Сверка с демонстрационным контуром…</div>
      </main>
    );
  }

  const meta = statusMeta(activeDrone.status);
  const battery = Math.round(activeDrone.battery);
  const satellite = mode === "map" && mapSource === "satellite";
  const osm = mode === "map" && mapSource === "osm";
  const flat = mode === "map" && (mapSource !== "terrain" || !webgl);
  const terrainAction = (type: TerrainCommand["type"]) => {
    setTerrainCommand({ type });
  };

  const choose = (id: string) => {
    setSelectedId(id);
    setMapFocus(true);
    if (satellite || osm) setMapSource("scheme");
    if (drawer) {
      setDrawer(false);
      requestAnimationFrame(() => triggerRef.current?.focus());
    }
  };

  const showOverview = () => {
    setMode("map");
    setMapFocus(false);
    if (mapSource === "terrain") terrainAction("reset");
    if (!selectedId) setSelectedId(state.drones[0]?.drone_id ?? null);
    if (drawer) setDrawer(false);
  };

  const showFleet = () => {
    setMode("drone");
    if (!selectedId) setSelectedId(state.drones[0]?.drone_id ?? null);
    if (drawer) setDrawer(false);
  };

  const switchSource = (next: typeof mapSource) => {
    if (next !== mapSource) void revealMedia("console", () => setMapSource(next));
  };
  const openOverview = () => {
    if (mode === "map") showOverview();
    else void revealMedia("console", showOverview);
  };
  const openModel = () => {
    if (mode === "drone") showFleet();
    else void revealMedia("console", showFleet);
  };

  const menu = (mobile = false) => (
    <div className="k3-menu-inner">
      {mobile && (
        <div className="k3-drawer-head">
          <span>Аппараты</span>
          <button
            type="button"
            className="k3-close"
            onClick={() => {
              setDrawer(false);
              triggerRef.current?.focus();
            }}
          >
            Закрыть
          </button>
        </div>
      )}
      <div className="k3-menu-block">
        <button
          type="button"
          className={`k3-nav ${mode === "map" ? "is-active" : ""}`}
          aria-pressed={mode === "map"}
          onClick={openOverview}
        >
          Карта

        </button>
        <button
          type="button"
          className={`k3-nav ${mode === "drone" ? "is-active" : ""}`}
          aria-pressed={mode === "drone"}
          onClick={openModel}
        >
          Карточка аппарата
        </button>
      </div>

      <div className="k3-menu-block k3-units-block">
        <p className="k3-menu-label">Аппараты</p>
        <div className="k3-unit-list">
          {state.drones.map((drone) => {
            const info = statusMeta(drone.status);
            const value = Math.round(drone.battery);
            const selected = drone.drone_id === activeDrone.drone_id;
            return (
              <button
                key={drone.drone_id}
                type="button"
                data-drone={drone.drone_id}
                data-selected={selected}
                className={`k3-unit ${selected ? "is-selected" : ""}`}
                aria-pressed={selected}
                onClick={() => choose(drone.drone_id)}
              >
                <i className={`k3-dot tone-${info.tone}`} aria-hidden="true" />
                <span className="k3-unit-name">
                  <b>{drone.drone_id}</b>
                  <small>{info.label}</small>
                </span>
                <span className="k3-unit-battery">{value}%</span>
              </button>
            );
          })}
        </div>
      </div>

    </div>
  );

  return (
    <main className="k3-console" id="main">
      <header className="k3-top">
        <button type="button" className="k3-brand" onClick={() => onNavigate("/")}>
          <span className="k3-brand-word">KARDON</span>
          <span className="k3-brand-page">Пульт</span>
        </button>
        <span className="k3-sim">Симуляция</span>
        <nav className="k3-top-nav" aria-label="Основная навигация">
          <button type="button" onClick={() => onNavigate("/")}>
            Главная
          </button>
          <button type="button" onClick={() => onNavigate("/app")}>
            Анализатор
          </button>
        </nav>
      </header>

      <div className={`k3-grid${mode === "map" ? " k3-map-workspace" : ""}`}>
        <aside className="k3-menu" aria-label="Меню пульта">
          {menu(false)}
        </aside>

        <section className={`k3-stage${mode === "map" ? " has-map-picker" : ""}${osm ? " has-street-map" : ""}${flat && !osm && !satellite ? " has-scheme" : ""}`} aria-labelledby="k3-stage-title">
          <div className="k3-stage-head">
            <h1 id="k3-stage-title">
              {osm ? "Улицы · OpenStreetMap" : satellite ? "Каньонлендс · Landsat 8" : mode === "map" ? "Условная местность" : localModel ? "Своя 3D-модель" : activeDrone.drone_id}
            </h1>
          </div>

          {mode === "map" ? (
            <div className="k3-map-source k3-map-picker">
              <div role="group" aria-label="Демонстрация">
                <span>Демонстрация</span>
                <button type="button" aria-pressed={mapSource === "scheme"} onClick={() => switchSource("scheme")}>Схема</button>
                <button type="button" aria-pressed={mapSource === "terrain"} onClick={() => switchSource("terrain")}>Рельеф</button>
              </div>
              <div role="group" aria-label="Открытые карты и снимки">
                <span>Атлас</span>
                <button type="button" aria-label="Улицы · OpenStreetMap" aria-pressed={osm} onClick={() => switchSource("osm")}>Улицы</button>
                <button type="button" aria-label="Архивный снимок Landsat" aria-pressed={satellite} onClick={() => switchSource("satellite")}>Landsat</button>
              </div>
            </div>
          ) : (
            <div className="k3-map-source">
              {localModel ? (
                <button type="button" onClick={openOverview}>← Вернуться к карте</button>
              ) : (
                <button type="button" onClick={() => { void revealMedia("console", () => { setMode("map"); setMapSource("terrain"); setMapFocus(true); }); }}>
                  ← Показать на рельефе
                </button>
              )}
            </div>
          )}

          <div className={`k3-scene is-${satellite ? "satellite" : mode}`} key={mode === "map" ? mapSource : "model"}>
            {osm ? (
              <Suspense fallback={<p className="k3-street-status" role="status">Открываем карту…</p>}>
                <StreetMap onOpenScheme={() => setMapSource("scheme")} />
              </Suspense>
            ) : flat ? (
              <FlatMap key={mapSource} label={satellite ? "Спутниковый снимок" : "Схема местности"} reduced={reduced}>
                {satellite ? (
                  <figure className="k3-satellite">
                    <img src="/media/landsat-canyonlands.webp" width="1094" height="1250" draggable={false} alt="Снимок Landsat 8: извилистая река Колорадо в каньонах штата Юта" />
                  </figure>
                ) : <TerrainFallback drones={state.drones} selectedId={activeDrone.drone_id} onSelect={choose} />}
              </FlatMap>
            ) : mode === "map" ? (
              <Suspense fallback={<TerrainFallback drones={state.drones} selectedId={activeDrone.drone_id} onSelect={choose} />}>
                <TerrainScene drones={state.drones} selectedId={activeDrone.drone_id} onSelect={choose} relief={relief} reduced={reduced} focus={mapFocus} command={terrainCommand} />
              </Suspense>
            ) : webgl === null ? (
              <DroneFallback view={view} loading />
            ) : webgl ? (
              <Suspense fallback={<DroneFallback view={view} loading />}>
                <ConsoleScene view={view} reduced={reduced} part={part} custom={localModel?.object} />
              </Suspense>
            ) : (
              <DroneFallback view={view} />
            )}
          </div>

          {mode === "drone" && <div className="k3-stage-label">
            <span>{localModel ? "Локальный предпросмотр GLB" : "Условная модель · квадрокоптер"}</span>
            <span>{VIEWS.find((item) => item.id === view)?.label}</span>
          </div>}

          {satellite && <p className="k3-satellite-credit">Landsat 8 · 13 мая 2014 · NASA Earth Observatory / USGS</p>}
          {mode === "map" ? (!flat && (
            <div className="k3-viewbar" role="group" aria-label="Управление рельефом">
              <button type="button" aria-label="Приблизить" onClick={() => terrainAction("zoom-in")}>+</button>
              <button type="button" aria-label="Отдалить" onClick={() => terrainAction("zoom-out")}>−</button>
              <button type="button" onClick={showOverview}>Общий вид</button>
              <button type="button" className={relief ? "is-active" : ""} aria-pressed={relief} onClick={() => setRelief((v) => !v)}>Горизонтали</button>
            </div>
          )) : (
            <div className="k3-viewbar" role="group" aria-label="Ракурс модели">
              {VIEWS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={part !== "camera" && view === item.id ? "is-active" : ""}
                  aria-pressed={part !== "camera" && view === item.id}
                  onClick={() => { setPart(null); setView(item.id); }}
                >
                  {item.label}
                </button>
              ))}
            </div>
          )}

          {mode === "drone" && webgl && !localModel && (
            <div className="k3-part-controls" role="group" aria-label="Детали модели">
              {PARTS.map((item) => (
                <button key={item.id} type="button" aria-pressed={part === item.id} onClick={() => { setPart(item.id); setView(item.view); }}>{item.label}</button>
              ))}
            </div>
          )}

          <button
            ref={triggerRef}
            type="button"
            className="k3-drawer-trigger"
            aria-expanded={drawer}
            aria-controls="k3-drawer"
            onClick={() => setDrawer(true)}
          >
            Аппараты
          </button>
        </section>

        <aside className="k3-info" aria-live="polite">
          {osm ? (
            <>
              <h2 className="k3-info-place">OpenStreetMap</h2>
              <p className="k3-info-note">Начальный вид — Париж.</p>
            </>
          ) : satellite ? (
            <>
              <h2 className="k3-info-place">Каньонлендс, Юта</h2>
              <p className="k3-info-note">Излучина реки Колорадо на архивном спутниковом снимке.</p>
              <dl className="k3-facts">
                <div><dt>Спутник</dt><dd>Landsat 8</dd></div>
                <div><dt>Снято</dt><dd>13 мая 2014</dd></div>
              </dl>
              <a className="k3-secondary k3-source-link" href="https://science.nasa.gov/earth/earth-observatory/the-loop-83875/" target="_blank" rel="noreferrer">Источник NASA</a>
            </>
          ) : (
            <>
              {mode === "drone" && localModel ? <h2>Своя модель</h2> : (
                <>
                  <h2>{activeDrone.drone_id}</h2>
                  <p className={`k3-status tone-text-${meta.tone}`}>
                    <i className={`k3-dot tone-${meta.tone}`} aria-hidden="true" />
                    {meta.label}
                  </p>
                  <div className={`k3-battery tone-${batteryTone(battery)}`}>
                    <div><strong>{battery}%</strong><span>заряд</span></div>
                    <i style={{ width: `${Math.max(3, Math.min(100, battery))}%` }} />
                  </div>
                </>
              )}
              {mode === "drone" && webgl && !localModel && (
                <div className="k3-part-inspector">
                  <h3>Детали модели</h3>
                  <p aria-live="polite">{PARTS.find((item) => item.id === part)?.description ?? "Выберите деталь, чтобы рассмотреть её крупнее."}</p>
                </div>
              )}
              {mode === "map" && (
                <button type="button" className="k3-secondary" onClick={openModel}>Карточка аппарата</button>
              )}
              {mode === "drone" && (
                <div className="k3-local-model">
                  {!localModel && <h3>Своя 3D-модель</h3>}
                  <p>{localModel
                    ? "Перетащите для вращения, колесо или щипок меняют масштаб."
                    : "GLB 2.0 до 25 МБ. Файл открывается только в браузере и хранится до выхода из «Пульта»."}</p>
                  {localModel && <p className="k3-local-model-name">{localModel.name}</p>}
                  {webgl ? (
                    <label className="k3-secondary k3-model-upload">
                      <input type="file" accept=".glb,model/gltf-binary" aria-label="Загрузить 3D-модель" disabled={modelBusy} onChange={(event) => {
                        const file = event.currentTarget.files?.[0];
                        event.currentTarget.value = "";
                        if (file) void openLocalModel(file);
                      }} />
                      {modelBusy ? "Открываем модель…" : localModel ? "Заменить GLB" : "Загрузить GLB"}
                    </label>
                  ) : <p>Для своей модели нужен WebGL.</p>}
                  {localModel && <button className="k3-secondary" type="button" disabled={modelBusy} onClick={() => {
                    setLocalModel(null);
                    setPart(null);
                    setView("perspective");
                    setModelError(null);
                  }}>Вернуть демонстрационную модель</button>}
                  {modelError && <p role="alert" className="k3-model-error">{modelError}</p>}
                </div>
              )}
            </>
          )}
        </aside>
      </div>

      {drawer && (
        <div className="k3-drawer-layer">
          <button
            type="button"
            className="k3-backdrop"
            aria-label="Закрыть меню аппаратов"
            onClick={() => {
              setDrawer(false);
              triggerRef.current?.focus();
            }}
          />
          <div
            id="k3-drawer"
            ref={drawerRef}
            className="k3-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Аппараты"
          >
            {menu(true)}
          </div>
        </div>
      )}
    </main>
  );
}
