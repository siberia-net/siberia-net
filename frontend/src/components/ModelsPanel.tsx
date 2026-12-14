import { useCallback, useEffect, useRef, useState } from "react";
import {
  cancelModelDownload,
  deleteModelFile,
  getModelCatalog,
  getModelDownload,
  importModelFile,
  planModel,
  startModelDownload,
  verifyModel,
  type ModelCatalog,
  type ModelEntry,
  type ModelJob,
  type ModelKit,
} from "../lib/api";

type ModelsState = { selected: string; selected_vegetation?: string; items: ModelEntry[] } | null;

const ACTIVE_STATES = new Set(["queued", "downloading", "verifying"]);

function formatMb(mb: number | undefined): string {
  if (!mb || !Number.isFinite(mb) || mb <= 0) return "0 МБ";
  if (mb >= 1024) return `${(mb / 1024).toFixed(2)} ГБ`;
  return `${mb.toFixed(1)} МБ`;
}

function jobPercent(job: ModelJob): number {
  return Math.max(0, Math.min(100, Math.round(job.percent || 0)));
}

function errorText(exc: unknown): string {
  return exc instanceof Error ? exc.message : String(exc);
}

type Props = {
  models: ModelsState;
  selected: (model: ModelEntry) => boolean;
  onChoose: (key: string) => void | Promise<void>;
  onOpenSetup?: () => void;
};

export function ModelsPanel({ models, selected, onChoose, onOpenSetup }: Props) {
  const [catalog, setCatalog] = useState<ModelCatalog | null>(null);
  const [catalogError, setCatalogError] = useState("");
  const [notice, setNotice] = useState("");
  const [verifyBusy, setVerifyBusy] = useState("");
  const [verifyingAll, setVerifyingAll] = useState(false);
  const [plans, setPlans] = useState<Record<string, { provider: string; ok: boolean; reason: string }>>({});
  const [jobs, setJobs] = useState<Record<string, ModelJob>>({});
  const [importing, setImporting] = useState<{ id: string; percent: number } | null>(null);

  const jobsRef = useRef<Record<string, ModelJob>>({});
  const timerRef = useRef<number | null>(null);
  const mountedRef = useRef(true);
  const importInputRef = useRef<HTMLInputElement>(null);
  const importTargetRef = useRef<string>("");

  const refresh = useCallback(async (verify = false) => {
    try {
      const data = await getModelCatalog(verify);
      setCatalog(data);
      setCatalogError("");
    } catch (exc) {
      setCatalogError(errorText(exc));
    }
  }, []);

  const storeJob = useCallback((job: ModelJob) => {
    jobsRef.current = { ...jobsRef.current, [job.model_id]: job };
    setJobs({ ...jobsRef.current });
  }, []);

  const pollTick = useCallback(async () => {
    const activeIds = Object.entries(jobsRef.current)
      .filter(([, job]) => ACTIVE_STATES.has(job.state))
      .map(([id]) => id);
    if (!activeIds.length) {
      if (timerRef.current != null) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
      return;
    }
    let finished = false;
    await Promise.all(
      activeIds.map(async (id) => {
        try {
          const job = await getModelDownload(id);
          jobsRef.current = { ...jobsRef.current, [id]: job };
          if (!ACTIVE_STATES.has(job.state)) finished = true;
        } catch {
          // временная ошибка сети при опросе — попробуем на следующем тике
        }
      }),
    );
    if (mountedRef.current) setJobs({ ...jobsRef.current });
    if (finished) void refresh(false);
  }, [refresh]);

  const ensurePolling = useCallback(() => {
    if (timerRef.current != null) return;
    timerRef.current = window.setInterval(() => {
      void pollTick();
    }, 550);
  }, [pollTick]);

  useEffect(() => {
    mountedRef.current = true;
    void refresh(false);
    return () => {
      mountedRef.current = false;
      if (timerRef.current != null) {
        window.clearInterval(timerRef.current);
        timerRef.current = null;
      }
    };
  }, [refresh]);

  const startOne = async (modelId: string) => {
    setNotice("");
    try {
      const job = await startModelDownload(modelId);
      storeJob(job);
      if (ACTIVE_STATES.has(job.state)) ensurePolling();
      else void refresh(false);
    } catch (exc) {
      setNotice(errorText(exc));
    }
  };

  const cancelOne = async (modelId: string) => {
    try {
      storeJob(await cancelModelDownload(modelId));
    } catch (exc) {
      setNotice(errorText(exc));
    }
  };

  const verifyOne = async (modelId: string) => {
    setVerifyBusy(modelId);
    try {
      const result = await verifyModel(modelId);
      setNotice(
        result.ok
          ? `${modelId}: SHA-256 подтверждён${result.size_mb ? ` (${formatMb(result.size_mb)})` : ""}.`
          : `${modelId}: проверка не пройдена (${result.status}).`,
      );
      await refresh(false);
    } catch (exc) {
      setNotice(errorText(exc));
    } finally {
      setVerifyBusy("");
    }
  };

  const verifyAll = async () => {
    setVerifyingAll(true);
    try {
      await refresh(true);
      setNotice("SHA-256 проверен для всех найденных файлов реестра.");
    } finally {
      setVerifyingAll(false);
    }
  };

  const planOne = async (modelId: string) => {
    try {
      const plan = await planModel(modelId);
      setPlans((current) => ({ ...current, [modelId]: { provider: plan.provider, ok: plan.ok, reason: plan.reason } }));
    } catch (exc) {
      setNotice(errorText(exc));
    }
  };

  const removeFile = async (modelId: string) => {
    if (!window.confirm(`Удалить файл модели ${modelId}? Веса будут удалены с диска; их можно скачать снова.`)) return;
    try {
      await deleteModelFile(modelId);
      setNotice(`${modelId}: файл удалён с диска.`);
      await refresh(false);
    } catch (exc) {
      setNotice(errorText(exc));
    }
  };

  const pickImport = (modelId: string) => {
    importTargetRef.current = modelId;
    importInputRef.current?.click();
  };

  const onImportFile = async (file: File) => {
    const modelId = importTargetRef.current;
    if (!modelId) return;
    setImporting({ id: modelId, percent: 0 });
    try {
      const result = await importModelFile(modelId, file, (percent) => setImporting({ id: modelId, percent }));
      setNotice(`${modelId}: файл импортирован и проверен (${formatMb(result.size_mb)}).`);
      await refresh(false);
    } catch (exc) {
      setNotice(errorText(exc));
    } finally {
      setImporting(null);
      if (importInputRef.current) importInputRef.current.value = "";
    }
  };

  const downloadKit = (kit: ModelKit) => {
    if (!kit.missing.length) return;
    void (async () => {
      for (const modelId of kit.missing) {
        if (!mountedRef.current) return;
        try {
          const job = await startModelDownload(modelId);
          storeJob(job);
          let current = job;
          while (ACTIVE_STATES.has(current.state) && mountedRef.current) {
            await new Promise((resolve) => window.setTimeout(resolve, 600));
            if (!mountedRef.current) return;
            current = await getModelDownload(modelId);
            storeJob(current);
          }
          if (!mountedRef.current) return;
          if (current.state !== "done") {
            if (current.state === "error") setNotice(`${modelId}: ${current.message || "ошибка загрузки"}.`);
            await refresh(false);
            return;
          }
        } catch (exc) {
          setNotice(errorText(exc));
          await refresh(false);
          return;
        }
      }
      await refresh(false);
    })();
  };

  const system = catalog?.system;
  const gpu = system?.gpu ?? catalog?.hardware?.gpu ?? null;
  const ramMb = system?.ram_mb ?? catalog?.hardware?.ram_mb ?? null;

  return (
    <div className="models-manager">
      {catalogError ? <p className="workspace-alert" role="alert">{catalogError}</p> : null}
      {notice ? <p className="workspace-note models-notice" role="status">{notice}</p> : null}

      {catalog ? (
        <>
          <section className="models-system" aria-label="Оборудование и место на диске">
            <div className="models-stat">
              <span>ОЗУ</span>
              <b>{ramMb ? `${(ramMb / 1024).toFixed(0)} ГБ` : "—"}</b>
            </div>
            <div className="models-stat">
              <span>Видеокарта</span>
              <b>{gpu ? gpu.name : "не найдена"}</b>
              <em className="mono">{gpu ? `${(gpu.vram_mb / 1024).toFixed(0)} ГБ VRAM` : "инференс на CPU"}</em>
            </div>
            <div className="models-stat">
              <span>Свободно на диске</span>
              <b>{system?.disk_free_gb != null ? `${system.disk_free_gb} ГБ` : "—"}</b>
            </div>
            <div className="models-stat">
              <span>Файлы реестра</span>
              <b>
                {catalog.counts.present} из {catalog.counts.tracked} на диске
              </b>
              <em className="mono">
                подтверждено {catalog.counts.ok}
                {catalog.counts.mismatch ? ` · расхождений ${catalog.counts.mismatch}` : ""}
              </em>
            </div>
          </section>

          {(catalog.kits ?? []).map((kit) => (
            <section key={kit.id} className="models-kit" aria-label={`Комплект ${kit.title}`}>
              <div className="models-kit-copy">
                <h3>
                  Комплект «{kit.title}»
                  {kit.recommended ? <span className="model-badge is-ok">рекомендован</span> : null}
                </h3>
                <p>
                  {kit.total} моделей · {formatMb(kit.total_mb)} · на диске {kit.present} из {kit.total}
                  {kit.missing.length ? ` · осталось скачать ${formatMb(kit.missing_mb)}` : ""}
                </p>
                <p className="models-kit-note">
                  {kit.recommended
                    ? "Подходит по памяти видеокарты и свободному месту на диске."
                    : !kit.fits_gpu
                      ? "Часть моделей не помещается в VRAM и будет работать на CPU."
                      : "Недостаточно свободного места на диске."}
                </p>
              </div>
              <div className="models-kit-actions">
                {kit.missing.length ? (
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={!kit.fits_disk}
                    onClick={() => downloadKit(kit)}
                  >
                    Скачать недостающие
                  </button>
                ) : (
                  <span className="mono models-kit-done">комплект полон</span>
                )}
              </div>
            </section>
          ))}
        </>
      ) : null}

      <h3 className="models-subhead">Активные модели анализа</h3>
      {!models ? (
        <p className="workspace-note">Читаем реестр моделей…</p>
      ) : (
        <div className="models-list">
          {models.items.map((model) => (
            <article key={model.key} className={`model-row${selected(model) ? " is-selected" : ""}`}>
              <div>
                <h3>
                  {model.title}
                  <span className={`model-badge${model.present && model.verified ? " is-ok" : ""}`}>
                    {model.present && model.verified ? "доступна" : !model.present ? "нет весов" : "не проверена"}
                  </span>
                </h3>
                <p>
                  {model.model_id} · {model.license} · {model.device.toUpperCase()}
                </p>
                <p>
                  Классы: {model.classes.join(", ")}
                  {model.threshold != null ? ` · порог ${model.threshold}` : ""}
                </p>
                <p>
                  {model.runtime}
                  {model.latency_ms ? ` · ${Math.round(model.latency_ms)} мс/кадр` : ""}
                  {model.sha256 ? ` · SHA-256 ${model.sha256.slice(0, 12)}…` : ""}
                </p>
                {model.note ? <p>{model.note}</p> : null}
              </div>
              {selected(model) ? (
                <span className="mono">Выбрана</span>
              ) : (
                <button
                  className="btn"
                  disabled={!model.present || !model.verified}
                  onClick={() => void onChoose(model.key)}
                >
                  Выбрать
                </button>
              )}
            </article>
          ))}
        </div>
      )}

      <section aria-labelledby="models-registry-title">
        <div className="workspace-section-head models-registry-head">
          <div>
            <h3 id="models-registry-title" className="models-subhead">Реестр и целостность</h3>
            <p>
              Файлы из models/registry.json. Загрузка идёт только по адресам реестра, с продолжением после обрыва и
              проверкой SHA-256 перед установкой.
            </p>
          </div>
          <div className="models-registry-actions">
            {onOpenSetup ? (
              <button type="button" className="btn" onClick={onOpenSetup}>
                Мастер первого запуска
              </button>
            ) : null}
            <button type="button" className="btn" onClick={() => void refresh(false)}>
              Обновить
            </button>
            <button type="button" className="btn" onClick={() => void verifyAll()} disabled={verifyingAll || !catalog}>
              {verifyingAll ? "Считаем SHA-256…" : "Проверить всё"}
            </button>
          </div>
        </div>

        {!catalog ? (
          <p className="workspace-note">Читаем каталог моделей…</p>
        ) : (
          <ul className="models-catalog">
            {catalog.models.map((item) => {
              const job = jobs[item.id];
              const running = Boolean(job && ACTIVE_STATES.has(job.state));
              const plan = plans[item.id];
              const isImporting = importing?.id === item.id;
              return (
                <li key={item.id} className={`models-catalog-row${item.exists ? " is-present" : ""}`}>
                  <div className="models-catalog-main">
                    <div className="models-catalog-title">
                      <b>{item.id}</b>
                      <span
                        className={`model-badge${item.exists && item.integrity === "ok" ? " is-ok" : ""}${
                          item.integrity === "mismatch" ? " is-bad" : ""
                        }`}
                      >
                        {!item.exists
                          ? "нет файла"
                          : item.integrity === "ok"
                            ? "SHA-256 подтверждён"
                            : item.integrity === "mismatch"
                              ? "SHA-256 не совпал"
                              : "не проверена"}
                      </span>
                      <span className="models-tag mono">{item.fits_gpu ? "GPU" : "CPU"}</span>
                    </div>
                    <p className="mono models-catalog-meta">
                      {item.architecture} · {item.task} · {formatMb(item.size_mb)} · {item.license}
                      {item.vram_estimate_mb ? ` · VRAM ≈ ${item.vram_estimate_mb} МБ` : ""}
                    </p>
                    <p className="mono models-path">{item.file}</p>
                    {item.limitations?.length ? (
                      <details className="models-limits">
                        <summary>Ограничения модели ({item.limitations.length})</summary>
                        <ul>
                          {item.limitations.map((text, index) => (
                            <li key={index}>{text}</li>
                          ))}
                        </ul>
                      </details>
                    ) : null}
                    {plan ? (
                      <p className={`models-plan mono${plan.ok ? "" : " is-warn"}`}>
                        {plan.provider.toUpperCase()} · {plan.reason}
                      </p>
                    ) : null}
                    {job && job.state !== "idle" && job.state !== "removed" ? (
                      <div className="models-job" role="status">
                        <div
                          className="models-job-bar"
                          role="progressbar"
                          aria-valuemin={0}
                          aria-valuemax={100}
                          aria-valuenow={jobPercent(job)}
                        >
                          <span style={{ transform: `scaleX(${jobPercent(job) / 100})` }} />
                        </div>
                        <span className="mono">
                          {running
                            ? `${job.state === "verifying" ? "проверка SHA-256" : "загрузка"} ${jobPercent(job)}% · ${formatMb(
                                (job.downloaded || 0) / 1048576,
                              )}${job.total ? ` / ${formatMb(job.total / 1048576)}` : ""}`
                            : job.message || job.state}
                        </span>
                      </div>
                    ) : null}
                    {isImporting ? (
                      <div className="models-job" role="status">
                        <div className="models-job-bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={importing?.percent ?? 0}>
                          <span style={{ transform: `scaleX(${(importing?.percent ?? 0) / 100})` }} />
                        </div>
                        <span className="mono">импорт файла {importing?.percent ?? 0}%</span>
                      </div>
                    ) : null}
                  </div>
                  <div className="models-catalog-actions">
                    {item.exists ? (
                      <>
                        <button
                          type="button"
                          className="btn"
                          disabled={verifyBusy === item.id}
                          onClick={() => void verifyOne(item.id)}
                        >
                          {verifyBusy === item.id ? "Проверяем…" : "Проверить SHA-256"}
                        </button>
                        <button type="button" className="btn" onClick={() => void planOne(item.id)}>
                          Размещение
                        </button>
                        <button type="button" className="btn ghost" onClick={() => void removeFile(item.id)}>
                          Удалить файл
                        </button>
                      </>
                    ) : running ? (
                      <button type="button" className="btn" onClick={() => void cancelOne(item.id)}>
                        Остановить
                      </button>
                    ) : (
                      <>
                        <button type="button" className="btn btn-primary" onClick={() => void startOne(item.id)}>
                          {job && (job.state === "cancelled" || job.state === "error") ? "Продолжить" : "Скачать"}
                        </button>
                        <button type="button" className="btn" disabled={Boolean(importing)} onClick={() => pickImport(item.id)}>
                          Импорт файла
                        </button>
                      </>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}

        <input
          ref={importInputRef}
          className="models-file-input"
          type="file"
          aria-label="Файл весов модели"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void onImportFile(file);
          }}
        />

        {catalog?.extra?.length ? (
          <details className="models-extra">
            <summary>Файлы вне реестра: {catalog.extra.length}</summary>
            <ul>
              {catalog.extra.map((item) => (
                <li key={item.id}>
                  <span className="mono">{item.file}</span> · {formatMb(item.size_mb)}
                </li>
              ))}
            </ul>
          </details>
        ) : null}
      </section>
    </div>
  );
}
