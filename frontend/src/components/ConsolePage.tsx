import { useEffect, useState } from "react";
import "../styles-console.css";
import { findingKey, SectorMap } from "./SectorMap";
import {
  batteryTone,
  findingTone,
  getSwarmState,
  isCivilFinding,
  presetSwarm,
  reportUrl,
  statusMeta,
  stepSwarm,
  triggerIncident,
  type SwarmFinding,
  type SwarmState,
} from "../lib/swarm";

type Props = {
  onNavigate: (path: string) => void;
};

let initialLoad: Promise<SwarmState> | null = null;

function loadInitial() {
  if (!initialLoad) {
    initialLoad = getSwarmState().then((state) =>
      state.metrics.tick === 0 ? stepSwarm(10) : state,
    );
  }
  return initialLoad;
}

function severityLabel(finding: SwarmFinding) {
  return findingTone(finding.label);
}

export function ConsolePage({ onNavigate }: Props) {
  const [state, setState] = useState<SwarmState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(true);
  const [busy, setBusy] = useState(false);
  const [selectedDrone, setSelectedDrone] = useState<string | null>(null);
  const [selectedFinding, setSelectedFinding] = useState<string | null>(null);
  const [clock, setClock] = useState(() => new Date());

  useEffect(() => {
    let live = true;
    loadInitial()
      .then((next) => {
        if (!live) return;
        setState(next);
        setSelectedDrone(next.drones[0]?.drone_id ?? null);
        const first = next.findings.filter((item) => isCivilFinding(item.label)).at(-1);
        if (first) setSelectedFinding(findingKey(first));
      })
      .catch((reason: Error) => live && setError(reason.message));
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    const timer = window.setInterval(() => setClock(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!running || !state) return;
    const timer = window.setInterval(() => {
      stepSwarm(1)
        .then((next) => {
          setState(next);
          setError(null);
        })
        .catch((reason: Error) => setError(reason.message));
    }, 2600);
    return () => window.clearInterval(timer);
  }, [running, state]);

  const run = (action: () => Promise<SwarmState>) => {
    setBusy(true);
    action()
      .then((next) => {
        setState(next);
        setError(null);
      })
      .catch((reason: Error) => setError(reason.message))
      .finally(() => setBusy(false));
  };

  if (error && !state) {
    return (
      <main className="k2-console" id="main">
        <div className="k2-boot">
          <p>{error}</p>
          <button className="btn btn-primary" onClick={() => window.location.reload()}>
            Повторить
          </button>
        </div>
      </main>
    );
  }

  if (!state) {
    return (
      <main className="k2-console" id="main">
        <div className="k2-boot">Сверка с сектором…</div>
      </main>
    );
  }

  const findings = state.findings
    .filter((item) => isCivilFinding(item.label))
    .slice()
    .reverse();
  const activeDrone =
    state.drones.find((drone) => drone.drone_id === selectedDrone) ?? state.drones[0];
  const activeFinding =
    findings.find((finding) => findingKey(finding) === selectedFinding) ??
    findings[0] ??
    null;

  const activateDrone = (id: string) => {
    setSelectedDrone(id);
    setSelectedFinding(null);
  };

  return (
    <main className="k2-console" id="main">
      <header className="k2-top">
        <button className="k2-brand" onClick={() => onNavigate("/")} aria-label="KARDON, на витрину">
          <span className="k2-brand-mark">K</span>
          <span className="k2-brand-word">KARDON</span>
          <span className="k2-brand-sub">пульт</span>
        </button>

        <div className="k2-sector">
          <span>Демо-сектор · Алтай <b className="k2-sim">Симуляция</b></span>
          <small>57.12 N / 83.63 E</small>
        </div>

        <div className={`k2-link-state ${running ? "is-live" : "is-paused"}`}>
          <i aria-hidden="true" />
          <span>{running ? "на связи" : "пауза"}</span>
          <small>
            {state.metrics.active}/{state.metrics.total_drones}
          </small>
        </div>

        <time className="k2-clock">
          {clock.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}
        </time>

        <div className="k2-top-actions">
          <button className="k2-exit" onClick={() => onNavigate("/app")}>
            Анализатор
          </button>
          <button className="k2-exit" onClick={() => onNavigate("/")}>
            На витрину
          </button>
        </div>
      </header>

      <div className="k2-grid">
        <aside className="k2-rail k2-drones" aria-label="Аппараты">
          <div className="k2-rail-head">
            <span>Аппараты</span>
            <span>{state.drones.length}</span>
          </div>

          <div className="k2-drone-list">
            {state.drones.map((drone) => {
              const meta = statusMeta(drone.status);
              const battery = Math.round(drone.battery);
              return (
                <button
                  key={drone.drone_id}
                  className={`k2-drone ${selectedDrone === drone.drone_id ? "is-selected" : ""}`}
                  onClick={() => activateDrone(drone.drone_id)}
                  aria-pressed={selectedDrone === drone.drone_id}
                >
                  <span className="k2-drone-top">
                    <span className={`k2-dot tone-${meta.tone}`} aria-hidden="true" />
                    <span className="k2-drone-id">{drone.drone_id}</span>
                    <span className="k2-drone-battery">{battery}%</span>
                  </span>
                  <span className={`k2-drone-status tone-text-${meta.tone}`}>{meta.label}</span>
                  <span className="k2-battery" aria-hidden="true">
                    <i
                      className={`tone-${batteryTone(battery)}`}
                      style={{ width: `${Math.max(3, Math.min(100, battery))}%` }}
                    />
                  </span>
                </button>
              );
            })}
          </div>

          <div className="k2-drone-actions">
            <div className="k2-rail-head is-sub">
              <span>{activeDrone.drone_id}</span>
              <span>{activeDrone.remaining_points} точек</span>
            </div>
            <div className="k2-action-row">
              <button disabled={busy} onClick={() => run(() => triggerIncident("failure", activeDrone.drone_id))}>
                Отказ
              </button>
              <button disabled={busy} onClick={() => run(() => triggerIncident("spoof", activeDrone.drone_id))}>
                GPS
              </button>
              <button disabled={busy} onClick={() => run(() => triggerIncident("geofence", activeDrone.drone_id))}>
                Геозона
              </button>
            </div>
          </div>
        </aside>

        <section className="k2-stage" aria-label="Карта сектора">
          <SectorMap
            state={state}
            selectedDrone={activeDrone.drone_id}
            selectedFinding={activeFinding ? findingKey(activeFinding) : null}
            onSelectDrone={activateDrone}
            onSelectFinding={setSelectedFinding}
          />

          <div className="k2-map-stats" aria-live="polite">
            <div>
              <span>Покрытие</span>
              <strong>{state.metrics.coverage.toFixed(1)}%</strong>
            </div>
            <div>
              <span>Тик</span>
              <strong>{state.metrics.tick}</strong>
            </div>
            <div>
              <span>Батарея</span>
              <strong>{Math.round(state.metrics.avg_battery)}%</strong>
            </div>
          </div>

          <div className="k2-map-legend" aria-hidden="true">
            <span>
              <i className="tone-green" /> в работе
            </span>
            <span>
              <i className="tone-amber" /> заряд
            </span>
            <span>
              <i className="tone-red" /> тревога
            </span>
          </div>

          {activeFinding && (
            <div className="k2-map-selection" role="status">
              <span className={`tone-text-${severityLabel(activeFinding)}`}>
                {activeFinding.label}
              </span>
              <small>
                {activeFinding.drone_id} · {Math.round(activeFinding.confidence * 100)}% · тик{" "}
                {activeFinding.tick}
              </small>
            </div>
          )}
        </section>

        <aside className="k2-rail k2-feed" aria-label="Инциденты и управление">
          <div className="k2-rail-head">
            <span>Инциденты</span>
            <span>{findings.length}</span>
          </div>

          <div className="k2-feed-list">
            {findings.length === 0 && <p className="k2-empty">Сектор чист.</p>}
            {findings.map((finding) => {
              const key = findingKey(finding);
              const tone = severityLabel(finding);
              return (
                <button
                  key={key}
                  className={`k2-feed-item ${selectedFinding === key ? "is-selected" : ""}`}
                  onClick={() => {
                    setSelectedFinding(key);
                    setSelectedDrone(finding.drone_id);
                  }}
                  aria-pressed={selectedFinding === key}
                >
                  <span className="k2-feed-top">
                    <i className={`k2-dot tone-${tone}`} aria-hidden="true" />
                    <strong>{finding.label}</strong>
                    <span>{Math.round(finding.confidence * 100)}%</span>
                  </span>
                  <span className="k2-feed-meta">
                    {finding.drone_id} · тик {finding.tick}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="k2-console-actions">
            {error && <p className="k2-error">{error}</p>}
            <div className="k2-action-row">
              <button disabled={busy} onClick={() => run(() => stepSwarm(1))}>
                Шаг +1
              </button>
              <button onClick={() => setRunning((value) => !value)}>
                {running ? "Пауза" : "Старт"}
              </button>
            </div>
            <div className="k2-action-row">
              <button disabled={busy} onClick={() => run(() => presetSwarm("patrol"))}>
                Патруль
              </button>
              <a href={reportUrl()} download>
                Отчёт
              </a>
            </div>
          </div>
        </aside>
      </div>
    </main>
  );
}
