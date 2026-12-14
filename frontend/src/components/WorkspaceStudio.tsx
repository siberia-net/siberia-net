import { useEffect, useRef, useState } from "react";
import { isDesktop, pickFolder } from "../lib/desktop";
import {
  askAssistant,
  controlImportJob,
  createDataset,
  createSeries,
  explainAnalysis,
  getAssistantStatus,
  getAudit,
  getBenchmarkInfo,
  getDatasets,
  getImportJobs,
  getLanInfo,
  getPassport,
  getPlugins,
  getSeriesQuality,
  getSimilar,
  runBenchmark,
  runPlugin,
  scanImport,
  uploadSeriesBatch,
  verifyReport,
  type Analysis,
  type AssistantStatus,
  type DatasetVersion,
  type ImportJob,
  type Passport,
  type PluginEntry,
  type Project,
  type QualityResponse,
  type SimilarItem,
} from "../lib/api";

type Common = {
  project: Project;
  onRefresh: () => Promise<void> | void;
};

function seriesIdOf(project: Project): string {
  return project.series[0]?.id || "";
}

export function ImportPanel({ project, onRefresh }: Common) {
  const [seriesId, setSeriesId] = useState(seriesIdOf(project));
  const [mode, setMode] = useState<"objects" | "fire" | "vegetation">(
    (project.series[0]?.mode as "objects" | "fire" | "vegetation" | undefined) || "objects",
  );
  const [folder, setFolder] = useState("");
  const [jobs, setJobs] = useState<ImportJob[]>([]);
  const [quality, setQuality] = useState<QualityResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [newName, setNewName] = useState("");
  const [newPlace, setNewPlace] = useState("");
  const folderInput = useRef<HTMLInputElement>(null);
  const drop = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setSeriesId(seriesIdOf(project));
  }, [project.id, project.series.length]);

  useEffect(() => {
    if (folderInput.current) {
      folderInput.current.setAttribute("webkitdirectory", "");
      folderInput.current.setAttribute("directory", "");
    }
  }, []);

  const refresh = async () => {
    try {
      const [jobData, qualityData] = await Promise.all([
        getImportJobs(seriesId || undefined),
        seriesId ? getSeriesQuality(seriesId) : Promise.resolve(null),
      ]);
      setJobs(jobData.items);
      setQuality(qualityData);
    } catch (exc) {
      setError(String(exc));
    }
  };

  useEffect(() => {
    void refresh();
    if (!seriesId) return;
    const timer = window.setInterval(() => {
      void refresh();
      void onRefresh();
    }, 2200);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seriesId]);

  const scanPath = async (value: string) => {
    if (!seriesId || !value.trim()) return;
    setBusy(true);
    setError("");
    try {
      const result = await scanImport(seriesId, { folder: value.trim(), mode });
      setJobs((current) => [result.job, ...current.filter((job) => job.id !== result.job.id)]);
      await refresh();
      await onRefresh();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  };

  const scan = async () => {
    await scanPath(folder);
  };

  const chooseFolder = async () => {
    if (isDesktop) {
      const selected = await pickFolder();
      if (selected) {
        setFolder(selected);
        await scanPath(selected);
      }
      return;
    }
    folderInput.current?.click();
  };

  const upload = async (files: FileList | File[] | null) => {
    if (!seriesId || !files) return;
    const list = Array.from(files).filter((file) => file.type.startsWith("image/") || /\.(jpe?g|png|webp|bmp|tiff?)$/i.test(file.name));
    if (!list.length) return;
    setBusy(true);
    setError("");
    try {
      const result = await uploadSeriesBatch(seriesId, list);
      if (result.job?.job) {
        setJobs((current) => [result.job!.job, ...current]);
      }
      await refresh();
      await onRefresh();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  };

  const control = async (jobId: string, action: "pause" | "resume" | "cancel") => {
    try {
      const result = await controlImportJob(jobId, action);
      setJobs((current) => current.map((job) => (job.id === jobId ? result.job : job)));
      await refresh();
    } catch (exc) {
      setError(String(exc));
    }
  };

  const submitSeries = async () => {
    if (!newName.trim()) return;
    setBusy(true);
    try {
      await createSeries(project.id, newName.trim(), "", mode, newPlace.trim(), "local");
      setNewName("");
      setNewPlace("");
      await onRefresh();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="workspace-section studio-panel" aria-labelledby="import-title">
      <div className="workspace-section-head">
        <div>
          <h2 id="import-title">Импорт папки и SD-карты</h2>
          <p>Папка, карта или перетаскивание. SHA-256 отсекает дубли, очередь можно поставить на паузу.</p>
        </div>
        <div className="studio-head-actions">
          <select value={seriesId} onChange={(event) => setSeriesId(event.target.value)} aria-label="Серия для импорта">
            {project.series.map((series) => (
              <option key={series.id} value={series.id}>{series.name}</option>
            ))}
          </select>
          <select value={mode} onChange={(event) => setMode(event.target.value as typeof mode)} aria-label="Режим анализа">
            <option value="objects">Люди и транспорт</option>
            <option value="fire">Дым и огонь</option>
            <option value="vegetation">Растительность</option>
          </select>
        </div>
      </div>

      {project.series.length === 0 ? (
        <div className="studio-empty">
          <p>В проекте ещё нет серии. Создайте её здесь.</p>
        </div>
      ) : null}

      <div className="studio-import-grid">
        <div
          className="studio-drop"
          ref={drop}
          onDragOver={(event) => {
            event.preventDefault();
            drop.current?.classList.add("is-over");
          }}
          onDragLeave={() => drop.current?.classList.remove("is-over")}
          onDrop={(event) => {
            event.preventDefault();
            drop.current?.classList.remove("is-over");
            void upload(event.dataTransfer.files);
          }}
        >
          <b>Перетащите папку или снимки</b>
          <span>JPG · PNG · WEBP · BMP · TIFF</span>
          <div className="studio-drop-actions">
            <button className="btn" type="button" disabled={busy || !seriesId} onClick={() => void chooseFolder()}>
              {isDesktop ? "Выбрать папку…" : "Выбрать папку"}
            </button>
            <label className="studio-file">
              Выбрать файлы
              <input
                type="file"
                multiple
                accept="image/*,.tif,.tiff"
                disabled={busy || !seriesId}
                onChange={(event) => void upload(event.target.files)}
              />
            </label>
            <input
              ref={folderInput}
              type="file"
              multiple
              hidden
              onChange={(event) => void upload(event.target.files)}
            />
          </div>
        </div>

        <div className="studio-path">
          <label>
            Путь к папке или SD-карте
            <input
              value={folder}
              onChange={(event) => setFolder(event.target.value)}
              placeholder="D:\DCIM\100MEDIA"
            />
          </label>
          <button className="btn" type="button" disabled={busy || !folder.trim() || !seriesId} onClick={() => void scan()}>
            Сканировать папку
          </button>
          <p className="studio-hint">В приложении кнопка «Папка» открывает системный диалог. В браузере путь вводится вручную.</p>
        </div>
      </div>

      <div className="studio-new-series">
        <input value={newName} onChange={(event) => setNewName(event.target.value)} placeholder="Новая серия" />
        <input value={newPlace} onChange={(event) => setNewPlace(event.target.value)} placeholder="Место / объект" />
        <button className="btn" type="button" disabled={busy || !newName.trim()} onClick={() => void submitSeries()}>
          Создать серию
        </button>
      </div>

      {error ? <p className="workspace-alert">{error}</p> : null}

      <div className="studio-jobs">
        {jobs.length === 0 ? (
          <p className="workspace-note">Очередь пуста.</p>
        ) : (
          jobs.map((job) => {
            const total = Math.max(1, job.total);
            const done = job.done + job.failed;
            return (
              <article key={job.id} className={`studio-job is-${job.status}`}>
                <header>
                  <b>{job.source}</b>
                  <span className="mono">{job.status} · {done}/{job.total}</span>
                </header>
                <div className="studio-progress" aria-hidden="true">
                  <i style={{ width: `${Math.min(100, (done / total) * 100)}%` }} />
                </div>
                <p>{job.message || "Идёт обработка серии."}</p>
                <div className="studio-job-actions">
                  {job.status === "running" ? (
                    <button type="button" onClick={() => void control(job.id, "pause")}>Пауза</button>
                  ) : null}
                  {job.status === "paused" ? (
                    <button type="button" onClick={() => void control(job.id, "resume")}>Продолжить</button>
                  ) : null}
                  {job.status === "running" || job.status === "paused" ? (
                    <button type="button" onClick={() => void control(job.id, "cancel")}>Отменить</button>
                  ) : null}
                </div>
              </article>
            );
          })
        )}
      </div>

      {quality ? (
        <div className="studio-quality">
          <div>
            <p className="mono">Контроль качества серии</p>
            <b>{quality.summary.ready ? `${quality.summary.usable}/${quality.summary.count} пригодны` : "Нет оценок"}</b>
            <span>
              {quality.summary.average != null ? `средний балл ${Math.round(quality.summary.average * 100)}%` : "оценка появится после импорта"}
            </span>
          </div>
          <div className="studio-quality-list">
            {quality.items.slice(0, 12).map((item) => (
              <span key={item.id} className={`studio-q is-${item.quality.status || "wait"}`}>
                {item.source_name}
                {item.quality.advice ? <small>{item.quality.advice}</small> : null}
              </span>
            ))}
          </div>
          {quality.summary.advice.length ? (
            <ul>
              {quality.summary.advice.map((line) => <li key={line}>{line}</li>)}
            </ul>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

export function StudioPanel({
  project,
  analysis,
}: Common & { analysis: Analysis | null }) {
  const [passport, setPassport] = useState<Passport | null>(null);
  const [similar, setSimilar] = useState<SimilarItem[]>([]);
  const [assistant, setAssistant] = useState<AssistantStatus | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [askBusy, setAskBusy] = useState(false);
  const [datasets, setDatasets] = useState<DatasetVersion[]>([]);
  const [format, setFormat] = useState<"coco" | "yolo" | "kardon">("coco");
  const [datasetBusy, setDatasetBusy] = useState(false);
  const [plugins, setPlugins] = useState<PluginEntry[]>([]);
  const [pluginBusy, setPluginBusy] = useState("");
  const [benchmark, setBenchmark] = useState<Record<string, unknown> | null>(null);
  const [benchBusy, setBenchBusy] = useState(false);
  const [audit, setAudit] = useState<{ ok: boolean; entries: number } | null>(null);
  const [signature, setSignature] = useState<{ ok: boolean; sha256?: string; reason?: string } | null>(null);
  const [lan, setLan] = useState<{ enabled: boolean; url?: string; token?: string; reason?: string; note?: string } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getAssistantStatus().then(setAssistant).catch(() => undefined);
    getPlugins().then((data) => setPlugins(data.items)).catch(() => undefined);
    getBenchmarkInfo().then(setBenchmark).catch(() => undefined);
    getAudit().then((data) => setAudit(data.verify)).catch(() => undefined);
    getLanInfo().then(setLan).catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!analysis) {
      setPassport(null);
      return;
    }
    getPassport(analysis.analysis_id).then(setPassport).catch((exc) => setError(String(exc)));
  }, [analysis?.analysis_id]);

  useEffect(() => {
    getDatasets(project.id).then((data) => setDatasets(data.items)).catch(() => undefined);
  }, [project.id]);

  const explain = async () => {
    if (!analysis) return;
    setAskBusy(true);
    try {
      const result = await explainAnalysis(analysis.analysis_id);
      setAnswer(result.answer);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setAskBusy(false);
    }
  };

  const ask = async () => {
    if (!question.trim()) return;
    setAskBusy(true);
    try {
      const result = await askAssistant(question, passport ? JSON.stringify(passport).slice(0, 5000) : "");
      setAnswer(result.answer);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setAskBusy(false);
    }
  };

  const exportDataset = async () => {
    setDatasetBusy(true);
    try {
      await createDataset({ project_id: project.id, format, name: `${project.name} · ${format}`, include_unreviewed: false });
      const data = await getDatasets(project.id);
      setDatasets(data.items);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setDatasetBusy(false);
    }
  };

  const bench = async () => {
    setBenchBusy(true);
    try {
      setBenchmark(await runBenchmark([], 5));
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBenchBusy(false);
    }
  };

  const downloadPlugin = async (plugin: PluginEntry) => {
    setPluginBusy(plugin.id);
    try {
      const result = await runPlugin(plugin.id, project.id);
      const blob = new Blob([result.content], { type: result.content_type });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = result.filename;
      link.click();
      URL.revokeObjectURL(url);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setPluginBusy("");
    }
  };

  const checkSignature = async (reportId: string) => {
    try {
      setSignature(await verifyReport(reportId));
    } catch (exc) {
      setError(String(exc));
    }
  };

  return (
    <section className="workspace-section studio-panel" aria-labelledby="studio-title">
      <div className="workspace-section-head">
        <div>
          <h2 id="studio-title">Студия доказательств</h2>
          <p>Паспорт снимка, аудит, похожие кадры, датасет и локальный помощник.</p>
        </div>
        <span className="mono">{audit ? (audit.ok ? `аудит ok · ${audit.entries}` : "аудит нарушен") : "аудит…"}</span>
      </div>
      {error ? <p className="workspace-alert">{error}</p> : null}

      <div className="studio-grid">
        <article className="studio-card">
          <h3>Паспорт решения</h3>
          {!analysis ? (
            <p className="workspace-note">Откройте кадр в «Разборе кадра», чтобы увидеть паспорт.</p>
          ) : !passport ? (
            <p className="workspace-note">Собираем паспорт…</p>
          ) : (
            <>
              <dl className="studio-facts">
                <div><dt>Кадр</dt><dd>{passport.source_id}</dd></div>
                <div><dt>Модель</dt><dd>{passport.model.model_id}</dd></div>
                <div><dt>Порог</dt><dd>{passport.model.threshold ?? "—"}</dd></div>
                <div><dt>SHA-256</dt><dd className="mono">{passport.image_sha256.slice(0, 16)}…</dd></div>
                <div><dt>Аудит</dt><dd>{passport.audit_chain.ok ? `ok · ${passport.audit_chain.entries}` : "нарушен"}</dd></div>
              </dl>
              <div className="studio-card-actions">
                <a className="btn" href={`/api/analysis/${analysis.analysis_id}/passport`} download={`${analysis.analysis_id}-passport.json`}>
                  Скачать паспорт
                </a>
                <button className="btn" type="button" onClick={() => void getSimilar(analysis.analysis_id).then((data) => setSimilar(data.items))}>
                  Похожие кадры
                </button>
                <button className="btn" type="button" disabled={askBusy} onClick={() => void explain()}>
                  Объяснить
                </button>
              </div>
              {similar.length ? (
                <div className="studio-similar">
                  {similar.map((item) => (
                    <a key={item.analysis_id} href={`/api/analysis/${item.analysis_id}/thumb`} target="_blank" rel="noreferrer">
                      <img src={item.thumb_url} alt="" loading="lazy" />
                      <span>{item.source_id || item.analysis_id}</span>
                      <small>d={item.distance}</small>
                    </a>
                  ))}
                </div>
              ) : null}
            </>
          )}
        </article>

        <article className="studio-card">
          <h3>Помощник</h3>
          <p className="workspace-note">
            {assistant?.available ? `Ollama · ${assistant.model}` : "Ollama недоступен — будет локальная справка без генерации."}
          </p>
          <textarea value={question} onChange={(event) => setQuestion(event.target.value)} rows={3} placeholder="Что проверить человеку в этом результате?" />
          <div className="studio-card-actions">
            <button className="btn" type="button" disabled={askBusy || !question.trim()} onClick={() => void ask()}>
              Спросить локально
            </button>
          </div>
          {answer ? <p className="studio-answer">{answer}</p> : null}
        </article>

        <article className="studio-card">
          <h3>Активное обучение</h3>
          <p className="workspace-note">Подтверждённые и ошибочные находки попадут в датасет. Экспорт COCO / YOLO / KARDON JSON.</p>
          <div className="studio-card-actions">
            <select value={format} onChange={(event) => setFormat(event.target.value as typeof format)}>
              <option value="coco">COCO</option>
              <option value="yolo">YOLO</option>
              <option value="kardon">KARDON JSON</option>
            </select>
            <button className="btn" type="button" disabled={datasetBusy} onClick={() => void exportDataset()}>
              Собрать датасет
            </button>
          </div>
          {datasets.length ? (
            <ul className="studio-list">
              {datasets.slice(0, 6).map((item) => (
                <li key={item.id}>
                  <span>{item.name}</span>
                  <small>{item.format} · {item.count_images} кадров · {item.count_findings} находок</small>
                  <a href={`/api/learning/datasets/${item.id}/download`}>ZIP</a>
                </li>
              ))}
            </ul>
          ) : (
            <p className="workspace-note">Версий пока нет.</p>
          )}
        </article>

        <article className="studio-card expert-only">
          <h3>Модели и воспроизводимость</h3>
          <p className="workspace-note">Бенчмарк выполняется на ваших кадрах и текущем runtime.</p>
          <div className="studio-card-actions">
            <button className="btn" type="button" disabled={benchBusy} onClick={() => void bench()}>
              Запустить бенчмарк
            </button>
          </div>
          {benchmark ? (
            <pre className="studio-pre">{JSON.stringify(benchmark, null, 2).slice(0, 1600)}</pre>
          ) : null}
        </article>

        <article className="studio-card">
          <h3>Плагины</h3>
          {plugins.length ? (
            <ul className="studio-list plugin-list">
              {plugins.map((plugin) => (
                <li key={plugin.id}>
                  <div>
                    <span>{plugin.name}</span>
                    <small>
                      {plugin.type} · v{plugin.version}
                      {plugin.permissions?.length ? ` · ${plugin.permissions.join(", ")}` : " · без доступа к данным"}
                    </small>
                    {plugin.description && <p className="workspace-note">{plugin.description}</p>}
                    {plugin.errors?.length ? <p className="studio-bad">{plugin.errors.join(" ")}</p> : null}
                  </div>
                  {plugin.runnable ? (
                    <button
                      className="btn small"
                      type="button"
                      disabled={pluginBusy === plugin.id}
                      onClick={() => void downloadPlugin(plugin)}
                    >
                      {pluginBusy === plugin.id ? "Готовлю…" : "Скачать"}
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : (
            <p className="workspace-note">Плагины не найдены.</p>
          )}
        </article>

        <article className="studio-card">
          <h3>LAN и мобильный компаньон</h3>
          {lan?.enabled ? (
            <>
              <p className="workspace-note">{lan.note}</p>
              {lan.url ? <a className="studio-link" href={lan.url} target="_blank" rel="noreferrer">{lan.url}</a> : null}
              {lan.token ? <p className="mono">токен: {lan.token.slice(0, 10)}…</p> : null}
            </>
          ) : (
            <p className="workspace-note">{lan?.reason || "LAN-режим выключен."}</p>
          )}
        </article>

        <article className="studio-card">
          <h3>Подпись отчёта</h3>
          <p className="workspace-note">Проверка Ed25519: если PDF изменился, подпись не сойдётся.</p>
          <div className="studio-card-actions">
            <input id="studio-report-id" placeholder="RPT-…" />
            <button
              className="btn"
              type="button"
              onClick={() => {
                const value = (document.getElementById("studio-report-id") as HTMLInputElement | null)?.value.trim();
                if (value) void checkSignature(value);
              }}
            >
              Проверить
            </button>
          </div>
          {signature ? (
            <p className={signature.ok ? "studio-ok" : "studio-bad"}>
              {signature.ok ? `Подпись верна · ${signature.sha256?.slice(0, 16)}…` : signature.reason || "Подпись неверна"}
            </p>
          ) : null}
        </article>
      </div>
    </section>
  );
}
