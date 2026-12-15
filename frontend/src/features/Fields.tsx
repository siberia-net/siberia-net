import { useEffect, useState } from "react";
import { apiUrl, createAgroField, getProject, type Project } from "../lib/api";
import { createProject } from "../lib/api";
import { friendlyError, formatDate, pluralRu } from "../lib/format";
import { GroupedBarChart, LineChart } from "../charts/core";
import { EconomicsPanel } from "./EconomicsPanel";
import { SeriesFrames } from "./Frames";
import { QueueDetail } from "./QueueDetail";
import {
  Disclosure,
  EmptyState,
  EvidenceBadge,
  Icon,
  LoadingBlock,
  Modal,
  Notice,
  PageHeader,
  Spinner,
  Tabs,
  type GoFn,
} from "./shared";
import {
  getFieldCards,
  getFieldDetail,
  observationQueueItem,
  updateTask,
  type FieldCard,
  type FieldDetail,
  type ObservationDetail,
} from "./workApi";

function ObservationModal({
  observation,
  fieldName,
  isDemo,
  onClose,
  onChanged,
}: {
  observation: ObservationDetail;
  fieldName: string;
  isDemo: boolean;
  onClose: () => void;
  onChanged: () => Promise<void>;
}) {
  return (
    <Modal open title="Наблюдение растения" onClose={onClose} wide>
      <QueueDetail
        item={observationQueueItem(observation, fieldName, isDemo)}
        onChanged={onChanged}
        onClose={onClose}
      />
    </Modal>
  );
}

function FieldFormModal({
  open,
  onClose,
  project,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  project?: Project | null;
  onCreated: (fieldId: string) => void;
}) {
  const [name, setName] = useState("");
  const [crop, setCrop] = useState("");
  const [season, setSeason] = useState(String(new Date().getFullYear()));
  const [area, setArea] = useState("");
  const [soil, setSoil] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setName(project?.name || "");
    setCrop("");
    setSeason(String(new Date().getFullYear()));
    setArea("");
    setSoil("");
    setNotes(project?.description || "");
    setError("");
  }, [open, project?.id, project?.name, project?.description]);

  const submit = async () => {
    setError("");
    const title = name.trim();
    const areaValue = Number(area.replace(",", "."));
    if (!title) {
      setError("Укажите название поля.");
      return;
    }
    if (!Number.isFinite(areaValue) || areaValue <= 0) {
      setError("Площадь должна быть больше нуля, в гектарах.");
      return;
    }
    setBusy(true);
    try {
      let projectId = project?.id || "";
      if (!projectId) {
        const description = [crop.trim(), season.trim(), `${areaValue} га`].filter(Boolean).join(" · ");
        const created = await createProject(title, description);
        projectId = created.id;
      }
      const response = await createAgroField({
        name: title,
        crop: crop.trim(),
        season: season.trim(),
        area_ha: areaValue,
        soil: soil.trim(),
        notes: notes.trim(),
        project_id: projectId,
      });
      onClose();
      onCreated(response.field.field_id);
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      title={project ? "Паспорт поля для проекта" : "Новое поле"}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="k2-btn is-ghost" onClick={onClose} disabled={busy}>Отмена</button>
          <button type="button" className="k2-btn is-primary" onClick={() => void submit()} disabled={busy}>
            {busy ? <Spinner label="Сохраняем…" /> : project ? "Создать паспорт" : "Создать поле"}
          </button>
        </>
      }
    >
      {error ? <Notice tone="error">{error}</Notice> : null}
      <p className="k2-fine">
        {project
          ? "Паспорт свяжет существующий проект съёмок с агрономическими наблюдениями, экономикой и отчётами."
          : "Для поля автоматически создаётся проект съёмок — вам не придётся выбирать его отдельно в других разделах."}
      </p>
      <div className="k2-form-grid is-two">
        <label className="k2-field">
          <span>Название поля</span>
          <input value={name} onChange={(event) => setName(event.target.value)} placeholder="Например, Северный клин" disabled={Boolean(project)} />
        </label>
        <label className="k2-field">
          <span>Культура</span>
          <input value={crop} onChange={(event) => setCrop(event.target.value)} placeholder="Пшеница, томат, рапс…" />
        </label>
        <label className="k2-field">
          <span>Сезон</span>
          <input value={season} onChange={(event) => setSeason(event.target.value)} placeholder="2026" />
        </label>
        <label className="k2-field">
          <span>Площадь, га</span>
          <input inputMode="decimal" value={area} onChange={(event) => setArea(event.target.value)} placeholder="42,5" />
        </label>
        <label className="k2-field">
          <span>Почва (необязательно)</span>
          <input value={soil} onChange={(event) => setSoil(event.target.value)} placeholder="Чернозём, суглинок…" />
        </label>
        <label className="k2-field">
          <span>Заметки (необязательно)</span>
          <input value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Что важно знать о поле" />
        </label>
      </div>
    </Modal>
  );
}

export function Fields({
  go,
  fieldId,
  projectId,
  openNew,
}: {
  go: GoFn;
  fieldId?: string;
  projectId?: string;
  openNew?: boolean;
}) {
  const [cards, setCards] = useState<FieldCard[] | null>(null);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(Boolean(openNew));
  const [linkProject, setLinkProject] = useState<Project | null>(null);

  const loadCards = () => {
    setError("");
    getFieldCards()
      .then((data) => setCards(data.items))
      .catch((exc) => setError(friendlyError(exc)));
  };

  useEffect(() => {
    loadCards();
  }, []);

  useEffect(() => {
    if (openNew) setFormOpen(true);
  }, [openNew]);

  if (fieldId || projectId) {
    return (
      <FieldDetailView
        go={go}
        fieldId={fieldId}
        projectId={projectId}
        onChangedCards={loadCards}
      />
    );
  }

  const realFields = (cards || []).filter((card) => card.kind === "field" && !card.is_demo);
  const realProjects = (cards || []).filter((card) => card.kind === "project" && !card.is_demo);
  const demoCards = (cards || []).filter((card) => card.is_demo);

  return (
    <div className="k2-view">
      <PageHeader
        title="Поля"
        description="Паспорт поля объединяет культуру, площадь, наблюдения, съёмки, экономику и отчёты."
        actions={
          <button
            type="button"
            className="k2-btn is-primary"
            onClick={() => {
              setLinkProject(null);
              setFormOpen(true);
            }}
          >
            <Icon name="plus" size={16} /> Новое поле
          </button>
        }
      />

      {error ? (
        <Notice tone="error" action={<button type="button" className="k2-btn is-small" onClick={loadCards}>Повторить</button>}>
          {error}
        </Notice>
      ) : null}
      {!cards && !error ? <LoadingBlock label="Загружаем поля…" /> : null}

      {cards ? (
        <>
          {realFields.length === 0 && realProjects.length === 0 ? (
            <EmptyState
              icon="fields"
              title="Полей пока нет"
              text="Создайте первое поле — KARDON подготовит для него проект съёмок, наблюдения, экономику и отчёты."
              action={
                <button type="button" className="k2-btn is-primary" onClick={() => setFormOpen(true)}>
                  Создать поле
                </button>
              }
            />
          ) : null}

          {realFields.length ? (
            <section className="k2-block" aria-labelledby="fields-list-title">
              <div className="k2-block-head">
                <div>
                  <h2 id="fields-list-title">Поля с паспортом</h2>
                  <p>Нажмите на поле, чтобы открыть его карточку.</p>
                </div>
              </div>
              <div className="k2-table-wrap">
                <table className="k2-table k2-table-clickable">
                  <thead>
                    <tr>
                      <th>Поле</th>
                      <th>Культура и сезон</th>
                      <th className="is-num">Площадь</th>
                      <th>Наблюдения</th>
                      <th>Последнее состояние</th>
                      <th aria-label="Открыть" />
                    </tr>
                  </thead>
                  <tbody>
                    {realFields.map((card) => (
                      <tr key={card.id} onClick={() => go("fields", { field: card.field_id })}>
                        <td>
                          <b>{card.name}</b>
                          <small className="k2-table-sub">
                            {card.series_count
                              ? `${card.series_count} ${pluralRu(card.series_count, "съёмка", "съёмки", "съёмок")} · ${card.photos} ${pluralRu(card.photos, "кадр", "кадра", "кадров")}`
                              : "Съёмок пока нет"}
                          </small>
                        </td>
                        <td>{card.crop || "—"} <span className="k2-muted">{card.season}</span></td>
                        <td className="is-num">{card.area_ha} га</td>
                        <td>
                          <span className="k2-inline-counts">
                            <span><b>{card.confirmed_problems}</b> подтв.</span>
                            <span className={card.pending_review ? "is-warn" : ""}><b>{card.pending_review}</b> ждут</span>
                          </span>
                        </td>
                        <td>
                          {card.latest_observation ? (
                            <span className="k2-inline-evidence">
                              <EvidenceBadge evidence={card.latest_observation.evidence} />
                              <span>{card.latest_observation.disease}</span>
                            </span>
                          ) : (
                            <span className="k2-muted">Наблюдений нет</span>
                          )}
                        </td>
                        <td className="is-arrow"><Icon name="forward" size={16} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}

          {realProjects.length ? (
            <section className="k2-block" aria-labelledby="project-fields-title">
              <div className="k2-block-head">
                <div>
                  <h2 id="project-fields-title">Проекты съёмок без паспорта</h2>
                  <p>Съёмки уже есть, но культура и площадь не указаны. Можно открыть кадры или создать паспорт поля.</p>
                </div>
              </div>
              <ul className="k2-simple-list">
                {realProjects.map((card) => (
                  <li key={card.id}>
                    <button type="button" className="k2-simple-row" onClick={() => go("fields", { project: card.project_id })}>
                      <span>
                        <b>{card.name}</b>
                        <small>{card.series_count} серий · {card.photos} кадров · ждут проверки: {card.pending_review}</small>
                      </span>
                      <Icon name="forward" size={16} />
                    </button>
                    <button
                      type="button"
                      className="k2-btn is-ghost is-small"
                      onClick={() => {
                        setLinkProject({ id: card.project_id, name: card.name, description: card.notes } as Project);
                        setFormOpen(true);
                      }}
                    >
                      Создать паспорт
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          {demoCards.length ? (
            <section className="k2-demo-strip" aria-labelledby="demo-fields-title">
              <div>
                <h2 id="demo-fields-title">Демонстрационные поля и проекты</h2>
                <p>Примеры с явной пометкой. Не смешиваются с реальными полями и не входят в сводку хозяйства.</p>
              </div>
              <div className="k2-demo-links">
                {demoCards.map((card) => (
                  <button
                    key={card.id}
                    type="button"
                    className="k2-btn is-ghost is-small"
                    onClick={() => go("fields", card.field_id ? { field: card.field_id } : { project: card.project_id })}
                  >
                    <Icon name="leaf" size={14} /> {card.name} · демо
                  </button>
                ))}
              </div>
            </section>
          ) : null}
        </>
      ) : null}

      <FieldFormModal
        open={formOpen}
        project={linkProject}
        onClose={() => {
          setFormOpen(false);
          if (openNew) go("fields", {});
        }}
        onCreated={(id) => {
          loadCards();
          go("fields", { field: id });
        }}
      />
    </div>
  );
}

function FieldDetailView({
  go,
  fieldId,
  projectId,
  onChangedCards,
}: {
  go: GoFn;
  fieldId?: string;
  projectId?: string;
  onChangedCards: () => void;
}) {
  const [detail, setDetail] = useState<FieldDetail | null>(null);
  const [project, setProject] = useState<Project | null>(null);
  const [linkedFieldId, setLinkedFieldId] = useState(fieldId || "");
  const [error, setError] = useState("");
  const [tab, setTab] = useState("overview");
  const [selectedObs, setSelectedObs] = useState<ObservationDetail | null>(null);
  const [passportOpen, setPassportOpen] = useState(false);
  const [taskBusy, setTaskBusy] = useState("");

  const load = async () => {
    setError("");
    try {
      let fid = linkedFieldId;
      if (!fid && projectId) {
        const cards = await getFieldCards();
        const linked = cards.items.find((card) => card.kind === "field" && card.project_id === projectId);
        if (linked?.field_id) {
          fid = linked.field_id;
          setLinkedFieldId(fid);
        }
      }
      if (fid) {
        const next = await getFieldDetail(fid);
        setDetail(next);
        if (next.project_id) {
          const fullProject = await getProject(next.project_id).catch(() => next.project || null);
          setProject(fullProject);
        } else {
          setProject(null);
        }
      } else if (projectId) {
        const p = await getProject(projectId);
        setProject(p);
        setDetail(null);
      }
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  useEffect(() => {
    setDetail(null);
    setProject(null);
    setTab("overview");
    setSelectedObs(null);
    setLinkedFieldId(fieldId || "");
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fieldId, projectId]);

  if (error) {
    return (
      <div className="k2-view">
        <button type="button" className="k2-back" onClick={() => go("fields")}>
          <Icon name="back" size={16} /> Все поля
        </button>
        <Notice tone="error" action={<button type="button" className="k2-btn is-small" onClick={() => void load()}>Повторить</button>}>
          {error}
        </Notice>
      </div>
    );
  }
  if (fieldId && !detail) {
    return (
      <div className="k2-view">
        <LoadingBlock label="Открываем карточку поля…" />
      </div>
    );
  }
  if (!fieldId && !project) {
    return (
      <div className="k2-view">
        <LoadingBlock label="Открываем проект…" />
      </div>
    );
  }

  if (!detail && project) {
    return (
      <ProjectOnlyField
        go={go}
        project={project}
        onBack={() => go("fields")}
        onCreatePassport={() => setPassportOpen(true)}
        passportModal={
          <FieldFormModal
            open={passportOpen}
            project={project}
            onClose={() => setPassportOpen(false)}
            onCreated={(id) => {
              onChangedCards();
              go("fields", { field: id });
            }}
          />
        }
      />
    );
  }

  if (!detail) return null;
  const field = detail.field;
  const projectData = project || detail.project;
  const isDemo = detail.is_demo;
  const stats = detail.stats;
  const lastConfirmed = detail.latest_confirmed;
  const timelineSeries = detail.timeline?.series || [];
  const surveyDate = (value: number) =>
    new Date(value).toLocaleDateString("ru-RU", { day: "2-digit", month: "short" });
  const seriesPoints = (key: string) =>
    timelineSeries.flatMap((item, index) => {
      const value = item.means?.[key];
      if (typeof value !== "number" || !Number.isFinite(value)) return [];
      const parsed = Date.parse(item.date || "");
      const x = Number.isFinite(parsed) ? parsed : index;
      const change = item.change_from_previous;
      const meta = `${item.name} · кадров: ${item.frames}${change && !change.comparable ? ` · ${change.warnings.join("; ")}` : change?.comparable ? " · условия сопоставимы" : ""}`;
      return [{ x, y: value, meta }];
    });
  const observationDays = Array.from(
    (detail.timeline?.observations || []).reduce((map, item) => {
      const key = item.date || "без даты";
      const current = map.get(key) || { confirmed: 0, pending: 0 };
      if (item.confirmed) current.confirmed += 1;
      else current.pending += 1;
      map.set(key, current);
      return map;
    }, new Map<string, { confirmed: number; pending: number }>()),
  )
    .sort((left, right) => left[0].localeCompare(right[0]))
    .slice(-8);

  const toggleTask = async (taskId: string, current: string) => {
    setTaskBusy(taskId);
    try {
      await updateTask(taskId, { status: current === "open" ? "done" : "open" });
      await load();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setTaskBusy("");
    }
  };

  const reloadAndObs = async () => {
    const currentId = selectedObs?.id;
    await load();
    if (currentId) {
      try {
        const cards = await getFieldDetail(field.field_id);
        const updated = cards.observations.find((obs) => obs.id === currentId);
        if (updated) setSelectedObs(updated);
      } catch {
        // ignore
      }
    }
  };

  return (
    <div className="k2-view k2-field-view">
      <button type="button" className="k2-back" onClick={() => go("fields")}>
        <Icon name="back" size={16} /> Все поля
      </button>

      <header className="k2-field-head">
        <div className="k2-field-title">
          <div className="k2-field-tags">
            {isDemo ? <span className="k2-tag is-demo">Демонстрационное поле</span> : null}
            {field.crop ? <span className="k2-tag">{field.crop}</span> : null}
            {field.season ? <span className="k2-tag">Сезон {field.season}</span> : null}
            <span className="k2-tag">{field.area_ha} га</span>
          </div>
          <h1>{field.name}</h1>
          {field.notes ? <p>{field.notes}</p> : null}
        </div>
        <div className="k2-page-actions">
          <button
            type="button"
            className="k2-btn is-primary"
            onClick={() => go("surveys", projectData ? { import: "1", project: projectData.id } : { import: "1" })}
          >
            <Icon name="upload" size={16} /> Загрузить съёмку
          </button>
          <button type="button" className="k2-btn" onClick={() => go("analysis", { field: field.field_id })}>
            <Icon name="leaf" size={16} /> Диагностика листа
          </button>
          <a className="k2-btn is-ghost" href={detail.reports.field_pdf} target="_blank" rel="noreferrer">
            <Icon name="download" size={16} /> PDF отчёта
          </a>
        </div>
      </header>

      <div className="k2-field-summary">
        <div className="k2-summary-main">
          {lastConfirmed ? (
            <>
              <span className="k2-label">Последнее подтверждённое наблюдение</span>
              <b>{lastConfirmed.crop || "Культура не указана"} · {lastConfirmed.disease}</b>
              <small>{formatDate(lastConfirmed.reviewed_at || "", true)} · {lastConfirmed.reviewer || "специалист не указан"}</small>
            </>
          ) : stats.observations_total ? (
            <>
              <span className="k2-label">Состояние растений</span>
              <b>Подтверждённых наблюдений пока нет</b>
              <small>{stats.pending} {stats.pending === 1 ? "предположение модели ждёт" : "предположений модели ждут"} проверки специалистом.</small>
            </>
          ) : (
            <>
              <span className="k2-label">Состояние растений</span>
              <b>Наблюдений пока нет</b>
              <small>Загрузите фото листа или съёмку, чтобы получить первые результаты.</small>
            </>
          )}
        </div>
        <dl className="k2-inline-stats">
          <div><dt>Подтверждено</dt><dd>{stats.confirmed}</dd></div>
          <div><dt>Ждут проверки</dt><dd className={stats.pending ? "is-warn" : ""}>{stats.pending}</dd></div>
          <div><dt>Исправлено</dt><dd>{stats.corrected}</dd></div>
          <div><dt>Кадров</dt><dd>{stats.photos}</dd></div>
        </dl>
      </div>

      <Tabs
        ariaLabel="Разделы поля"
        active={tab}
        onChange={setTab}
        tabs={[
          { id: "overview", label: "Обзор" },
          { id: "observations", label: "Наблюдения", count: stats.observations_total },
          { id: "surveys", label: "Съёмки", count: projectData?.series?.length || 0 },
          { id: "economics", label: "Экономика" },
          { id: "reports", label: "Отчёты" },
        ]}
      />

      {tab === "overview" ? (
        <div className="k2-tab-body">
          {detail.queue.items.length ? (
            <Notice tone="warn" action={<button type="button" className="k2-btn is-small" onClick={() => go("tasks", { field: field.field_id })}>Открыть очередь</button>}>
              По полю ждут решения: {detail.queue.total}. Приоритет объясняется в очереди проверки.
            </Notice>
          ) : null}
          <div className="k2-overview-grid is-even">
            <section className="k2-block">
              <div className="k2-block-head">
                <div>
                  <h2>Наблюдения</h2>
                  <p>Последние записи с доказательным статусом.</p>
                </div>
                {stats.observations_total > 0 ? (
                  <button type="button" className="k2-link" onClick={() => setTab("observations")}>Все ({stats.observations_total})</button>
                ) : null}
              </div>
              {detail.observations.length === 0 ? (
                <EmptyState
                  icon="leaf"
                  title="Наблюдений пока нет"
                  text="Проверьте лист по фото или загрузите съёмку."
                  action={<button type="button" className="k2-btn is-small" onClick={() => go("analysis", { field: field.field_id })}>Диагностика листа</button>}
                />
              ) : (
                <ul className="k2-observation-list">
                  {detail.observations.slice(0, 4).map((obs) => (
                    <li key={obs.id}>
                      <button type="button" onClick={() => setSelectedObs(obs)}>
                        {obs.image_url ? <img src={obs.image_url} alt="" loading="lazy" /> : <span className="k2-thumb-fallback"><Icon name="leaf" size={18} /></span>}
                        <span>
                          <b>{obs.corrected_disease || obs.disease}</b>
                          <small>{obs.corrected_crop || obs.crop} · {formatDate(obs.created_at, true)}</small>
                        </span>
                        <EvidenceBadge evidence={obs.evidence} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="k2-block">
              <div className="k2-block-head">
                <div>
                  <h2>Съёмки и кадры</h2>
                  <p>
                    {projectData
                      ? `${projectData.series.length} ${pluralRu(projectData.series.length, "серия", "серии", "серий")} · ${projectData.stats.photos} ${pluralRu(projectData.stats.photos, "кадр", "кадра", "кадров")}`
                      : "Проект съёмок не связан с полем."}
                  </p>
                </div>
                {projectData ? (
                  <button type="button" className="k2-link" onClick={() => setTab("surveys")}>Все съёмки</button>
                ) : null}
              </div>
              {projectData ? (
                <>
                  <SeriesFrames
                    project={projectData}
                    compact
                    maxPerSeries={4}
                    onOpenAnalysis={(id) => go("analysis", { analysis: id, project: projectData.id })}
                  />
                  <div className="k2-link-row">
                    <button type="button" className="k2-btn is-ghost is-small" onClick={() => go("surveys", { project: projectData.id })}>
                      <Icon name="map" size={14} /> Карта и 3D
                    </button>
                  </div>
                </>
              ) : (
                <EmptyState
                  icon="surveys"
                  title="Съёмок пока нет"
                  text="У поля ещё нет связанного проекта съёмок."
                  action={<button type="button" className="k2-btn is-small" onClick={() => go("surveys", { import: "1" })}>Загрузить съёмку</button>}
                />
              )}
            </section>
          </div>

          {detail.timeline && (detail.timeline.confirmed_changes.length > 0 || detail.timeline.series.length > 0 || detail.timeline.observations.length > 0) ? (
            <section className="k2-block">
              <div className="k2-block-head">
                <div>
                  <h2>Динамика во времени</h2>
                  <p>Наблюдения и съёмки в хронологии. Показаны зафиксированные значения; причины изменений по одним снимкам не устанавливаются.</p>
                </div>
                <a className="k2-btn is-ghost is-small" href={detail.reports.timeline_csv}>CSV динамики</a>
              </div>
              {observationDays.length >= 2 ? (
                <GroupedBarChart
                  title="Наблюдения по датам"
                  subtitle="Подтверждённые записи и предположения, ожидающие проверки"
                  categories={observationDays.map(([date]) => (date === "без даты" ? date : formatDate(date)))}
                  series={[
                    { id: "confirmed", name: "Подтверждено", color: "chlorophyll", values: observationDays.map(([, value]) => value.confirmed) },
                    { id: "pending", name: "Ждёт проверки", color: "pollen", values: observationDays.map(([, value]) => value.pending) },
                  ]}
                  formatY={(value) => String(Math.round(value))}
                  unit="Наблюдений"
                  height={230}
                  name="kardon-field-observations-timeline"
                  animateKey={field.field_id}
                  footnote="Учитываются только зафиксированные наблюдения растений. Изменения состояния фиксируются по подтверждённым записям."
                />
              ) : null}
              {timelineSeries.length ? (
                <div className="kc-chart-grid">
                  <LineChart
                    title="Доля растительности по съёмкам"
                    subtitle="Средние RGB-показатели кадров съёмки"
                    series={[
                      { id: "vegetation_fraction", name: "Доля растительности", color: "chlorophyll", points: seriesPoints("vegetation_fraction") },
                      { id: "low_vigor_fraction", name: "Низкая жизненность", color: "clay", points: seriesPoints("low_vigor_fraction") },
                    ]}
                    formatX={surveyDate}
                    formatY={(value) => `${Math.round(value * 100)}%`}
                    yDomain={[0, 1]}
                    unit="Доля кадра, %"
                    name="kardon-field-vegetation-timeline"
                    animateKey={field.field_id}
                    footnote="RGB-индексы — не NDVI. Сравнивать съёмки можно только при близких условиях освещения, камеры и ракурса; предупреждения показаны в подсказке."
                  />
                  <LineChart
                    title="RGB-индексы растительности"
                    subtitle="ExG, VARI и GLI — средние по кадрам съёмки"
                    series={[
                      { id: "exg_mean", name: "ExG", color: "chlorophyll", points: seriesPoints("exg_mean") },
                      { id: "vari_mean", name: "VARI", color: "pollen", points: seriesPoints("vari_mean") },
                      { id: "gli_mean", name: "GLI", color: "steel", points: seriesPoints("gli_mean") },
                    ]}
                    formatX={surveyDate}
                    formatY={(value) => value.toFixed(3)}
                    yLabel="Индекс"
                    name="kardon-field-rgb-indices"
                    animateKey={field.field_id}
                    footnote="Индексы основаны на RGB-каналах обычной камеры; они не заменяют мультиспектральные измерения и не являются диагнозом."
                  />
                </div>
              ) : null}
              {detail.timeline.confirmed_changes.length ? (
                <div className="k2-timeline-block">
                  <h3>Подтверждённые изменения</h3>
                  <ul className="k2-timeline-events">
                    {detail.timeline.confirmed_changes.map((change, index) => (
                      <li key={`${change.date}-${index}`}>
                        <span>{formatDate(change.date)}</span>
                        <p>{change.text}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : detail.timeline.observations.length ? (
                <p className="k2-fine">Подтверждённых наблюдений пока нет — динамику состояния по ним не строим.</p>
              ) : null}
              {detail.timeline.series.length ? (
                <Disclosure summary="Таблица съёмок и условий">
                <div className="k2-table-wrap">
                  <table className="k2-table">
                    <thead>
                      <tr>
                        <th>Дата</th>
                        <th>Съёмка</th>
                        <th className="is-num">Кадров</th>
                        <th className="is-num">Растительность, %</th>
                        <th className="is-num">ExG</th>
                        <th className="is-num">Δ к пред., п.п.</th>
                        <th>Сопоставимость условий</th>
                      </tr>
                    </thead>
                    <tbody>
                      {detail.timeline.series.map((item) => {
                        const fraction = item.means.vegetation_fraction;
                        const exg = item.means.exg_mean;
                        const delta = item.change_from_previous?.deltas.vegetation_fraction;
                        const change = item.change_from_previous;
                        return (
                          <tr key={item.series_id}>
                            <td>{formatDate(item.date)}</td>
                            <td>
                              <b>{item.name}</b>
                              {item.location ? <small className="k2-table-sub">{item.location}</small> : null}
                            </td>
                            <td className="is-num">{item.frames}</td>
                            <td className="is-num">{fraction != null ? `${(fraction * 100).toFixed(1)}%` : "—"}</td>
                            <td className="is-num">{exg != null ? exg.toFixed(3) : "—"}</td>
                            <td className="is-num">
                              {delta != null ? `${delta >= 0 ? "+" : ""}${(delta * 100).toFixed(1)}` : "—"}
                            </td>
                            <td>
                              {change ? (
                                change.comparable ? (
                                  <span>сопоставимо</span>
                                ) : (
                                  <span className="k2-warn-text">{change.warnings.join("; ")}</span>
                                )
                              ) : (
                                <span className="k2-muted">первая съёмка</span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                </Disclosure>
              ) : detail.timeline.observations.length ? (
                <p className="k2-fine">Съёмок в режиме «Растительность» пока нет — сравнение RGB-индексов появится после первой такой съёмки.</p>
              ) : null}
              <p className="k2-fine">{detail.timeline.notes[1]}</p>
            </section>
          ) : null}

          {detail.tasks.length ? (
            <section className="k2-block">
              <div className="k2-block-head">
                <div>
                  <h2>Задачи по полю</h2>
                  <p>Поручения, созданные из проверки или добавленные вручную.</p>
                </div>
              </div>
              <ul className="k2-task-compact">
                {detail.tasks.filter((task) => task.status === "open").slice(0, 4).map((task) => (
                  <li key={task.id}>
                    <button
                      type="button"
                      className="k2-check"
                      aria-label="Отметить выполненной"
                      disabled={taskBusy === task.id}
                      onClick={() => void toggleTask(task.id, task.status)}
                    >
                      <Icon name="check" size={14} />
                    </button>
                    <span>
                      <b>{task.title}</b>
                      {task.description ? <small>{task.description}</small> : null}
                    </span>
                    <small>{formatDate(task.created_at)}</small>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </div>
      ) : null}

      {tab === "observations" ? (
        <div className="k2-tab-body">
          <div className="k2-block-head">
            <div>
              <h2>Наблюдения растений</h2>
              <p>Предположения модели, подтверждённые и исправленные результаты хранятся раздельно.</p>
            </div>
            <button type="button" className="k2-btn is-small" onClick={() => go("analysis", { field: field.field_id })}>
              <Icon name="plus" size={14} /> Добавить наблюдение
            </button>
          </div>
          {detail.observations.length === 0 ? (
            <EmptyState icon="leaf" title="Наблюдений пока нет" text="Загрузите фото листа для диагностики." />
          ) : (
            <div className="k2-table-wrap">
              <table className="k2-table k2-table-clickable">
                <thead>
                  <tr>
                    <th>Снимок</th>
                    <th>Предположение модели</th>
                    <th>Решение специалиста</th>
                    <th>Доказательный статус</th>
                    <th>Дата</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.observations.map((obs) => (
                    <tr key={obs.id} onClick={() => setSelectedObs(obs)}>
                      <td>
                        {obs.image_url ? <img className="k2-table-thumb" src={obs.image_url} alt="" loading="lazy" /> : <span className="k2-thumb-fallback"><Icon name="leaf" size={16} /></span>}
                      </td>
                      <td>
                        <b>{obs.disease}</b>
                        <small className="k2-table-sub">{obs.crop} · уверенность {Math.round(obs.confidence * 100)}%</small>
                      </td>
                      <td>
                        {obs.review_status === "confirmed" ? "Подтверждено" : obs.review_status === "corrected" ? `Исправлено: ${obs.corrected_crop || obs.crop} · ${obs.corrected_disease || obs.disease}` : obs.review_status === "rejected" ? "Отклонено" : obs.review_status === "deferred" ? "Отложено" : obs.review_status === "needs_survey" ? "Нужно обследование" : "Ожидает проверки"}
                        {obs.reviewer ? <small className="k2-table-sub">{obs.reviewer}{obs.reviewed_at ? ` · ${formatDate(obs.reviewed_at)}` : ""}</small> : null}
                      </td>
                      <td><EvidenceBadge evidence={obs.evidence} /></td>
                      <td>{formatDate(obs.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : null}

      {tab === "surveys" ? (
        <div className="k2-tab-body">
          <div className="k2-block-head">
            <div>
              <h2>Съёмки поля</h2>
              <p>Исходные кадры, очереди обработки и результаты анализа.</p>
            </div>
            <div className="k2-link-row">
              {projectData ? (
                <button type="button" className="k2-btn is-small" onClick={() => go("surveys", { project: projectData.id })}>
                  <Icon name="map" size={14} /> Карта и 3D
                </button>
              ) : null}
              <button
                type="button"
                className="k2-btn is-primary is-small"
                onClick={() => go("surveys", projectData ? { import: "1", project: projectData.id } : { import: "1" })}
              >
                <Icon name="upload" size={14} /> Добавить съёмку
              </button>
            </div>
          </div>
          {projectData ? (
            <SeriesFrames project={projectData} onOpenAnalysis={(id) => go("analysis", { analysis: id, project: projectData.id })} />
          ) : (
            <EmptyState icon="surveys" title="Проект съёмок не связан" text="Создайте новое поле или загрузите съёмку в отдельном проекте." />
          )}
        </div>
      ) : null}

      {tab === "economics" ? (
        <div className="k2-tab-body">
          <EconomicsPanel fieldId={field.field_id} />
        </div>
      ) : null}

      {tab === "reports" ? (
        <div className="k2-tab-body">
          <div className="k2-block-head">
            <div>
              <h2>Отчёты по полю</h2>
              <p>Документы собираются из сохранённых данных. Неподтверждённые записи не выдаются за факты.</p>
            </div>
          </div>
          <ul className="k2-report-links">
            <li>
              <div>
                <b>Отчёт по полю (PDF)</b>
                <span>Резюме · подтверждённые результаты · предположения модели отдельно · экономика · ограничения</span>
              </div>
              <a className="k2-btn is-small" href={detail.reports.field_pdf} target="_blank" rel="noreferrer">Открыть PDF</a>
              <a className="k2-btn is-ghost is-small" href={detail.reports.field_csv}>CSV</a>
            </li>
            <li>
              <div>
                <b>Экономический отчёт (PDF)</b>
                <span>Измеренные данные отдельно от допущений, план/факт, сценарии потерь</span>
              </div>
              <a className="k2-btn is-small" href={detail.reports.economics_pdf} target="_blank" rel="noreferrer">Открыть PDF</a>
              <a className="k2-btn is-ghost is-small" href={detail.reports.economics_csv}>CSV</a>
            </li>
            <li>
              <div>
                <b>Паспорт поля (старый формат)</b>
                <span>Совместимость с предыдущими версиями KARDON</span>
              </div>
              <a className="k2-btn is-ghost is-small" href={detail.reports.legacy_passport_pdf} target="_blank" rel="noreferrer">PDF</a>
            </li>
          </ul>
          <div className="k2-link-row">
            <button type="button" className="k2-btn is-ghost is-small" onClick={() => go("reports", { field: field.field_id })}>
              Все отчёты и период
            </button>
            {detail.project_id ? (
              <a className="k2-btn is-ghost is-small" href={apiUrl(`/api/intelligence/projects/${encodeURIComponent(detail.project_id)}/export.zip`)}>
                Экспорт проекта (ZIP)
              </a>
            ) : null}
          </div>
        </div>
      ) : null}

      {selectedObs ? (
        <ObservationModal
          observation={selectedObs}
          fieldName={field.name}
          isDemo={isDemo}
          onClose={() => setSelectedObs(null)}
          onChanged={reloadAndObs}
        />
      ) : null}
    </div>
  );
}

function ProjectOnlyField({
  go,
  project,
  onBack,
  onCreatePassport,
  passportModal,
}: {
  go: GoFn;
  project: Project;
  onBack: () => void;
  onCreatePassport: () => void;
  passportModal: React.ReactNode;
}) {
  const [tab, setTab] = useState("overview");
  return (
    <div className="k2-view k2-field-view">
      <button type="button" className="k2-back" onClick={onBack}>
        <Icon name="back" size={16} /> Все поля
      </button>
      <header className="k2-field-head">
        <div className="k2-field-title">
          <div className="k2-field-tags">
            <span className="k2-tag is-demo">Проект без паспорта</span>
            <span className="k2-tag">{project.series.length} {pluralRu(project.series.length, "серия", "серии", "серий")}</span>
            <span className="k2-tag">{project.stats.photos} {pluralRu(project.stats.photos, "кадр", "кадра", "кадров")}</span>
          </div>
          <h1>{project.name}</h1>
          {project.description ? <p>{project.description}</p> : null}
        </div>
        <div className="k2-page-actions">
          <button type="button" className="k2-btn is-primary" onClick={onCreatePassport}>
            <Icon name="plus" size={16} /> Создать паспорт поля
          </button>
          <button type="button" className="k2-btn" onClick={() => go("surveys", { project: project.id })}>
            <Icon name="map" size={16} /> Съёмки и карта
          </button>
        </div>
      </header>
      <p className="k2-fine">
        Культура, сезон и площадь не заданы — поэтому экономика и агрономические наблюдения для этого проекта недоступны, пока вы не создадите паспорт поля.
      </p>
      <Tabs
        ariaLabel="Разделы проекта"
        active={tab}
        onChange={setTab}
        tabs={[
          { id: "overview", label: "Обзор" },
          { id: "surveys", label: "Съёмки", count: project.series.length },
        ]}
      />
      <div className="k2-tab-body">
        {tab === "overview" ? (
          <div className="k2-overview-grid is-even">
            <section className="k2-block">
              <h2>Что уже есть</h2>
              <dl className="k2-facts is-two">
                <div><dt>Фото</dt><dd>{project.stats.photos}</dd></div>
                <div><dt>Готово</dt><dd>{project.stats.ready}</dd></div>
                <div><dt>Находок</dt><dd>{project.stats.findings}</dd></div>
                <div><dt>Ждут проверки</dt><dd>{project.stats.pending_review}</dd></div>
              </dl>
              {project.stats.pending_review > 0 ? (
                <button type="button" className="k2-btn is-small" onClick={() => go("tasks", { project: project.id })}>
                  Открыть очередь проверки
                </button>
              ) : null}
            </section>
            <section className="k2-block">
              <h2>Кадры</h2>
              <SeriesFrames project={project} compact maxPerSeries={4} onOpenAnalysis={(id) => go("analysis", { analysis: id, project: project.id })} />
            </section>
          </div>
        ) : (
          <SeriesFrames project={project} onOpenAnalysis={(id) => go("analysis", { analysis: id, project: project.id })} />
        )}
      </div>
      {passportModal}
    </div>
  );
}
