import { lazy, Suspense, useEffect, useState } from "react";
import { copyDemoProject, getDemoPreview, getProject, getProjects, type Project } from "../lib/api";
import { friendlyError, formatDate, pluralRu } from "../lib/format";
import { SeriesFrames } from "./Frames";
import { SurveyImport } from "./SurveyImport";
import {
  EmptyState,
  Icon,
  LoadingBlock,
  Notice,
  PageHeader,
  Spinner,
  Tabs,
  type GoFn,
} from "./shared";
import { getFieldCards, type FieldCard } from "./workApi";

const MapPanel = lazy(() => import("../components/MapWorkbench").then((module) => ({ default: module.MapPanel })));

const MODE_LABEL: Record<string, string> = {
  vegetation: "Растительность",
  fire: "Дым и огонь",
  objects: "Служебный режим",
};

export function Surveys({
  go,
  projectId,
  importOpen,
  initialFieldId,
}: {
  go: GoFn;
  projectId?: string;
  importOpen?: boolean;
  initialFieldId?: string;
}) {
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [cards, setCards] = useState<FieldCard[]>([]);
  const [error, setError] = useState("");
  const [importDialog, setImportDialog] = useState(Boolean(importOpen));
  const [refreshTick, setRefreshTick] = useState(0);

  const load = () => {
    setError("");
    Promise.all([getProjects(), getFieldCards().catch(() => ({ items: [] as FieldCard[] }))])
      .then(([projectData, cardData]) => {
        setProjects(projectData.items);
        setCards(cardData.items);
      })
      .catch((exc) => setError(friendlyError(exc)));
  };

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (importOpen) setImportDialog(true);
  }, [importOpen]);

  const closeImport = () => {
    setImportDialog(false);
    setRefreshTick((value) => value + 1);
    if (importOpen) go("surveys", projectId ? { project: projectId } : {});
  };

  if (projectId) {
    return (
      <>
        <ProjectSurveys go={go} projectId={projectId} cards={cards} refreshTick={refreshTick} onBack={() => go("surveys")} />
        <SurveyImport
          open={importDialog}
          onClose={closeImport}
          go={go}
          initialProjectId={projectId}
        />
      </>
    );
  }

  const realProjects = (projects || []).filter((project) => !project.is_demo);
  const demoProjects = (projects || []).filter((project) => project.is_demo);
  const fieldByProject = new Map(cards.filter((card) => card.project_id).map((card) => [card.project_id, card]));
  const totalSurveys = realProjects.reduce((sum, project) => sum + project.series_count, 0);
  const totalPhotos = realProjects.reduce((sum, project) => sum + project.stats.photos, 0);

  const openDemo = async () => {
    try {
      const project = await getDemoPreview("vegetation");
      load();
      go("surveys", { project: project.id });
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  const renderProjectRows = (list: Project[], demo = false) => (
    <div className="k2-table-wrap">
      <table className="k2-table k2-table-clickable">
        <thead>
          <tr>
            <th>Проект и съёмка</th>
            {!demo ? <th>Поле</th> : null}
            <th>Дата</th>
            <th>Режим</th>
            <th className="is-num">Кадры</th>
            <th aria-label="Открыть" />
          </tr>
        </thead>
        <tbody>
          {list.flatMap((project) =>
            (project.series || []).length === 0
              ? [
                  <tr key={`${project.id}-empty`} onClick={() => go("surveys", { project: project.id })}>
                    <td>
                      <b>{project.name}</b>
                      <small className="k2-table-sub">Съёмок пока нет</small>
                    </td>
                    {!demo ? <td>{fieldByProject.get(project.id)?.name || "Без паспорта"}</td> : null}
                    <td>—</td>
                    <td>—</td>
                    <td className="is-num">0</td>
                    <td className="is-arrow"><Icon name="forward" size={16} /></td>
                  </tr>,
                ]
              : project.series.map((series) => (
                  <tr key={series.id} onClick={() => go("surveys", { project: project.id })}>
                    <td>
                      <b>{series.name}</b>
                      <small className="k2-table-sub">{project.name}{demo ? " · демо" : ""}</small>
                    </td>
                    {!demo ? <td>{fieldByProject.get(project.id)?.name || "Без паспорта"}</td> : null}
                    <td>{formatDate(series.captured_at || series.created_at)}</td>
                    <td>{MODE_LABEL[series.mode || "vegetation"] || series.mode}</td>
                    <td className="is-num">
                      {series.ready}/{series.photos}
                      {series.waiting ? <small className="k2-table-sub">{series.waiting} в работе</small> : null}
                      {series.errors ? <small className="k2-table-sub is-warn">{series.errors} с ошибкой</small> : null}
                    </td>
                    <td className="is-arrow"><Icon name="forward" size={16} /></td>
                  </tr>
                )),
          )}
        </tbody>
      </table>
    </div>
  );

  return (
    <div className="k2-view">
      <PageHeader
        title="Съёмки"
        description={
          realProjects.length
            ? `${totalSurveys} ${pluralRu(totalSurveys, "съёмка", "съёмки", "съёмок")} · ${totalPhotos} ${pluralRu(totalPhotos, "кадр", "кадра", "кадров")} · карта, спутник и 3D-местность`
            : "Импорт снимков с проверкой файлов, локальный анализ и библиотека материалов."
        }
        actions={
          <button type="button" className="k2-btn is-primary" onClick={() => setImportDialog(true)}>
            <Icon name="upload" size={16} /> Загрузить съёмку
          </button>
        }
      />

      {error ? (
        <Notice tone="error" action={<button type="button" className="k2-btn is-small" onClick={load}>Повторить</button>}>
          {error}
        </Notice>
      ) : null}
      {!projects && !error ? <LoadingBlock label="Загружаем библиотеку съёмок…" /> : null}

      {projects ? (
        <>
          {realProjects.length === 0 ? (
            <section className="k2-first-steps">
              <h2>Съёмок пока нет</h2>
              <p className="k2-fine">
                Выберите поле, добавьте снимки или папку — KARDON проверит файлы, посчитает SHA-256, обработает кадры локально и покажет результаты.
              </p>
              <div className="k2-form-actions">
                <button type="button" className="k2-btn is-primary" onClick={() => setImportDialog(true)}>
                  <Icon name="upload" size={16} /> Загрузить первую съёмку
                </button>
                <button type="button" className="k2-btn is-ghost" onClick={() => void openDemo()}>
                  Посмотреть демо-пример
                </button>
              </div>
              <p className="k2-fine">Демо-пример явно помечен и не смешивается с вашими данными.</p>
            </section>
          ) : (
            <section className="k2-block" aria-labelledby="surveys-list-title">
              <div className="k2-block-head">
                <div>
                  <h2 id="surveys-list-title">Библиотека съёмок</h2>
                  <p>Нажмите на строку, чтобы открыть кадры, карту и 3D-материалы.</p>
                </div>
              </div>
              {renderProjectRows(realProjects)}
            </section>
          )}

          {demoProjects.length ? (
            <section className="k2-block k2-demo-block" aria-labelledby="demo-surveys-title">
              <div className="k2-block-head">
                <div>
                  <h2 id="demo-surveys-title">Демонстрационные съёмки <span className="k2-tag is-demo">Демо</span></h2>
                  <p>Примеры KARDON. Не являются данными вашего хозяйства.</p>
                </div>
              </div>
              {renderProjectRows(demoProjects, true)}
            </section>
          ) : null}
        </>
      ) : null}

      <SurveyImport
        open={importDialog}
        onClose={closeImport}
        go={go}
        initialFieldId={initialFieldId}
      />
    </div>
  );
}

function ProjectSurveys({
  go,
  projectId,
  cards,
  refreshTick,
  onBack,
}: {
  go: GoFn;
  projectId: string;
  cards: FieldCard[];
  refreshTick: number;
  onBack: () => void;
}) {
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("frames");
  const [copyBusy, setCopyBusy] = useState(false);

  const load = async () => {
    setError("");
    try {
      setProject(await getProject(projectId));
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  useEffect(() => {
    setTab("frames");
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, refreshTick]);

  const linked = cards.find((card) => card.project_id === projectId);
  const makeCopy = async () => {
    if (!project) return;
    setCopyBusy(true);
    try {
      const key = `kardon-demo-${new Date().toISOString().slice(0, 10)}`;
      const kind = project.name.toLowerCase().includes("растительн") ? "vegetation" : "objects";
      const copy = await copyDemoProject(key, kind);
      go("surveys", { project: copy.id });
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setCopyBusy(false);
    }
  };

  if (error) {
    return (
      <div className="k2-view">
        <button type="button" className="k2-back" onClick={onBack}><Icon name="back" size={16} /> Все съёмки</button>
        <Notice tone="error" action={<button type="button" className="k2-btn is-small" onClick={() => void load()}>Повторить</button>}>{error}</Notice>
      </div>
    );
  }
  if (!project) {
    return (
      <div className="k2-view">
        <button type="button" className="k2-back" onClick={onBack}><Icon name="back" size={16} /> Все съёмки</button>
        <LoadingBlock label="Открываем съёмку…" />
      </div>
    );
  }
  return (
    <div className="k2-view">
      <button type="button" className="k2-back" onClick={onBack}><Icon name="back" size={16} /> Все съёмки</button>
      <header className="k2-field-head">
        <div className="k2-field-title">
          <div className="k2-field-tags">
            {project.is_demo ? <span className="k2-tag is-demo">Демонстрационные данные</span> : null}
            {project.is_copy ? <span className="k2-tag">Рабочая копия примера</span> : null}
            <span className="k2-tag">{project.series.length} {pluralRu(project.series.length, "серия", "серии", "серий")}</span>
            <span className="k2-tag">{project.stats.photos} кадров</span>
          </div>
          <h1>{project.name}</h1>
          {project.description ? <p>{project.description}</p> : null}
        </div>
        <div className="k2-page-actions">
          {linked?.field_id ? (
            <button type="button" className="k2-btn" onClick={() => go("fields", { field: linked.field_id })}>
              <Icon name="fields" size={16} /> Карточка поля
            </button>
          ) : !project.is_demo ? (
            <button type="button" className="k2-btn" onClick={() => go("fields", { project: project.id })}>
              <Icon name="fields" size={16} /> Открыть как поле
            </button>
          ) : null}
          {!project.is_demo ? (
            <button type="button" className="k2-btn is-primary" onClick={() => go("surveys", { project: project.id, import: "1" })}>
              <Icon name="upload" size={16} /> Добавить съёмку
            </button>
          ) : null}
        </div>
      </header>

      {project.is_demo ? (
        <Notice
          tone="info"
          action={
            <button type="button" className="k2-btn is-small" disabled={copyBusy} onClick={() => void makeCopy()}>
              {copyBusy ? <Spinner label="Копируем…" /> : "Создать рабочую копию"}
            </button>
          }
        >
          Это демонстрационный проект KARDON. Чтобы менять решения по находкам, создайте рабочую копию — оригинал останется нетронутым.
        </Notice>
      ) : null}

      <div className="k2-field-summary">
        <dl className="k2-inline-stats">
          <div><dt>Кадров</dt><dd>{project.stats.photos}</dd></div>
          <div><dt>Готово</dt><dd>{project.stats.ready}</dd></div>
          <div><dt>В работе</dt><dd>{project.stats.waiting}</dd></div>
          <div><dt>Ждут проверки</dt><dd className={project.stats.pending_review ? "is-warn" : ""}>{project.stats.pending_review}</dd></div>
        </dl>
        {project.stats.pending_review > 0 && !project.is_demo ? (
          <button type="button" className="k2-btn is-small" onClick={() => go("tasks", { project: project.id })}>
            Открыть очередь проверки
          </button>
        ) : null}
      </div>

      <Tabs
        ariaLabel="Материалы съёмки"
        active={tab}
        onChange={setTab}
        tabs={[
          { id: "frames", label: "Кадры и анализ", count: project.stats.photos },
          { id: "map", label: "Карта, спутник и 3D" },
        ]}
      />

      <div className="k2-tab-body">
        {tab === "frames" ? (
          project.stats.photos === 0 ? (
            <EmptyState
              icon="surveys"
              title="В проекте пока нет кадров"
              text="Добавьте снимки в новую съёмку — обработка начнётся сразу после загрузки."
              action={<button type="button" className="k2-btn is-primary" onClick={() => go("surveys", { project: project.id, import: "1" })}>Загрузить съёмку</button>}
            />
          ) : (
            <SeriesFrames project={project} onOpenAnalysis={(id) => go("analysis", { analysis: id, project: project.id })} />
          )
        ) : (
          <Suspense fallback={<LoadingBlock label="Загружаем карту и 3D-просмотрщик…" />}>
            <MapPanel project={project} onRefresh={load} />
          </Suspense>
        )}
      </div>
    </div>
  );
}
