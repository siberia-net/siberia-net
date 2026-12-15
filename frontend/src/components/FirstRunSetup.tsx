import { useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import {
  cancelModelDownload,
  completeSetup,
  getModelCatalog,
  getModelDownload,
  getSetupState,
  startModelDownload,
  type ModelCatalog,
  type ModelJob,
  type SetupState,
} from "../lib/api";
import { errorMessage, formatMb } from "../lib/format";
import { getDemoStatus } from "../lib/demoApi";
import { ContourBand } from "./ContourBand";

type Phase = "loading" | "ready" | "choose" | "installing" | "verifying" | "done" | "error";

const ACTIVE_STATES = new Set(["queued", "downloading", "verifying"]);

type Props = { force?: boolean; onClose: () => void; onOpenDemos?: () => void };

export function FirstRunSetup({ force = false, onClose, onOpenDemos }: Props) {
  const [catalog, setCatalog] = useState<ModelCatalog | null>(null);
  const [setupState, setSetupState] = useState<SetupState | null>(null);
  const [demoAvailable, setDemoAvailable] = useState(false);
  const [phase, setPhase] = useState<Phase>("loading");
  const [kitId, setKitId] = useState("");
  const [jobs, setJobs] = useState<Record<string, ModelJob>>({});
  const [currentId, setCurrentId] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const mountedRef = useRef(true);
  const closeRef = useRef(onClose);
  const cancelRef = useRef(false);
  const panelRef = useRef<HTMLDivElement>(null);
  closeRef.current = onClose;

  useEffect(() => {
    mountedRef.current = true;
    panelRef.current?.focus();
    return () => {
      mountedRef.current = false;
      cancelRef.current = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getModelCatalog(false), getSetupState(), getDemoStatus().catch(() => null)])
      .then(([data, state, demoStatus]) => {
        if (cancelled) return;
        setDemoAvailable(Boolean(demoStatus?.visible && demoStatus?.pack?.ok));
        setCatalog(data);
        const kits = data.kits ?? [];
        const preferred =
          kits.find((kit) => kit.recommended && kit.missing.length) ??
          kits.find((kit) => kit.recommended) ??
          kits.find((kit) => kit.missing.length) ??
          kits[0];
        setKitId(preferred?.id ?? "");
        setSetupState(state);
        if (!force && !state.needs_setup) {
          closeRef.current();
          return;
        }
        if (state.mode === "ready" && state.bundle?.ready) {
          setPhase("ready");
          return;
        }
        setPhase("choose");
      })
      .catch((exc: unknown) => {
        if (cancelled) return;
        setError(errorMessage(exc));
        setPhase("error");
      });
    return () => {
      cancelled = true;
    };
  }, [force]);

  const kit = catalog?.kits?.find((item) => item.id === kitId) ?? null;
  const kitModels = catalog && kit ? catalog.models.filter((item) => kit.models.includes(item.id)) : [];
  const busy = phase === "installing" || phase === "verifying";

  const finish = async (skipped: boolean) => {
    try {
      await completeSetup(skipped);
      if (!mountedRef.current) return;
      if (skipped) {
        onClose();
        return;
      }
      try {
        const data = await getModelCatalog(false);
        if (mountedRef.current) setCatalog(data);
      } catch {
        // каталог обновится при следующем открытии
      }
      if (mountedRef.current) setPhase("done");
    } catch (exc) {
      if (!mountedRef.current) return;
      setError(errorMessage(exc));
      setPhase("error");
    }
  };

  const verifyAndFinish = async () => {
    if (!mountedRef.current) return;
    setPhase("verifying");
    setMessage("Проверяем SHA-256 установленных файлов…");
    try {
      const data = await getModelCatalog(true);
      if (!mountedRef.current) return;
      setCatalog(data);
      if (data.counts.mismatch > 0) {
        setError(
          `Не совпал SHA-256 у ${data.counts.mismatch} файлов. Повторите установку или проверьте реестр в настройках.`,
        );
        setMessage("");
        setPhase("choose");
        return;
      }
      setMessage("");
      await finish(false);
    } catch (exc) {
      if (!mountedRef.current) return;
      setError(errorMessage(exc));
      setMessage("");
      setPhase("choose");
    }
  };

  const install = async () => {
    if (!catalog || !kit) return;
    setError("");
    const queue = kit.missing.filter(Boolean);
    if (queue.length === 0) {
      await verifyAndFinish();
      return;
    }
    cancelRef.current = false;
    setPhase("installing");
    for (const modelId of queue) {
      if (!mountedRef.current || cancelRef.current) return;
      setCurrentId(modelId);
      setMessage(`Загружаем ${modelId}`);
      try {
        let job = await startModelDownload(modelId);
        if (!mountedRef.current) return;
        setJobs((previous) => ({ ...previous, [modelId]: job }));
        while (ACTIVE_STATES.has(job.state)) {
          await new Promise((resolve) => window.setTimeout(resolve, 600));
          if (!mountedRef.current) return;
          if (cancelRef.current) {
            job = await cancelModelDownload(modelId);
            if (!mountedRef.current) return;
            setJobs((previous) => ({ ...previous, [modelId]: job }));
            setCurrentId("");
            setMessage("Установка остановлена. Загруженные файлы сохранены — её можно продолжить.");
            setPhase("choose");
            return;
          }
          job = await getModelDownload(modelId);
          if (!mountedRef.current) return;
          setJobs((previous) => ({ ...previous, [modelId]: job }));
        }
        if (job.state !== "done") {
          setError(job.message || `Не удалось загрузить ${modelId}.`);
          setCurrentId("");
          setMessage("");
          setPhase("choose");
          return;
        }
      } catch (exc) {
        if (!mountedRef.current) return;
        setError(errorMessage(exc));
        setCurrentId("");
        setMessage("");
        setPhase("choose");
        return;
      }
    }
    setCurrentId("");
    await verifyAndFinish();
  };

  const stopInstall = () => {
    if (phase === "installing") cancelRef.current = true;
  };

  const finishReady = async (target: "work" | "demos" = "work") => {
    try {
      await completeSetup(false);
      if (!mountedRef.current) return;
      onClose();
      if (target === "demos") onOpenDemos?.();
    } catch (exc) {
      if (mountedRef.current) setError(errorMessage(exc));
    }
  };

  const onKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "Escape" || busy) return;
    event.stopPropagation();
    if (phase === "ready") {
      void finishReady("work");
    } else if (phase === "choose" || phase === "error") {
      if (force) onClose();
      else void finish(true);
    } else if (phase === "done") {
      onClose();
    }
  };

  const system = catalog?.system;
  const gpu = system?.gpu ?? catalog?.hardware?.gpu ?? null;
  const ramMb = system?.ram_mb ?? catalog?.hardware?.ram_mb ?? null;
  const bundle = setupState?.bundle ?? null;
  const ready = phase === "ready" && bundle;

  return (
    <div className="setup-overlay" role="dialog" aria-modal="true" aria-labelledby="setup-title" onKeyDown={onKeyDown}>
      <div className="setup-panel" ref={panelRef} tabIndex={-1}>
        <ContourBand tone="pollen" className="setup-band" seed={23} />
        <header className="setup-head">
          {ready ? (
            <div>
              <span className="setup-eyebrow mono">Локальная установка · KARDON {bundle.pack.manifest?.pack_version || "2.0.0"}</span>
              <h1 id="setup-title">KARDON готов к работе</h1>
              <p>
                Локальные модели, база данных и анализ изображений уже установлены и проверены. Настройка не
                требуется — начните работу или посмотрите готовые демонстрации возможностей KARDON.
              </p>
            </div>
          ) : (
            <div>
              <span className="setup-eyebrow mono">Первый запуск · KARDON</span>
              <h1 id="setup-title">Локальные модели для работы без облака</h1>
              <p>
                KARDON определит оборудование, предложит подходящий комплект, скачает недостающие файлы и проверит
                SHA-256. Всё остаётся на этом компьютере.
              </p>
            </div>
          )}
          {!busy && (
            <button
              type="button"
              className="setup-close"
              aria-label="Закрыть мастер"
              onClick={() => {
                if (phase === "ready") {
                  void finishReady("work");
                } else if (phase === "choose" || phase === "error") {
                  if (force) onClose();
                  else void finish(true);
                } else {
                  onClose();
                }
              }}
            >
              ×
            </button>
          )}
        </header>

        {phase === "loading" && (
          <div className="setup-loading" role="status">
            <span className="terrain-loader" aria-hidden="true" />
            <p>Проверяем оборудование и реестр моделей…</p>
          </div>
        )}

        {phase === "error" && (
          <div className="setup-body">
            <p className="workspace-alert" role="alert">
              {error || "Не удалось получить каталог моделей."}
            </p>
            <div className="setup-actions">
              <button type="button" className="btn" onClick={onClose}>
                Закрыть
              </button>
            </div>
          </div>
        )}

        {ready && (
          <div className="setup-body">
            <div className="setup-ready" role="status">
              <span className="setup-done-mark" aria-hidden="true" />
              <ul className="setup-ready-checks">
                {bundle.checks.map((check) => (
                  <li key={check.id} className={check.ok ? "is-ok" : check.required ? "is-bad" : "is-warn"}>
                    <span className="setup-ready-dot" aria-hidden="true" />
                    <b>{check.label}</b>
                    <em>{check.detail}</em>
                  </li>
                ))}
              </ul>
              <p className="setup-ready-system">
                Режим вычислений: <b>{bundle.system.provider_label}</b>
                {bundle.system.ram_mb ? <> · ОЗУ {Math.round(bundle.system.ram_mb / 1024)} ГБ</> : null}
                {bundle.system.gpu ? <> · {bundle.system.gpu.name}</> : null}
              </p>
              <details className="setup-ready-details">
                <summary>Технические подробности</summary>
                <dl>
                  <div><dt>Комплект моделей</dt><dd>{bundle.pack.manifest?.components ?? 0} компонентов · {formatMb((bundle.pack.verified_bytes || 0) / (1024 * 1024))}</dd></div>
                  <div><dt>Провайдеры OnnxRuntime</dt><dd>{bundle.system.provider_details.join(", ") || "CPUExecutionProvider"}</dd></div>
                  <div><dt>Каталог моделей</dt><dd>{bundle.pack.models_dir || "—"}</dd></div>
                  <div><dt>Проверено</dt><dd>{bundle.checked_at}</dd></div>
                </dl>
              </details>
              {error ? <p className="workspace-alert" role="alert">{error}</p> : null}
              <div className="setup-actions">
                <button type="button" className="btn btn-primary" onClick={() => void finishReady("work")}>
                  Начать работу
                </button>
                {onOpenDemos && demoAvailable ? (
                  <button type="button" className="btn" onClick={() => void finishReady("demos")}>
                    Посмотреть возможности KARDON
                  </button>
                ) : null}
              </div>
              {onOpenDemos && demoAvailable ? (
                <p className="setup-ready-system">
                  Демонстрации — готовые учебные фотографии, документы, 3D и научный эксперимент; их можно открыть в любой момент из раздела «Демонстрации».
                </p>
              ) : null}
            </div>
          </div>
        )}

        {catalog && !ready && phase !== "loading" && phase !== "error" && (
          <div className="setup-body">
            {phase === "done" ? (
              <div className="setup-done" role="status">
                <span className="setup-done-mark" aria-hidden="true" />
                <h2>KARDON готов к работе</h2>
                <p>
                  Файлы реестра на диске: {catalog.counts.present} из {catalog.counts.tracked}. SHA-256 подтверждён у{" "}
                  {catalog.counts.ok}. Мастер можно открыть снова в «Настройки → Модели».
                </p>
                <div className="setup-actions">
                  <button type="button" className="btn btn-primary" onClick={onClose}>
                    Открыть рабочее пространство
                  </button>
                  {onOpenDemos && demoAvailable ? (
                    <button type="button" className="btn" onClick={() => { onClose(); onOpenDemos(); }}>
                      Посмотреть возможности KARDON
                    </button>
                  ) : null}
                </div>
              </div>
            ) : (
              <>
                <section className="setup-system" aria-label="Оборудование">
                  <div className="setup-stat">
                    <span>ОЗУ</span>
                    <b>{ramMb ? `${(ramMb / 1024).toFixed(0)} ГБ` : "—"}</b>
                  </div>
                  <div className="setup-stat">
                    <span>Видеокарта</span>
                    <b>{gpu ? gpu.name : "не найдена"}</b>
                    <em className="mono">{gpu ? `${(gpu.vram_mb / 1024).toFixed(0)} ГБ VRAM` : "инференс на CPU"}</em>
                  </div>
                  <div className="setup-stat">
                    <span>Свободно на диске</span>
                    <b>{system?.disk_free_gb != null ? `${system.disk_free_gb} ГБ` : "—"}</b>
                  </div>
                  <div className="setup-stat">
                    <span>Модели на диске</span>
                    <b>
                      {catalog.counts.present} из {catalog.counts.tracked}
                    </b>
                  </div>
                </section>

                <section aria-labelledby="setup-kits-title">
                  <h2 id="setup-kits-title" className="setup-subhead">
                    Комплект моделей
                  </h2>
                  <div className="setup-kits" role="radiogroup" aria-label="Комплект моделей">
                    {(catalog.kits ?? []).map((option) => (
                      <label
                        key={option.id}
                        className={`setup-kit${option.id === kitId ? " is-active" : ""}${
                          !option.fits_disk ? " is-disabled" : ""
                        }`}
                      >
                        <input
                          type="radio"
                          name="setup-kit"
                          value={option.id}
                          checked={option.id === kitId}
                          disabled={!option.fits_disk || phase !== "choose"}
                          onChange={() => setKitId(option.id)}
                        />
                        <span className="setup-kit-body">
                          <span className="setup-kit-title">
                            <b>{option.title}</b>
                            {option.recommended ? <i className="model-badge is-ok">рекомендован</i> : null}
                          </span>
                          <span className="setup-kit-meta mono">
                            {option.total} моделей · {formatMb(option.total_mb)} · на диске {option.present} из{" "}
                            {option.total}
                          </span>
                          <span className="setup-kit-note">
                            {option.recommended
                              ? "Подходит по памяти видеокарты и свободному месту."
                              : !option.fits_gpu
                                ? "Часть моделей будет работать на CPU."
                                : "Недостаточно свободного места на диске."}
                          </span>
                        </span>
                      </label>
                    ))}
                  </div>
                </section>

                {kit && (
                  <section className="setup-selected" aria-label="Состав комплекта">
                    <div className="setup-selected-head">
                      <h2>«{kit.title}»</h2>
                      <span className="mono">
                        {kit.missing.length ? `к загрузке ${formatMb(kit.missing_mb)}` : "всё уже на диске"}
                      </span>
                    </div>
                    <ul className="setup-models">
                      {kitModels.map((item) => {
                        const job = jobs[item.id];
                        const active = currentId === item.id || Boolean(job && ACTIVE_STATES.has(job.state));
                        const percent = Math.max(0, Math.min(100, Math.round(job?.percent || 0)));
                        return (
                          <li key={item.id} className={item.exists ? "is-present" : ""}>
                            <span className="setup-model-name mono">{item.id}</span>
                            <span className="setup-model-state">
                              {item.exists
                                ? `${formatMb(item.size_mb)} · на диске`
                                : active
                                  ? `${job?.state === "verifying" ? "проверка SHA-256" : "загрузка"} ${percent}%`
                                  : `${formatMb(item.size_mb)} · будет загружена`}
                            </span>
                            {active && (
                              <span
                                className="setup-model-bar"
                                role="progressbar"
                                aria-valuemin={0}
                                aria-valuemax={100}
                                aria-valuenow={percent}
                              >
                                <span style={{ transform: `scaleX(${percent / 100})` }} />
                              </span>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </section>
                )}

                {error ? (
                  <p className="workspace-alert" role="alert">
                    {error}
                  </p>
                ) : null}
                {message ? (
                  <p className="setup-message mono" role="status">
                    {message}
                  </p>
                ) : null}

                <footer className="setup-actions">
                  {busy ? (
                    <button type="button" className="btn" onClick={stopInstall} disabled={phase === "verifying"}>
                      {phase === "installing" ? "Остановить загрузку" : "Проверяем целостность…"}
                    </button>
                  ) : (
                    <>
                      <button type="button" className="btn ghost" onClick={() => void finish(true)}>
                        Настроить позже
                      </button>
                      <button
                        type="button"
                        className="btn btn-primary"
                        disabled={!kit || !kit.fits_disk}
                        onClick={() => void install()}
                      >
                        {kit && !kit.fits_disk
                          ? "Недостаточно места на диске"
                          : kit && kit.missing.length
                            ? `Установить и продолжить · ${formatMb(kit.missing_mb)}`
                            : "Проверить и продолжить"}
                      </button>
                    </>
                  )}
                </footer>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
