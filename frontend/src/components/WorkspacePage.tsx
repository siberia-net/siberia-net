import { useEffect, useMemo, useState } from "react";
import {
  createProject,
  createReport,
  createSeries,
  getAnalysis,
  getDemoProject,
  getProject,
  getProjects,
  getQueue,
  retrySeriesItem,
  saveReview,
  uploadSeriesBatch,
  type Analysis,
  type Project,
  type QueueItem,
  type ReportResult,
  type Reviews,
  type SeriesItem,
} from "../lib/api";
import { shortDate } from "../lib/format";
import { ObjectWorkspace } from "./ObjectWorkspace";

type Tab = "projects" | "analysis" | "queue" | "compare" | "reports";

const TABS: { id: Tab; label: string }[] = [
  { id: "projects", label: "Проекты" },
  { id: "analysis", label: "Анализатор" },
  { id: "queue", label: "Очередь" },
  { id: "compare", label: "Сравнение" },
  { id: "reports", label: "Отчёты" },
];

const STATUS_RU: Record<SeriesItem["status"], string> = {
  pending: "ожидает",
  processing: "обрабатывается",
  ready: "готов",
  error: "ошибка",
};

function statusClass(status: SeriesItem["status"]): string {
  return `workspace-status is-${status}`;
}

export function WorkspacePage({ onNavigate }: { onNavigate: (path: string) => void }) {
  const [tab, setTab] = useState<Tab>("projects");
  const [projects, setProjects] = useState<Project[]>([]);
  const [project, setProject] = useState<Project | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [reviews, setReviews] = useState<Reviews>({});
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [compare, setCompare] = useState<string[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [reportTitle, setReportTitle] = useState("Отчёт по осмотру");
  const [reportNote, setReportNote] = useState("");
  const [report, setReport] = useState<ReportResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [newProject, setNewProject] = useState({ name: "", description: "" });
  const [newSeries, setNewSeries] = useState({ name: "", captured_at: "" });
  const [showProjectForm, setShowProjectForm] = useState(false);
  const [showSeriesForm, setShowSeriesForm] = useState(false);

  const ready = useMemo(
    () =>
      (project?.series || [])
        .flatMap((series) =>
          series.items.map((item) => ({ ...item, series_name: series.name })),
        )
        .filter((item) => item.status === "ready" && item.analysis_id && item.summary),
    [project],
  );

  async function refreshProjects(): Promise<void> {
    try {
      const data = await getProjects();
      setProjects(data.items);
      if (project) {
        const fresh = data.items.find((entry) => entry.id === project.id);
        if (fresh) setProject(await getProject(fresh.id));
      }
    } catch (exc) {
      setError(String(exc));
    }
  }

  useEffect(() => {
    const demo = new URLSearchParams(window.location.search).get("demo");
    if (demo) {
      setBusy(true);
      getDemoProject()
        .then((fresh) => {
          setProject(fresh);
          setProjects((current) => {
            const rest = current.filter((entry) => entry.id !== fresh.id);
            return [fresh, ...rest];
          });
        })
        .catch((exc) => setError(String(exc)))
        .finally(() => setBusy(false));
    } else {
      void refreshProjects();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!project || project.stats.waiting === 0) return;
    const timer = window.setInterval(async () => {
      try {
        const fresh = await getProject(project.id);
        setProject(fresh);
        if (fresh.stats.waiting === 0) window.clearInterval(timer);
      } catch {
        // следующий тик повторит попытку
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [project?.id, project?.stats.waiting]);

  useEffect(() => {
    if (tab !== "queue") return;
    getQueue(project?.id)
      .then((data) => setQueue(data.items))
      .catch((exc) => setError(String(exc)));
  }, [tab, project?.id]);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [tab]);

  async function openProject(id: string): Promise<void> {
    setBusy(true);
    setError("");
    try {
      const fresh = await getProject(id);
      setProject(fresh);
      setAnalysis(null);
      setCompare([]);
      setSelected([]);
      setReport(null);
      setTab("projects");
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function submitProject(): Promise<void> {
    if (!newProject.name.trim()) return;
    setBusy(true);
    try {
      const created = await createProject(newProject.name, newProject.description);
      setNewProject({ name: "", description: "" });
      setShowProjectForm(false);
      await refreshProjects();
      await openProject(created.id);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function submitSeries(): Promise<void> {
    if (!project || !newSeries.name.trim()) return;
    setBusy(true);
    try {
      await createSeries(project.id, newSeries.name, newSeries.captured_at);
      setNewSeries({ name: "", captured_at: "" });
      setShowSeriesForm(false);
      setProject(await getProject(project.id));
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function upload(seriesId: string, files: FileList | null): Promise<void> {
    if (!files || files.length === 0) return;
    setBusy(true);
    setError("");
    try {
      const result = await uploadSeriesBatch(seriesId, Array.from(files));
      setProject(await getProject(result.series.project_id));
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function retry(item: SeriesItem): Promise<void> {
    setBusy(true);
    try {
      await retrySeriesItem(item.id);
      if (project) setProject(await getProject(project.id));
      setQueue((await getQueue(project?.id)).items);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function openAnalysis(id: string): Promise<void> {
    setBusy(true);
    try {
      const fresh = await getAnalysis(id);
      setAnalysis(fresh);
      setReviews(fresh.reviews || {});
      setTab("analysis");
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function review(index: number, decision: "confirm" | "error" | "defer"): Promise<void> {
    if (!analysis) return;
    try {
      const saved = await saveReview(analysis.analysis_id, index, decision);
      setReviews((current) => ({ ...current, [String(index)]: saved }));
    } catch (exc) {
      setError(String(exc));
    }
  }

  function toggle(list: string[], id: string): string[] {
    return list.includes(id) ? list.filter((entry) => entry !== id) : [...list, id];
  }

  async function buildReport(): Promise<void> {
    if (!project || selected.length === 0) return;
    setBusy(true);
    setError("");
    try {
      const result = await createReport({
        analysis_ids: selected,
        title: reportTitle,
        project_id: project.id,
        note: reportNote,
      });
      setReport(result);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  const compared = compare.map((id) => ready.find((item) => item.analysis_id === id)).filter(Boolean) as SeriesItem[];

  return (
    <main className="workspace" id="workspace-main">
      <div className="shell workspace-shell">
        <header className="workspace-head">
          <div>
            <p className="mono workspace-kicker">KARDON · РАБОЧЕЕ ПРОСТРАНСТВО</p>
            <h1>{project ? project.name : "Проекты осмотров"}</h1>
          </div>
          <button className="btn ghost" onClick={() => onNavigate("/app")}>Открыть анализатор</button>
        </header>

        <nav className="workspace-tabs" role="tablist" aria-label="Разделы рабочего пространства">
          {TABS.map((entry) => (
            <button
              key={entry.id}
              role="tab"
              aria-selected={tab === entry.id}
              className={tab === entry.id ? "is-active" : ""}
              onClick={() => setTab(entry.id)}
            >
              {entry.label}
            </button>
          ))}
        </nav>

        {error && (
          <p className="workspace-alert" role="alert">
            {error}
            <button type="button" onClick={() => setError("")}>Закрыть</button>
          </p>
        )}

        {tab === "projects" && !project && (
          <section className="workspace-section" aria-labelledby="projects-title">
            <div className="workspace-section-head">
              <h2 id="projects-title">Проекты</h2>
              <button className="btn" onClick={() => setShowProjectForm((value) => !value)}>
                Новый проект
              </button>
            </div>
            {showProjectForm && (
              <form
                className="workspace-form"
                onSubmit={(event) => {
                  event.preventDefault();
                  void submitProject();
                }}
              >
                <label>
                  Название
                  <input
                    value={newProject.name}
                    onChange={(event) => setNewProject({ ...newProject, name: event.target.value })}
                    placeholder="Например, ЛЭП Север"
                    required
                  />
                </label>
                <label>
                  Описание
                  <input
                    value={newProject.description}
                    onChange={(event) => setNewProject({ ...newProject, description: event.target.value })}
                    placeholder="Что и зачем осматриваем"
                  />
                </label>
                <button className="btn" disabled={busy}>Создать проект</button>
              </form>
            )}
            {projects.length === 0 ? (
              <div className="workspace-empty">
                <h3>Пока нет проектов</h3>
                <p>Создайте проект, добавьте серию снимков и запустите разбор пачки.</p>
                <button className="btn" onClick={() => setShowProjectForm(true)}>Создать первый проект</button>
              </div>
            ) : (
              <div className="workspace-projects">
                {projects.map((entry) => (
                  <button key={entry.id} className="workspace-project" onClick={() => void openProject(entry.id)}>
                    <span className="mono">{entry.series_count} серии</span>
                    <b>{entry.name}</b>
                    <span>{entry.description || "Без описания"}</span>
                    <span className="workspace-project-stats">
                      {entry.stats.photos} фото · {entry.stats.ready} готово · {entry.stats.findings} находок
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>
        )}

        {tab === "projects" && project && (
          <section className="workspace-section" aria-labelledby="project-title">
            <div className="workspace-section-head">
              <div>
                <button className="link-back" onClick={() => { setProject(null); setAnalysis(null); }}>
                  ← Все проекты
                </button>
                <h2 id="project-title">Обзор проекта</h2>
                <p>{project.description || "Описание не заполнено"}</p>
              </div>
              <button className="btn" onClick={() => setShowSeriesForm((value) => !value)}>Новая серия</button>
            </div>

            <div className="workspace-stats">
              <div><b>{project.stats.photos}</b><span>фото</span></div>
              <div><b>{project.stats.ready}</b><span>готово</span></div>
              <div><b>{project.stats.waiting}</b><span>в очереди</span></div>
              <div><b>{project.stats.errors}</b><span>ошибок</span></div>
              <div><b>{project.stats.findings}</b><span>находок</span></div>
              <div><b>{project.stats.pending_review}</b><span>ждут проверки</span></div>
            </div>

            {showSeriesForm && (
              <form
                className="workspace-form"
                onSubmit={(event) => {
                  event.preventDefault();
                  void submitSeries();
                }}
              >
                <label>
                  Название серии
                  <input
                    value={newSeries.name}
                    onChange={(event) => setNewSeries({ ...newSeries, name: event.target.value })}
                    placeholder="Осмотр в мае"
                    required
                  />
                </label>
                <label>
                  Дата съёмки
                  <input
                    type="date"
                    value={newSeries.captured_at}
                    onChange={(event) => setNewSeries({ ...newSeries, captured_at: event.target.value })}
                  />
                </label>
                <button className="btn" disabled={busy}>Добавить серию</button>
              </form>
            )}

            {project.series.length === 0 ? (
              <div className="workspace-empty">
                <h3>В проекте нет серий</h3>
                <p>Серия объединяет снимки одного выезда. Начните с «Осмотр в мае».</p>
                <button className="btn" onClick={() => setShowSeriesForm(true)}>Добавить серию</button>
              </div>
            ) : (
              <div className="workspace-series">
                {project.series.map((series) => (
                  <article
                    key={series.id}
                    className="workspace-series-card"
                    onDragOver={(event) => {
                      event.preventDefault();
                      event.dataTransfer.dropEffect = "copy";
                    }}
                    onDrop={(event) => {
                      event.preventDefault();
                      void upload(series.id, event.dataTransfer.files);
                    }}
                  >
                    <header>
                      <div>
                        <p className="mono">{series.captured_at || shortDate(series.created_at)}</p>
                        <h3>{series.name}</h3>
                      </div>
                      <span className="mono">{series.ready}/{series.photos} готово</span>
                    </header>
                    <div className="workspace-series-actions">
                      <label className="btn small">
                        Добавить снимки
                        <input
                          type="file"
                          accept="image/jpeg,image/png,image/webp,image/bmp,image/tiff"
                          multiple
                          hidden
                          onChange={(event) => {
                            void upload(series.id, event.target.files);
                            event.target.value = "";
                          }}
                        />
                      </label>
                      <span className="workspace-note">или перетащите файлы в серию</span>
                      {series.errors > 0 && <span className="workspace-note">{series.errors} с ошибкой</span>}
                    </div>
                    {series.items.length === 0 ? (
                      <p className="workspace-note">Снимков пока нет. Перетащите пачку или выберите файлы.</p>
                    ) : (
                      <ul className="workspace-items">
                        {series.items.map((item) => (
                          <li key={item.id}>
                            <div className="workspace-thumb">
                              {item.summary?.image_url ? <img src={item.summary.image_url} alt="" loading="lazy" /> : null}
                            </div>
                            <div className="workspace-item-body">
                              <b>{item.source_name}</b>
                              <span className={statusClass(item.status)}>{STATUS_RU[item.status]}</span>
                              {item.status === "ready" && item.analysis_id ? (
                                <button className="link" onClick={() => void openAnalysis(item.analysis_id as string)}>
                                  Проверить находки
                                </button>
                              ) : null}
                              {item.status === "error" ? (
                                <>
                                  <span className="workspace-note">{item.error}</span>
                                  <button className="link" onClick={() => void retry(item)}>Повторить</button>
                                </>
                              ) : null}
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>
        )}

        {tab === "analysis" && (
          <section className="workspace-section" aria-labelledby="analysis-title">
            <h2 id="analysis-title" className="visually-hidden">Проверка находок</h2>
            {analysis ? (
              <>
                <button className="link-back" onClick={() => setAnalysis(null)}>← К списку кадров</button>
                <ObjectWorkspace
                  analysis={analysis}
                  source={analysis.source_id}
                  onReset={() => setAnalysis(null)}
                  reviews={reviews}
                  onReview={(index, decision) => void review(index, decision)}
                />
              </>
            ) : (
              <div className="workspace-empty">
                <h3>Выберите кадр для проверки</h3>
                <p>Откройте готовый снимок из проекта — находки, рамки и решения хранятся в архиве.</p>
                {ready.length > 0 ? (
                  <div className="workspace-pick">
                    {ready.map((item) => (
                      <button key={item.id} onClick={() => void openAnalysis(item.analysis_id as string)}>
                        {item.summary?.image_url ? <img src={item.summary.image_url} alt="" loading="lazy" /> : null}
                        <span>{item.source_name}</span>
                      </button>
                    ))}
                  </div>
                ) : (
                  <button className="btn" onClick={() => setTab("projects")}>Перейти к проектам</button>
                )}
              </div>
            )}
          </section>
        )}

        {tab === "queue" && (
          <section className="workspace-section" aria-labelledby="queue-title">
            <div className="workspace-section-head">
              <div>
                <h2 id="queue-title">Очередь</h2>
                <p>Состояния сохраняются в базе. После перезагрузки видно фактический результат.</p>
              </div>
              <button className="btn ghost" onClick={() => getQueue(project?.id).then((data) => setQueue(data.items))}>
                Обновить
              </button>
            </div>
            {queue.length === 0 ? (
              <div className="workspace-empty">
                <h3>Очередь пуста</h3>
                <p>Добавьте снимки в серию — обработка начнётся сразу.</p>
              </div>
            ) : (
              <ul className="workspace-queue">
                {queue.map((item) => (
                  <li key={item.id}>
                    <div>
                      <b>{item.source_name}</b>
                      <span className="mono">{item.project_name} · {item.series_name}</span>
                      {item.error ? <span className="workspace-note">{item.error}</span> : null}
                    </div>
                    <span className={statusClass(item.status)}>{STATUS_RU[item.status]}</span>
                    <span className="mono">{shortDate(item.updated_at)}</span>
                    {item.status === "error" && <button className="link" onClick={() => void retry(item)}>Повторить</button>}
                    {item.status === "ready" && item.analysis_id && (
                      <button className="link" onClick={() => void openAnalysis(item.analysis_id as string)}>Открыть</button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        {tab === "compare" && (
          <section className="workspace-section" aria-labelledby="compare-title">
            <div className="workspace-section-head">
              <div>
                <h2 id="compare-title">Сравнение осмотров</h2>
                <p>Выберите два готовых кадра. При разных ракурсах сравнение только визуальное.</p>
              </div>
            </div>
            {ready.length < 2 ? (
              <div className="workspace-empty">
                <h3>Нужны два готовых кадра</h3>
                <p>Добавьте снимки в серии и дождитесь завершения анализа.</p>
              </div>
            ) : (
              <>
                <div className="workspace-compare-selects">
                  {[0, 1].map((slot) => (
                    <label key={slot}>
                      {slot === 0 ? "Кадр до" : "Кадр после"}
                      <select
                        value={compare[slot] || ""}
                        onChange={(event) => {
                          const next = [...compare];
                          next[slot] = event.target.value;
                          setCompare(next);
                        }}
                      >
                        <option value="">Выберите кадр</option>
                        {ready.map((item) => (
                          <option key={item.analysis_id} value={item.analysis_id as string}>
                            {item.source_name} · {item.series_name}
                          </option>
                        ))}
                      </select>
                    </label>
                  ))}
                </div>
                <div className="workspace-compare">
                  {compared.map((item) => (
                    <figure key={item.analysis_id}>
                      <img src={item.summary?.image_url} alt={`Снимок ${item.source_name}`} />
                      <figcaption>
                        <b>{item.source_name}</b>
                        <span className="mono">{shortDate(item.summary?.created_at || "")} · {item.series_name}</span>
                        <span>Находок: {item.summary?.findings ?? "—"}</span>
                      </figcaption>
                    </figure>
                  ))}
                </div>
                {compared.length === 2 && (
                  <div className="workspace-actions">
                    <p className="workspace-note">
                      Разные ракурсы и условия съёмки меняют число находок. Это не подтверждает изменение на объекте.
                    </p>
                    <button
                      className="btn"
                      onClick={() => {
                        setSelected(compared.map((item) => item.analysis_id as string));
                        setTab("reports");
                      }}
                    >
                      Добавить пару в отчёт
                    </button>
                  </div>
                )}
              </>
            )}
          </section>
        )}

        {tab === "reports" && (
          <section className="workspace-section" aria-labelledby="reports-title">
            <div className="workspace-section-head">
              <div>
                <h2 id="reports-title">Отчёт</h2>
                <p>Выберите кадры и порядок. В отчёт попадут только отмеченные записи.</p>
              </div>
            </div>
            {ready.length === 0 ? (
              <div className="workspace-empty">
                <h3>Нет готовых кадров</h3>
                <p>Сначала обработайте серию в проекте.</p>
              </div>
            ) : (
              <div className="workspace-report">
                <div className="workspace-report-pick">
                  {ready.map((item) => (
                    <label key={item.analysis_id} className={selected.includes(item.analysis_id as string) ? "is-checked" : ""}>
                      <input
                        type="checkbox"
                        checked={selected.includes(item.analysis_id as string)}
                        onChange={() => setSelected(toggle(selected, item.analysis_id as string))}
                      />
                      {item.summary?.image_url ? <img src={item.summary.image_url} alt="" loading="lazy" /> : null}
                      <span>{item.source_name}</span>
                    </label>
                  ))}
                </div>
                <div className="workspace-report-form">
                  <p className="mono">ВЫБРАНО КАДРОВ: {selected.length}</p>
                  <label>
                    Заголовок
                    <input value={reportTitle} onChange={(event) => setReportTitle(event.target.value)} />
                  </label>
                  <label>
                    Комментарий
                    <textarea value={reportNote} onChange={(event) => setReportNote(event.target.value)} rows={3} />
                  </label>
                  <button className="btn" disabled={busy || selected.length === 0} onClick={() => void buildReport()}>
                    Сформировать отчёт
                  </button>
                  {report && (
                    <div className="workspace-report-result">
                      <h3>{report.title}</h3>
                      <p>{report.frames} кадров · {report.findings} находок</p>
                      <div className="workspace-report-links">
                        <a href={report.pdf_url}>PDF</a>
                        <a href={report.csv_url}>CSV</a>
                        <a href={report.json_url}>JSON</a>
                        <a href={report.zip_url}>ZIP</a>
                      </div>
                      <object
                        className="workspace-pdf"
                        data={`${report.pdf_url}?inline=1`}
                        type="application/pdf"
                        aria-label="Предпросмотр PDF-отчёта"
                      >
                        <a href={report.pdf_url}>Открыть PDF</a>
                      </object>
                    </div>
                  )}
                </div>
              </div>
            )}
          </section>
        )}
      </div>
    </main>
  );
}
