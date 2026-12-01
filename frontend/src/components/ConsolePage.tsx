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
import type { ConsoleView } from "./ConsoleScene";
import {
  batteryTone,
  getSwarmState,
  isCivilFinding,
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

function ViewDiagram({ view }: { view: ConsoleView }) {
  const label = VIEWS.find((item) => item.id === view)?.label ?? "Перспектива";
  return (
    <figure className={`k3-diagram is-${view}`} aria-label={`Схема аппарата, вид ${label}`}>
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <g className="k3-diagram-drone">
          <circle cx="31" cy="31" r="12" />
          <circle cx="89" cy="31" r="12" />
          <circle cx="31" cy="89" r="12" />
          <circle cx="89" cy="89" r="12" />
          <path d="M40 40 55 55M80 40 65 55M40 80 55 65M80 80 65 65" />
          <ellipse cx="60" cy="60" rx="15" ry="10" />
          <circle cx="60" cy="65" r="3" />
        </g>
        {view === "top" && <circle className="k3-diagram-axis" cx="60" cy="60" r="38" />}
        {view === "side" && (
          <g className="k3-diagram-axis">
            <path d="M18 60h84" />
            <path d="m96 55 6 5-6 5" />
          </g>
        )}
        {view === "perspective" && (
          <g className="k3-diagram-axis">
            <path d="m22 92 76-64" />
            <circle cx="60" cy="60" r="3.5" />
          </g>
        )}
      </svg>
      <figcaption>Схема · {label}</figcaption>
    </figure>
  );
}

function DroneFallback({ view, loading }: { view: ConsoleView; loading?: boolean }) {
  return (
    <div className={`k3-fallback is-${view}`}>
      <svg viewBox="0 0 400 320" role="img" aria-label="Статичная схема демонстрационного аппарата">
        <g className="fb-persp">
          <ellipse className="fb-shadow" cx="205" cy="245" rx="112" ry="20" />
          <ellipse className="fb-body" cx="200" cy="164" rx="72" ry="34" transform="rotate(-12 200 164)" />
          <path className="fb-arm" d="M146 154 96 116M254 154l50-38M146 176l-50 38M254 176l50 38" />
          <g className="fb-rotor">
            <ellipse cx="92" cy="112" rx="35" ry="8" />
            <ellipse cx="308" cy="112" rx="35" ry="8" />
            <ellipse cx="92" cy="218" rx="35" ry="8" />
            <ellipse cx="308" cy="218" rx="35" ry="8" />
          </g>
          <path className="fb-canopy" d="M162 151c15-14 60-18 78-2-19 7-51 8-78 2Z" />
          <circle className="fb-lens" cx="194" cy="190" r="9" />
        </g>
        <g className="fb-side">
          <ellipse className="fb-shadow" cx="200" cy="250" rx="118" ry="15" />
          <path className="fb-arm" d="M112 176 64 134M288 176l48-42" />
          <ellipse className="fb-body" cx="200" cy="176" rx="90" ry="30" />
          <path className="fb-canopy" d="M139 171c20-22 94-26 124-6-35 10-83 10-124 6Z" />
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
          <ellipse className="fb-body" cx="200" cy="170" rx="43" ry="64" />
          <path className="fb-canopy" d="M181 126c13-10 25-10 38 0-12 7-26 7-38 0Z" />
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

export function ConsolePage({ onNavigate }: Props) {
  const [state, setState] = useState<SwarmState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [overview, setOverview] = useState(true);
  const [view, setView] = useState<ConsoleView>("perspective");
  const [drawer, setDrawer] = useState(false);
  const [webgl, setWebgl] = useState<boolean | null>(null);
  const [reduced, setReduced] = useState(false);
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
  const charging = state.drones.filter((drone) => drone.status === "charging").length;
  const incidents = state.findings.filter((finding) => isCivilFinding(finding.label)).length;
  const activeCount = state.drones.filter((drone) => drone.status === "active").length;

  const choose = (id: string) => {
    setSelectedId(id);
    setOverview(false);
    if (drawer) {
      setDrawer(false);
      requestAnimationFrame(() => triggerRef.current?.focus());
    }
  };

  const showOverview = () => {
    setOverview(true);
    setSelectedId(null);
    if (drawer) setDrawer(false);
  };

  const showFleet = () => {
    setOverview(false);
    if (!selectedId) setSelectedId(state.drones[0]?.drone_id ?? null);
    if (drawer) setDrawer(false);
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
        <p className="k3-menu-label">Контур</p>
        <button
          type="button"
          className={`k3-nav ${overview ? "is-active" : ""}`}
          aria-pressed={overview}
          onClick={showOverview}
        >
          Обзор
          <span>{state.drones.length}</span>
        </button>
        <button
          type="button"
          className={`k3-nav ${!overview ? "is-active" : ""}`}
          aria-pressed={!overview}
          onClick={showFleet}
        >
          Аппараты
          <span>{state.drones.length}</span>
        </button>
      </div>

      <div className="k3-menu-block k3-units-block">
        <p className="k3-menu-label">Состав</p>
        <div className="k3-unit-list">
          {state.drones.map((drone) => {
            const info = statusMeta(drone.status);
            const value = Math.round(drone.battery);
            const selected = !overview && drone.drone_id === activeDrone.drone_id;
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

      <div className="k3-menu-foot">
        <span>MissionRunner · mock</span>
        <span>Локальные демо-данные</span>
      </div>
    </div>
  );

  return (
    <main className="k3-console" id="main">
      <header className="k3-top">
        <button type="button" className="k3-brand" onClick={() => onNavigate("/")}>
          <span className="k3-brand-mark">K</span>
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

      <div className="k3-grid">
        <aside className="k3-menu" aria-label="Меню пульта">
          {menu(false)}
        </aside>

        <section className="k3-stage" aria-labelledby="k3-stage-title">
          <div className="k3-stage-head">
            <div>
              <h1 id="k3-stage-title">{overview ? "Парк аппаратов" : activeDrone.drone_id}</h1>
            </div>
            <span className={`k3-state tone-text-${meta.tone}`}>
              <i className={`k3-dot tone-${meta.tone}`} aria-hidden="true" />
              {overview ? `${activeCount} в работе` : meta.label}
            </span>
          </div>

          <div className="k3-scene">
            {webgl === null ? (
              <DroneFallback view={view} loading />
            ) : webgl ? (
              <Suspense fallback={<DroneFallback view={view} loading />}>
                <ConsoleScene view={view} reduced={reduced} />
              </Suspense>
            ) : (
              <DroneFallback view={view} />
            )}
          </div>

          <div className="k3-stage-label">
            <span>Условная модель · квадрокоптер</span>
            <span>{VIEWS.find((item) => item.id === view)?.label}</span>
          </div>

          <div className="k3-viewbar" role="group" aria-label="Ракурс модели">
            {VIEWS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={view === item.id ? "is-active" : ""}
                aria-pressed={view === item.id}
                onClick={() => setView(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>

          <ViewDiagram view={view} />

          <button
            ref={triggerRef}
            type="button"
            className="k3-drawer-trigger"
            aria-expanded={drawer}
            aria-controls="k3-drawer"
            onClick={() => {
              setOverview(false);
              setDrawer(true);
            }}
          >
            Аппараты
            <span>{activeDrone.drone_id}</span>
          </button>
        </section>

        <aside className="k3-info" aria-live="polite">
          {overview ? (
            <>
              <h2>
                {state.drones.length}
                <span>аппаратов</span>
              </h2>
              <p className="k3-info-note">
                Демонстрационный парк для просмотра модели и карточек аппаратов.
              </p>
              <dl className="k3-stats">
                <div>
                  <dt>В работе</dt>
                  <dd>{activeCount}</dd>
                </div>
                <div>
                  <dt>На зарядке</dt>
                  <dd>{charging}</dd>
                </div>
                <div>
                  <dt>Батарея</dt>
                  <dd>{Math.round(state.metrics.avg_battery)}%</dd>
                </div>
                <div>
                  <dt>Покрытие</dt>
                  <dd>{state.metrics.coverage.toFixed(1)}%</dd>
                </div>
                <div>
                  <dt>Наблюдения</dt>
                  <dd>{incidents}</dd>
                </div>
                <div>
                  <dt>Тик</dt>
                  <dd>{state.metrics.tick}</dd>
                </div>
              </dl>
              <button type="button" className="k3-secondary" onClick={showFleet}>
                Выбрать аппарат
              </button>
            </>
          ) : (
            <>
              <p className="k3-eyebrow">Аппарат</p>
              <h2>{activeDrone.drone_id}</h2>
              <p className={`k3-status tone-text-${meta.tone}`}>
                <i className={`k3-dot tone-${meta.tone}`} aria-hidden="true" />
                {meta.label}
              </p>

              <div className={`k3-battery tone-${batteryTone(battery)}`}>
                <div>
                  <strong>{battery}%</strong>
                  <span>заряд</span>
                </div>
                <i style={{ width: `${Math.max(3, Math.min(100, battery))}%` }} />
              </div>

              <dl className="k3-facts">
                <div>
                  <dt>Позиция</dt>
                  <dd>
                    {activeDrone.lat.toFixed(4)} N
                    <br />
                    {activeDrone.lon.toFixed(4)} E
                  </dd>
                </div>
                <div>
                  <dt>Маршрут</dt>
                  <dd>{activeDrone.remaining_points} точек</dd>
                </div>
                <div>
                  <dt>Режим</dt>
                  <dd>{state.config.mode}</dd>
                </div>
                <div>
                  <dt>Источник</dt>
                  <dd>MissionRunner · mock</dd>
                </div>
              </dl>

              <p className="k3-info-note">
                Демонстрационные данные. Не телеметрия реального аппарата.
              </p>

              <button type="button" className="k3-secondary" onClick={showOverview}>
                Вернуться в обзор
              </button>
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
