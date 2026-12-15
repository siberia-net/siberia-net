import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import {
  apiUrl,
  createReport,
  getProject,
  getProjects,
  getReports,
  verifyReport,
  type Project,
  type ReportHistoryItem,
  type ReportResult,
} from "../lib/api";
import { friendlyError, formatDate, pluralRu } from "../lib/format";
import {
  Disclosure,
  EmptyState,
  LoadingBlock,
  Notice,
  PageHeader,
  Spinner,
  Tabs,
  type GoFn,
} from "./shared";
import { getBiolabStudies, getFieldCards, type BiolabStudySummary, type FieldCard } from "./workApi";

const Documents = lazy(() => import("./Documents").then((module) => ({ default: module.Documents })));

export function Reports({
  go,
  fieldId,
  projectId,
  analysisId,
  initialTab,
}: {
  go: GoFn;
  fieldId?: string;
  projectId?: string;
  analysisId?: string;
  initialTab?: string;
}) {
  const [tab, setTab] = useState(initialTab || "create");
  useEffect(() => {
    if (initialTab) setTab(initialTab);
  }, [initialTab]);
  const [fields, setFields] = useState<FieldCard[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [studies, setStudies] = useState<BiolabStudySummary[]>([]);
  const [history, setHistory] = useState<ReportHistoryItem[] | null>(null);
  const [error, setError] = useState("");

  const [fieldChoice, setFieldChoice] = useState(fieldId || "");
  const [dateFrom, setDateFrom] = useState(`${new Date().getFullYear()}-01-01`);
  const [dateTo, setDateTo] = useState(new Date().toISOString().slice(0, 10));

  const [reportProject, setReportProject] = useState(projectId || "");
  const [projectDetail, setProjectDetail] = useState<Project | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [title, setTitle] = useState("");
  const [note, setNote] = useState("");
  const [building, setBuilding] = useState(false);
  const [result, setResult] = useState<ReportResult | null>(null);
  const [buildError, setBuildError] = useState("");
  const [verifyState, setVerifyState] = useState<Record<string, { ok: boolean; reason?: string; sha256?: string }>>({});

  useEffect(() => {
    Promise.all([
      getFieldCards().catch(() => ({ items: [] as FieldCard[] })),
      getProjects().catch(() => ({ items: [] as Project[] })),
      getBiolabStudies().catch(() => ({ items: [] as BiolabStudySummary[] })),
      getReports().catch(() => ({ items: [] as ReportHistoryItem[], total: 0 })),
    ]).then(([fieldData, projectData, studyData, reportData]) => {
      setFields(fieldData.items.filter((card) => card.kind === "field" && !card.is_demo));
      setProjects(projectData.items);
      setStudies(studyData.items);
      setHistory(reportData.items);
      if (!initialTab && !projectId && reportData.items.length === 0) setTab("create");
    }).catch((exc) => setError(friendlyError(exc)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (fieldId) setFieldChoice(fieldId);
  }, [fieldId]);

  useEffect(() => {
    if (projectId) setReportProject(projectId);
  }, [projectId]);

  useEffect(() => {
    if (!reportProject) {
      setProjectDetail(null);
      return;
    }
    let cancelled = false;
    getProject(reportProject)
      .then((project) => {
        if (cancelled) return;
        setProjectDetail(project);
        setTitle((current) => current || `Отчёт по съёмке — ${project.name}`);
        if (analysisId) {
          setSelected((current) => (current.includes(analysisId) ? current : [analysisId, ...current]));
        }
      })
      .catch((exc) => {
        if (!cancelled) setBuildError(friendlyError(exc));
      });
    return () => {
      cancelled = true;
    };
  }, [reportProject, analysisId]);

  const realFields = fields;
  const realProjects = projects.filter((project) => !project.is_demo);
  const demoProjects = projects.filter((project) => project.is_demo);
  const selectedField = realFields.find((card) => card.field_id === fieldChoice);

  const frames = useMemo(() => {
    if (!projectDetail) return [];
    return projectDetail.series.flatMap((series) =>
      (series.items || [])
        .filter((item) => item.status === "ready" && item.analysis_id)
        .map((item) => ({ ...item, seriesName: series.name })),
    );
  }, [projectDetail]);

  const toggle = (id: string) => {
    setSelected((current) => (current.includes(id) ? current.filter((value) => value !== id) : [...current, id]));
  };

  const build = async () => {
    setBuildError("");
    setResult(null);
    if (!selected.length) {
      setBuildError("Выберите хотя бы один готовый кадр.");
      return;
    }
    if (!title.trim()) {
      setBuildError("Укажите название отчёта.");
      return;
    }
    setBuilding(true);
    try {
      const report = await createReport({
        analysis_ids: selected,
        title: title.trim(),
        project_id: reportProject || undefined,
        note: note.trim(),
      });
      setResult(report);
      const updated = await getReports().catch(() => null);
      if (updated) setHistory(updated.items);
    } catch (exc) {
      setBuildError(friendlyError(exc));
    } finally {
      setBuilding(false);
    }
  };

  const verify = async (reportId: string) => {
    try {
      const state = await verifyReport(reportId);
      setVerifyState((prev) => ({ ...prev, [reportId]: state }));
    } catch (exc) {
      setBuildError(friendlyError(exc));
    }
  };

  const periodQuery = `date_from=${encodeURIComponent(dateFrom)}&date_to=${encodeURIComponent(dateTo)}`;

  return (
    <div className="k2-view">
      <PageHeader
        title="Отчёты"
        description="Документы для руководителя и заказчика: резюме, подтверждённые результаты, исходные данные, экономика и ограничения."
      />

      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}

      <Tabs
        ariaLabel="Разделы отчётов"
        active={tab}
        onChange={setTab}
        tabs={[
          { id: "create", label: "Сформировать" },
          { id: "history", label: "История", count: history?.length || 0 },
          { id: "documents", label: "Документы и OCR" },
        ]}
      />

      {tab === "create" ? (
        <div className="k2-tab-body">
          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>Отчёт по полю</h2>
                <p>Единый документ по паспорту поля: подтверждённые наблюдения отдельно от предположений модели, экономика и ограничения.</p>
              </div>
            </div>
            {realFields.length === 0 ? (
              <EmptyState
                icon="fields"
                title="Полей с паспортом пока нет"
                text="Создайте поле, чтобы формировать отчёты по нему."
                action={<button type="button" className="k2-btn is-small" onClick={() => go("fields", { new: "1" })}>Создать поле</button>}
              />
            ) : (
              <>
                <div className="k2-form-grid is-two">
                  <label className="k2-field">
                    <span>Поле</span>
                    <select value={fieldChoice} onChange={(event) => setFieldChoice(event.target.value)}>
                      <option value="">Выберите поле</option>
                      {realFields.map((field) => <option key={field.field_id} value={field.field_id}>{field.name} · {field.crop || "—"} · {field.area_ha} га</option>)}
                    </select>
                  </label>
                </div>
                {selectedField ? (
                  <div className="k2-report-links is-compact">
                    <div>
                      <div>
                        <b>Отчёт по полю</b>
                        <span>{selectedField.confirmed_problems} подтверждено · {selectedField.pending_review} ждут проверки · PDF и CSV</span>
                      </div>
                      <a className="k2-btn is-small" href={apiUrl(`/api/intelligence/reports/field/${selectedField.field_id}.pdf`)} target="_blank" rel="noreferrer">PDF</a>
                      <a className="k2-btn is-ghost is-small" href={apiUrl(`/api/intelligence/reports/field/${selectedField.field_id}.csv`)}>CSV</a>
                    </div>
                    <div>
                      <div>
                        <b>Экономический отчёт</b>
                        <span>Измеренные данные и допущения раздельно, сценарии потерь</span>
                      </div>
                      <a className="k2-btn is-small" href={apiUrl(`/api/intelligence/reports/economics/${selectedField.field_id}.pdf`)} target="_blank" rel="noreferrer">PDF</a>
                      <a className="k2-btn is-ghost is-small" href={apiUrl(`/api/intelligence/reports/economics/${selectedField.field_id}.csv`)}>CSV</a>
                    </div>
                  </div>
                ) : (
                  <p className="k2-fine">Выберите поле, чтобы открыть PDF и CSV.</p>
                )}
              </>
            )}
          </section>

          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>Отчёт за период</h2>
                <p>Сводка по полям и подтверждённым наблюдениям за выбранные даты.</p>
              </div>
            </div>
            <div className="k2-period-row">
              <label className="k2-field">
                <span>С</span>
                <input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} />
              </label>
              <label className="k2-field">
                <span>По</span>
                <input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} />
              </label>
              <a className="k2-btn is-primary" href={apiUrl(`/api/intelligence/reports/period.pdf?${periodQuery}`)} target="_blank" rel="noreferrer">PDF за период</a>
              <a className="k2-btn is-ghost" href={apiUrl(`/api/intelligence/reports/period.csv?${periodQuery}`)}>CSV</a>
            </div>
          </section>

          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>Отчёт по съёмке с кадрами</h2>
                <p>Подписанный PDF с выбранными кадрами, находками и приложением. Можно проверить подпись.</p>
              </div>
            </div>
            {buildError ? <Notice tone="error" onClose={() => setBuildError("")}>{buildError}</Notice> : null}
            {result ? (
              <div className="k2-report-result">
                <div>
                  <span className="k2-label">Отчёт сформирован</span>
                  <h3>{result.title}</h3>
                  <p>{result.frames} кадров · {result.findings} находок · {formatDate(new Date().toISOString(), true)}</p>
                </div>
                <div className="k2-link-row">
                  <a className="k2-btn is-primary" href={result.pdf_url} target="_blank" rel="noreferrer">Открыть PDF</a>
                  <a className="k2-btn is-ghost" href={result.csv_url}>CSV</a>
                  <a className="k2-btn is-ghost" href={result.json_url} target="_blank" rel="noreferrer">JSON</a>
                  <a className="k2-btn is-ghost" href={result.zip_url}>ZIP с оригиналами</a>
                  <button type="button" className="k2-btn is-ghost" onClick={() => void verify(result.report_id)}>Проверить подпись</button>
                </div>
                {verifyState[result.report_id] ? (
                  <Notice tone={verifyState[result.report_id].ok ? "ok" : "warn"}>
                    {verifyState[result.report_id].ok
                      ? `Подпись верна · SHA-256 ${verifyState[result.report_id].sha256?.slice(0, 20)}…`
                      : verifyState[result.report_id].reason || "Подпись не совпала или файл изменился."}
                  </Notice>
                ) : null}
              </div>
            ) : null}
            {projects.length === 0 ? (
              <p className="k2-empty-inline">Проектов съёмок пока нет.</p>
            ) : (
              <>
                <div className="k2-form-grid is-two">
                  <label className="k2-field">
                    <span>Проект съёмки</span>
                    <select value={reportProject} onChange={(event) => { setReportProject(event.target.value); setSelected([]); setResult(null); }}>
                      <option value="">Выберите проект</option>
                      {realProjects.map((project) => <option key={project.id} value={project.id}>{project.name} ({project.stats.ready} готово)</option>)}
                      {demoProjects.length ? (
                        <optgroup label="Демонстрационные (не ваши данные)">
                          {demoProjects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
                        </optgroup>
                      ) : null}
                    </select>
                  </label>
                  <label className="k2-field">
                    <span>Титул отчёта</span>
                    <input value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Например, Осмотр северного поля за июнь" />
                  </label>
                </div>
                {projectDetail ? (
                  <>
                    {projectDetail.is_demo ? (
                      <Notice tone="info">Выбран демонстрационный проект — в отчёте будут примеры, а не данные вашего хозяйства.</Notice>
                    ) : null}
                    <div className="k2-frame-pick">
                      {frames.length === 0 ? (
                        <p className="k2-empty-inline">В проекте нет готовых кадров для отчёта.</p>
                      ) : (
                        frames.map((item) => (
                          <label key={item.id} className={selected.includes(item.analysis_id!) ? "is-checked" : ""}>
                            <input type="checkbox" checked={selected.includes(item.analysis_id!)} onChange={() => toggle(item.analysis_id!)} />
                            {item.summary?.thumb_url || item.summary?.image_url ? (
                              <img src={item.summary?.thumb_url || item.summary?.image_url} alt="" loading="lazy" />
                            ) : null}
                            <span>
                              <b>{item.source_name}</b>
                              <small>{item.seriesName} · {item.summary?.findings ?? 0} находок</small>
                            </span>
                          </label>
                        ))
                      )}
                    </div>
                    <label className="k2-field">
                      <span>Комментарий специалиста к отчёту</span>
                      <textarea rows={3} value={note} onChange={(event) => setNote(event.target.value)} placeholder="Выводы, оговорки, рекомендации" />
                    </label>
                    <div className="k2-form-actions">
                      <button type="button" className="k2-btn is-primary" disabled={building || selected.length === 0} onClick={() => void build()}>
                        {building ? <Spinner label="Формируем документ…" /> : `Сформировать отчёт (${selected.length})`}
                      </button>
                      <span className="k2-fine">Выбрано кадров: {selected.length}. Подпись создаётся локальным ключом KARDON.</span>
                    </div>
                  </>
                ) : (
                  <p className="k2-fine">Выберите проект, чтобы увидеть готовые кадры.</p>
                )}
              </>
            )}
          </section>

          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>Отчёты BioLab и документы</h2>
                <p>Научные отчёты по исследованиям растений и работа с документами.</p>
              </div>
            </div>
            {studies.length ? (
              <ul className="k2-report-links is-compact">
                {studies.slice(0, 5).map((study) => (
                  <li key={study.id}>
                    <div>
                      <b>{study.name}</b>
                      <span>{study.crop || "культура не указана"} · наблюдений: {study.observations_count}</span>
                    </div>
                    <button type="button" className="k2-btn is-ghost is-small" onClick={() => go("biolab", { study: study.id })}>Открыть</button>
                    <a className="k2-btn is-small" href={apiUrl(`/api/biolab/studies/${study.id}/report.pdf`)} target="_blank" rel="noreferrer">PDF</a>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="k2-fine">Исследований BioLab пока нет. <button type="button" className="k2-link" onClick={() => go("biolab")}>Создать исследование</button></p>
            )}
            <div className="k2-link-row">
              <button type="button" className="k2-link" onClick={() => setTab("documents")}>Открыть документы и OCR</button>
            </div>
          </section>
        </div>
      ) : null}

      {tab === "documents" ? (
        <div className="k2-tab-body">
          <Suspense fallback={<LoadingBlock label="Открываем документы…" />}>
            <Documents />
          </Suspense>
        </div>
      ) : null}

      {tab === "history" ? (
        <div className="k2-tab-body">
          {!history ? (
            <LoadingBlock label="Загружаем историю отчётов…" />
          ) : history.length === 0 ? (
            <EmptyState icon="reports" title="Отчётов пока нет" text="Сформируйте первый отчёт во вкладке «Сформировать»." />
          ) : (
            <ul className="k2-report-history">
              {history.map((report) => (
                <li key={report.report_id}>
                  <div>
                    <b>{report.title}</b>
                    <span>
                      {formatDate(report.generated_at, true)} · {report.frames} {pluralRu(report.frames, "кадр", "кадра", "кадров")} · {report.findings} находок
                      {report.signed ? " · подписан" : ""}
                    </span>
                    {verifyState[report.report_id] ? (
                      <small className={verifyState[report.report_id].ok ? "is-ok" : "is-warn"}>
                        {verifyState[report.report_id].ok
                          ? `Подпись верна · SHA-256 ${verifyState[report.report_id].sha256?.slice(0, 16)}…`
                          : verifyState[report.report_id].reason || "Подпись не совпала"}
                      </small>
                    ) : null}
                  </div>
                  <div className="k2-link-row">
                    <a className="k2-btn is-small" href={report.pdf_url} target="_blank" rel="noreferrer">PDF</a>
                    <a className="k2-btn is-ghost is-small" href={report.zip_url}>ZIP</a>
                    <a className="k2-btn is-ghost is-small" href={report.json_url} target="_blank" rel="noreferrer">JSON</a>
                    <button type="button" className="k2-btn is-ghost is-small" onClick={() => void verify(report.report_id)}>Проверить подпись</button>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <Disclosure summary="Чем отличаются отчёты">
            <ul className="k2-limits">
              <li>Отчёт по полю и экономический отчёт собираются из паспорта поля, наблюдений и допущений; подтверждённые результаты отделены от предположений модели.</li>
              <li>Отчёт по съёмке формируется по выбранным кадрам, подписывается локальным ключом Ed25519 и содержит ZIP с оригиналами.</li>
              <li>Отчёт BioLab содержит средние по группам, исследовательские p-value и ограничения методов.</li>
            </ul>
          </Disclosure>
        </div>
      ) : null}
    </div>
  );
}
