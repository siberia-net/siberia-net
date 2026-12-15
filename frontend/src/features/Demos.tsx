import { useEffect, useRef, useState, type ReactNode } from "react";
import { getFieldCards, type FieldCard } from "./workApi";
import { setApiProfile } from "../lib/api";
import { friendlyError, formatDate } from "../lib/format";
import { EconomicsPanel } from "./EconomicsPanel";
import { Overview } from "./Overview";
import { Fields } from "./Fields";
import { Surveys } from "./Surveys";
import { Analysis } from "./Analysis";
import { Tasks } from "./Tasks";
import { BioLab } from "./BioLab";
import { Reports } from "./Reports";
import { Plan } from "./Plan";
import { Documents } from "./Documents";
import { TerrainPanel } from "../components/TerrainPanel";
import { EvidenceStage, FireStage, ObjectsStage, PlantsStage, SatelliteStage, VegetationStage } from "./DemoStages";
import {
  deleteDemo,
  demoMaterialUrl,
  getDemoCatalog,
  getDemoStatus,
  notifyDemoVisibility,
  prepareDemo,
  resetDemo,
  setDemoVisibility,
  type DemoCatalog,
  type DemoMaterial,
  type DemoScenario,
  type DemoSummary,
  type DemoStatus,
} from "../lib/demoApi";
import { EmptyState, Icon, LoadingBlock, Notice, PageHeader, Spinner, type GoFn, type IconName } from "./shared";

type DemosProps = {
  go: GoFn;
  demo?: string;
  presentation?: string;
  step?: string;
  material?: string;
};

const CATEGORY_ORDER = ["Агрохозяйство", "Компьютерное зрение", "Экология", "Агрономия", "Данные", "3D", "Наука", "Документы"];

function DemoProfileBoundary({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setApiProfile("demo");
    setReady(true);
    return () => setApiProfile("real");
  }, []);
  if (!ready) return <LoadingBlock label="Открываем изолированный демонстрационный профиль…" />;
  return <>{children}</>;
}

const WORKSPACE_SECTION_IDS = new Set(["overview", "fields", "surveys", "analysis", "tasks", "biolab", "reports", "plan"]);

function DemoWorkspace({ summary, initialTab, onDemos }: { summary: DemoSummary; initialTab?: string; onDemos?: () => void }) {
  const [tab, setTab] = useState(initialTab || "overview");
  const [field, setField] = useState("");
  const [project, setProject] = useState("");
  const [analysis, setAnalysis] = useState("");
  const [item, setItem] = useState("");
  const [study, setStudy] = useState(summary.biolab?.study_id || "");
  const [subtab, setSubtab] = useState("");

  useEffect(() => {
    setTab(initialTab || "overview");
  }, [initialTab]);

  const localGo = (section: string, params: Record<string, string | undefined> = {}) => {
    if (params.field !== undefined) setField(params.field || "");
    if (params.project !== undefined) setProject(params.project || "");
    if (params.analysis !== undefined) setAnalysis(params.analysis || "");
    if (params.item !== undefined) setItem(params.item || "");
    if (params.study !== undefined) setStudy(params.study || "");
    if (params.tab !== undefined) setSubtab(params.tab || "");
    if (section === "fields" && params.field === undefined && params.project === undefined) {
      setField("");
      setProject("");
    }
    if (section === "demos") {
      onDemos?.();
      return;
    }
    if (WORKSPACE_SECTION_IDS.has(section)) {
      setTab(section);
      setSubtab("");
    } else if (section === "settings") {
      setTab("overview");
    }
  };

  return (
    <DemoProfileBoundary>
      <div className="demo-workspace">
        {tab === "overview" ? <Overview go={localGo} /> : null}
        {tab === "fields" ? <Fields go={localGo} fieldId={field} projectId={project} openNew={false} /> : null}
        {tab === "surveys" ? <Surveys go={localGo} projectId={project} importOpen={false} initialFieldId={field} /> : null}
        {tab === "analysis" ? <Analysis go={localGo} analysisId={analysis} fieldId={field} projectId={project} initialTab={subtab} /> : null}
        {tab === "tasks" ? <Tasks go={localGo} initialItemId={item} projectId={project} initialFieldId={field} initialTab={subtab} /> : null}
        {tab === "biolab" ? <BioLab go={localGo} studyId={study || summary.biolab?.study_id} /> : null}
        {tab === "reports" ? <Reports go={localGo} fieldId={field} projectId={project} analysisId={analysis} initialTab={subtab} /> : null}
        {tab === "plan" ? <Plan go={localGo} initialTab={subtab} /> : null}
      </div>
    </DemoProfileBoundary>
  );
}

function EconomicsDemo({ summary }: { summary: DemoSummary }) {
  const [fields, setFields] = useState<FieldCard[] | null>(null);
  const [fieldId, setFieldId] = useState(summary.fields?.[1]?.field_id || summary.fields?.[0]?.field_id || "");
  const [error, setError] = useState("");
  useEffect(() => {
    getFieldCards()
      .then((data) => {
        const cards = data.items.filter((card) => card.kind === "field");
        setFields(cards);
        if (!cards.some((card) => card.field_id === fieldId)) setFieldId(cards[0]?.field_id || "");
      })
      .catch((exc) => setError(friendlyError(exc)));
  }, [fieldId]);
  return (
    <DemoProfileBoundary>
      <div className="demo-view">
        <PageHeader
          meta="Учебные допущения · изолированный демо-профиль"
          title="Экономика обследований"
          description="Водопад стоимости, план/факт, структура затрат, сценарии потенциальных потерь, сравнение полей, тепловая карта и 3D-поверхность чувствительности. Всё считается реальным ядром экономики KARDON по учебным допущениям."
          actions={
            fields && fields.length > 0 ? (
              <label className="k2-field demo-inline-select">
                <span>Поле</span>
                <select value={fieldId} onChange={(event) => setFieldId(event.target.value)}>
                  {fields.map((card) => (
                    <option key={card.field_id} value={card.field_id}>{card.name} · {card.crop} · {card.area_ha} га</option>
                  ))}
                </select>
              </label>
            ) : null
          }
        />
        {error ? <Notice tone="error">{error}</Notice> : null}
        <Notice tone="warn">
          Значения — учебные допущения, а не бухгалтерский факт и не гарантия окупаемости. Изменение параметров
          пересчитывает экономику и обновляет графики; сценарии потерь показывают порядок величины.
        </Notice>
        {fieldId ? <EconomicsPanel fieldId={fieldId} /> : <LoadingBlock label="Загружаем поля демо-профиля…" />}
      </div>
    </DemoProfileBoundary>
  );
}

function TerrainDemo({ summary, scenario, catalog }: { summary: DemoSummary; scenario: DemoScenario; catalog: DemoCatalog }) {
  const material = catalog.materials.find((item) => item.id === "terrain_surface");
  return (
    <DemoProfileBoundary>
      <div className="demo-view">
        <PageHeader
          meta="Учебная синтетическая поверхность · PLY · изолированный демо-профиль"
          title="LiDAR и 3D-просмотр"
          description="В библиотеку проекта уже импортирована учебная поверхность поля с рядками культур. Вращайте, масштабируйте и переключайте раскраску облака точек; поддерживаются LAS, LAZ, PLY, OBJ, GLB и GLTF."
        />
        <Notice tone="info">
          {material?.description || "Синтетическое облако точек для демонстрации 3D-просмотра; не LiDAR-съёмка."}
          {summary.terrain?.points ? ` Точек: ${summary.terrain.points.toLocaleString("ru-RU")}.` : ""}
          {" "}Сценарий: {scenario.title}.
        </Notice>
        <TerrainPanel />
      </div>
    </DemoProfileBoundary>
  );
}

function DocumentsDemo({ summary }: { summary: DemoSummary }) {
  return (
    <DemoProfileBoundary>
      <div className="demo-view">
        <PageHeader
          meta="Учебные документы · без реальных персональных данных"
          title="OCR и документы"
          description="Шесть учебных PDF и два скана уже распознаны реальным OCR RapidOCR/PP-OCRv5 Cyrillic. Откройте документ, проверьте извлечённые реквизиты, выполните полнотекстовый поиск и сформируйте отчёт без Ollama и интернета."
        />
        <Notice tone="info">
          Подготовлено документов: {summary.documents?.length || 0}. Все документы синтетические, помечены как
          учебные и не содержат персональных данных.
        </Notice>
        <Documents />
      </div>
    </DemoProfileBoundary>
  );
}

function BioLabDemo({ summary, scenario }: { summary: DemoSummary; scenario: DemoScenario }) {
  const studyId = summary.biolab?.study_id || "";
  const localGo: GoFn = () => undefined;
  return (
    <DemoProfileBoundary>
      <div className="demo-view">
        <PageHeader
          meta="Учебный научный эксперимент · GroMo25 (CC BY 4.0)"
          title="BioLab: рост пшеницы и редиса"
          description="Две группы, по три независимых растения, дни 1/10/20. Реальные измерения морфометрии, масок, ExG, доверительные интервалы, Welch t-test, Манна — Уитни, поправка Холма, g Хеджеса, корреляции и PCA 2D/3D."
          actions={<a className="k2-btn is-small" href="#demo-biolab-study">К исследованию</a>}
        />
        <Notice tone="warn">
          Наблюдательное учебное сравнение двух культур, не доказательство эффективности препарата. Фон
          фотографий отделён цветовой маской для морфометрии; калибровка px/см не задана — площади в px².
          {scenario.capabilities.length ? ` Доступно: ${scenario.capabilities.join(", ")}.` : ""}
        </Notice>
        <div id="demo-biolab-study">
          {studyId ? <BioLab go={localGo} studyId={studyId} /> : <LoadingBlock label="Открываем учебное исследование…" />}
        </div>
      </div>
    </DemoProfileBoundary>
  );
}

function previewMaterial(catalog: DemoCatalog, scenario: DemoScenario): DemoMaterial | null {
  const preferred: Record<string, string> = {
    farm: "plant_field_tomato_early_blight",
    objects: "objects_porlamar_street",
    fire: "fire_lick_night",
    plants: "plant_field_tomato_early_blight",
    satellite: "sat_kansas_crops",
    vegetation: "veg_wheat_armenia",
    terrain: "terrain_surface",
    biolab: "biolab_radish_p1_d20",
    economics: "sat_taiwan_mosaic",
    ocr: "doc_scan_akt_jpg",
    evidence: "plant_field_tomato_bacterial_wrong",
    ops: "objects_combine_lexion",
    reports: "plant_field_corn_rust",
  };
  const id = preferred[scenario.id] || scenario.materials[0]?.id;
  return catalog.materials.find((item) => item.id === id) || null;
}

function scenarioPreviewMedia(catalog: DemoCatalog, scenario: DemoScenario): ReactNode {
  const material = previewMaterial(catalog, scenario);
  if (scenario.id === "terrain") {
    return (
      <div className="demo-preview-placeholder">
        <span className="demo-preview-glyph">3D</span>
        <b>PLY · 37 400 точек</b>
        <small>Учебная поверхность поля с рядками культур</small>
      </div>
    );
  }
  if (material && material.category !== "documents" && material.path.match(/\.(jpg|jpeg|png|webp)$/i)) {
    return <img src={demoMaterialUrl(material.id)} alt="" loading="lazy" />;
  }
  if (material) {
    return <img src={demoMaterialUrl(material.id)} alt="" loading="lazy" />;
  }
  return <div className="demo-preview-placeholder"><span className="demo-preview-glyph">K</span><b>KARDON</b></div>;
}

/* -------------------------------------------------------------- lifecycle */

function PreparationScreen({
  status,
  onRetry,
}: {
  status: DemoStatus;
  onRetry: () => void;
}) {
  if (status.phase === "error") {
    return (
      <div className="demo-prep">
        <PageHeader title="Демонстрации" description="Подготовка встроенного демонстрационного профиля." />
        <Notice tone="error" action={<button type="button" className="k2-btn is-small" onClick={onRetry}>Повторить подготовку</button>}>
          Не удалось подготовить демонстрации: {status.error || "неизвестная ошибка"}
        </Notice>
        <p className="demo-note">Исходный демонстрационный пакет не изменён; можно повторить подготовку или удалить демо-данные в настройках.</p>
      </div>
    );
  }
  return (
    <div className="demo-prep" role="status" aria-live="polite">
      <PageHeader
        meta="Первый запуск демонстраций"
        title="Готовим демонстрационный профиль"
        description="KARDON автоматически разворачивает встроенный пакет в изолированном каталоге и выполняет реальную обработку материалов. Это разовая подготовка; ваши поля и проекты не затрагиваются."
      />
      <div className="demo-progress">
        <div className="demo-progress-head">
          <b>{status.message || "Подготовка…"}</b>
          <span className="mono">{Math.max(1, Math.min(100, status.progress))}%</span>
        </div>
        <div className="demo-progress-bar"><span style={{ width: `${Math.max(2, Math.min(100, status.progress))}%` }} /></div>
        <ul className="demo-progress-steps">
          <li className={status.progress > 10 ? "is-done" : ""}>Диагностика растений и очередь проверки</li>
          <li className={status.progress > 34 ? "is-done" : ""}>Учебные съёмки, спутниковые снимки и 3D</li>
          <li className={status.progress > 58 ? "is-done" : ""}>BioLab: 18 измерений и статистика</li>
          <li className={status.progress > 68 ? "is-done" : ""}>Экономика, техника, задачи и OCR</li>
          <li className={status.progress > 86 ? "is-done" : ""}>Отчёт и проверка комплекта</li>
        </ul>
      </div>
    </div>
  );
}

/* --------------------------------------------------------------- gallery */

function Gallery({
  catalog,
  status,
  onOpenScenario,
  onStartPresentation,
  onReset,
  onDelete,
  onHide,
  onOpenSettings,
  busy,
}: {
  catalog: DemoCatalog;
  status: DemoStatus;
  onOpenScenario: (id: string) => void;
  onStartPresentation: (id: string) => void;
  onReset: () => void;
  onDelete: () => void;
  onHide: () => void;
  onOpenSettings: () => void;
  busy: string;
}) {
  const scenarios = catalog.scenarios;
  const featured = scenarios.find((item) => item.featured) || scenarios[0];
  const others = scenarios.filter((item) => item.id !== featured.id);
  const [activeId, setActiveId] = useState(() => others[0]?.id || "");
  const active = others.find((item) => item.id === activeId) || others[0];
  const [category, setCategory] = useState("all");
  const filtered = category === "all" ? others : others.filter((item) => item.category === category);
  const categories = ["all", ...CATEGORY_ORDER.filter((cat) => others.some((item) => item.category === cat))];
  const summary = status.summary || {};
  const counts = summary.counts || {};
  const featuredMaterials = ["plant_field_tomato_early_blight", "plant_field_corn_rust", "fire_lick_night", "sat_kansas_crops"]
    .map((id) => catalog.materials.find((item) => item.id === id))
    .filter((item): item is DemoMaterial => Boolean(item));

  return (
    <div className="demo-gallery">
      <div className="demo-gallery-head">
        <div>
          <span className="demo-eyebrow mono">KARDON Demo Experience · {catalog.scenarios.length} сценариев · офлайн</span>
          <h1>Демонстрации</h1>
          <p>
            Готовые учебные материалы уже внутри KARDON: фотографии, документы, спутниковые снимки, 3D-поверхность
            и научный эксперимент. Ничего не нужно искать и скачивать — откройте любой сценарий и нажмите
            «Запустить анализ».
          </p>
        </div>
        <div className="demo-gallery-actions">
          <button type="button" className="k2-btn is-small" onClick={onOpenSettings}>Управление в настройках</button>
          <button type="button" className="k2-btn is-ghost is-small" disabled={busy !== ""} onClick={onHide}>Скрыть раздел</button>
        </div>
      </div>

      <section className="demo-feature" aria-labelledby="demo-feature-title">
        <div className="demo-feature-copy">
          <span className="demo-eyebrow mono">Главный демонстрационный проект</span>
          <h2 id="demo-feature-title">{featured.title}</h2>
          <p>{featured.description}</p>
          <div className="demo-feature-stats">
            <div><b>{counts.fields ?? summary.fields?.length ?? 4}</b><span>поля с паспортами</span></div>
            <div><b>{counts.observations ?? 9}</b><span>наблюдений диагностики</span></div>
            <div><b>{counts.biolab_observations ?? 18}</b><span>измерений BioLab</span></div>
            <div><b>{counts.documents ?? 8}</b><span>документов с OCR</span></div>
          </div>
          <div className="demo-feature-actions">
            <button type="button" className="k2-btn is-primary" onClick={() => onOpenScenario(featured.id)}>
              Открыть учебное хозяйство
            </button>
            <button type="button" className="k2-btn" onClick={() => onOpenScenario("plants")}>Диагностика растений</button>
          </div>
          <p className="demo-note">
            Данные изолированы в отдельном каталоге и БД, помечены как учебные и не смешиваются с реальными полями,
            проектами и отчётами.
          </p>
        </div>
        <div className="demo-feature-mosaic" aria-hidden="true">
          {featuredMaterials.slice(0, 4).map((item, index) => (
            <img key={item.id} src={demoMaterialUrl(item.id)} alt="" loading={index === 0 ? "eager" : "lazy"} className={`is-${index + 1}`} />
          ))}
          <span className="demo-feature-stamp">УЧЕБНЫЕ ДАННЫЕ</span>
        </div>
      </section>

      <section className="demo-routes" aria-labelledby="demo-routes-title">
        <div className="demo-section-head">
          <h2 id="demo-routes-title">Режим конкурсной демонстрации</h2>
          <p>Последовательность настоящих интерактивных модулей, а не слайды. Переходы свободные, необратимые действия не запускаются автоматически.</p>
        </div>
        <div className="demo-routes-grid">
          {catalog.presentations.map((pres) => (
            <button key={pres.id} type="button" className="demo-route-card" onClick={() => onStartPresentation(pres.id)}>
              <span className="demo-route-top">
                <span className="demo-eyebrow mono">≈ {pres.minutes} мин · {pres.steps.length} этапов</span>
                <Icon name="forward" size={18} />
              </span>
              <b>{pres.title}</b>
              <p>{pres.description}</p>
              <span className="demo-route-steps">
                {pres.steps.slice(0, 4).map((item) => item.title).join(" · ")}
                {pres.steps.length > 4 ? " …" : ""}
              </span>
            </button>
          ))}
        </div>
      </section>

      <section className="demo-catalog" aria-labelledby="demo-catalog-title">
        <div className="demo-section-head">
          <h2 id="demo-catalog-title">Все возможности</h2>
          <p>Каждый сценарий использует установленные модели KARDON и реальное вычислительное ядро; сложные случаи и ограничения показаны честно.</p>
        </div>
        <div className="demo-catalog-filters" role="tablist" aria-label="Категории демонстраций">
          {categories.map((item) => (
            <button
              key={item}
              type="button"
              role="tab"
              aria-selected={category === item}
              className={category === item ? "is-active" : ""}
              onClick={() => {
                setCategory(item);
                const next = item === "all" ? others[0] : others.find((scenario) => scenario.category === item);
                if (next) setActiveId(next.id);
              }}
            >
              {item === "all" ? "Все" : item}
            </button>
          ))}
        </div>
        <div className="demo-catalog-layout">
          <div className="demo-catalog-list" role="listbox" aria-label="Сценарии демонстрации">
            {filtered.map((scenario) => (
              <button
                key={scenario.id}
                type="button"
                role="option"
                aria-selected={scenario.id === active?.id}
                className={`demo-catalog-row${scenario.id === active?.id ? " is-active" : ""}`}
                onClick={() => setActiveId(scenario.id)}
              >
                <span className="demo-catalog-index mono">{String(scenarios.findIndex((item) => item.id === scenario.id)).padStart(2, "0")}</span>
                <span className="demo-catalog-copy">
                  <b>{scenario.title}</b>
                  <small>{scenario.tagline}</small>
                </span>
                <span className="demo-catalog-category mono">{scenario.category}</span>
              </button>
            ))}
          </div>
          {active ? (
            <article className="demo-showcase" aria-live="polite">
              <div className="demo-showcase-media">
                {scenarioPreviewMedia(catalog, active)}
                <span className="demo-showcase-category">{active.category}</span>
              </div>
              <div className="demo-showcase-body">
                <span className="demo-eyebrow mono">{active.materials.length ? `${active.materials.length} материалов · ` : ""}{active.offline ? "работает офлайн" : "нужен интернет"}</span>
                <h3>{active.title}</h3>
                <p className="demo-showcase-tagline">{active.tagline}</p>
                <p>{active.description}</p>
                {active.models.length ? (
                  <div className="demo-model-chips">
                    {active.models.map((model) => <span key={model} className="mono">{model}</span>)}
                  </div>
                ) : null}
                <div className="demo-capabilities">
                  {active.capabilities.map((item) => <span key={item}>{item}</span>)}
                </div>
                {active.materials.length ? (
                  <div className="demo-mini-strip">
                    {active.materials.slice(0, 6).map((ref) => {
                      const material = catalog.materials.find((item) => item.id === ref.id);
                      return material ? <img key={ref.id} src={demoMaterialUrl(ref.id)} alt="" loading="lazy" /> : null;
                    })}
                  </div>
                ) : null}
                <div className="demo-showcase-actions">
                  <button type="button" className="k2-btn is-primary" onClick={() => onOpenScenario(active.id)}>
                    Открыть демонстрацию
                  </button>
                  <button type="button" className="k2-btn is-ghost" onClick={() => onOpenScenario("farm")}>Учебное хозяйство</button>
                </div>
              </div>
            </article>
          ) : null}
        </div>
      </section>

      <section className="demo-manage" aria-labelledby="demo-manage-title">
        <div>
          <h2 id="demo-manage-title">Демонстрационные данные</h2>
          <p>
            Профиль: <b>{summary.profile?.name ? String(summary.profile.name) : "Учебное хозяйство KARDON"}</b>. Подготовлен {summary.prepared_at ? formatDate(String(summary.prepared_at)) : "—"} ·
            {" "}{status.profile_bytes ? `${(status.profile_bytes / 1048576).toFixed(1)} МБ` : "—"} на диске · пакет {status.pack.materials} материалов ({Math.round((status.pack.bytes || 0) / 1024 / 1024 * 10) / 10} МБ) в поставке.
          </p>
        </div>
        <div className="demo-manage-actions">
          <button type="button" className="k2-btn is-small" disabled={busy !== ""} onClick={onReset}>
            {busy === "reset" ? <Spinner label="Сброс…" /> : "Сбросить и восстановить"}
          </button>
          <button type="button" className="k2-btn is-ghost is-small" disabled={busy !== ""} onClick={onDelete}>
            {busy === "delete" ? <Spinner label="Удаление…" /> : "Удалить демо-данные"}
          </button>
          <button type="button" className="k2-btn is-ghost is-small" onClick={onOpenSettings}>Скрыть или включить снова — в настройках</button>
        </div>
      </section>
    </div>
  );
}

/* ------------------------------------------------------------- presentation */

function PresentationRunner({
  catalog,
  summary,
  presentationId,
  stepIndex,
  onStep,
  onExit,
  onMaterial,
}: {
  catalog: DemoCatalog;
  summary: DemoSummary;
  presentationId: string;
  stepIndex: number;
  onStep: (index: number) => void;
  onExit: () => void;
  onMaterial?: string;
}) {
  const presentation = catalog.presentations.find((item) => item.id === presentationId);
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const timer = window.setInterval(() => setElapsed((value) => value + 1), 1000);
    return () => window.clearInterval(timer);
  }, [presentationId]);
  useEffect(() => setElapsed(0), [presentationId]);
  if (!presentation) return <Notice tone="warn">Маршрут демонстрации не найден.</Notice>;
  const index = Math.max(0, Math.min(presentation.steps.length - 1, stepIndex));
  const step = presentation.steps[index];
  const scenario = catalog.scenarios.find((item) => item.id === step.scenario);
  if (!scenario) return <Notice tone="warn">Сценарий не найден.</Notice>;
  const minutes = Math.floor(elapsed / 60);
  const seconds = elapsed % 60;

  return (
    <div className="demo-presentation">
      <header className="demo-presentation-head">
        <div>
          <span className="demo-eyebrow mono">Режим конкурсной демонстрации · {presentation.title} · ≈ {presentation.minutes} мин</span>
          <h1>{presentation.title}</h1>
          <p>{presentation.description}</p>
        </div>
        <div className="demo-presentation-controls">
          <span className="demo-presentation-timer mono" aria-label="Время демонстрации">{String(minutes).padStart(2, "0")}:{String(seconds).padStart(2, "0")}</span>
          <button type="button" className="k2-btn is-small" onClick={onExit}>Выйти из режима</button>
        </div>
      </header>
      <nav className="demo-presentation-steps" aria-label="Этапы демонстрации">
        {presentation.steps.map((item, itemIndex) => (
          <button
            key={`${item.scenario}-${itemIndex}`}
            type="button"
            className={itemIndex === index ? "is-active" : itemIndex < index ? "is-done" : ""}
            aria-current={itemIndex === index ? "step" : undefined}
            onClick={() => onStep(itemIndex)}
          >
            <span className="mono">{String(itemIndex + 1).padStart(2, "0")}</span>
            <b>{item.title}</b>
          </button>
        ))}
      </nav>
      <div className="demo-presentation-bar">
        <div>
          <span className="demo-eyebrow mono">Этап {index + 1} из {presentation.steps.length} · {scenario.title}</span>
          <b>{step.title}</b>
          <p>{step.hint}</p>
        </div>
        <div className="demo-presentation-nav">
          <button type="button" className="k2-btn is-small" disabled={index === 0} onClick={() => onStep(index - 1)}>← Назад</button>
          <button type="button" className="k2-btn is-primary is-small" disabled={index >= presentation.steps.length - 1} onClick={() => onStep(index + 1)}>Далее →</button>
        </div>
      </div>
      <div className="demo-presentation-stage">
        <ScenarioView
          key={`${presentation.id}-${index}-${step.scenario}`}
          scenario={scenario}
          catalog={catalog}
          summary={summary}
          initialMaterial={step.material || onMaterial}
          initialTab={step.tab === "biolab" ? "create" : step.tab}
        />
      </div>
    </div>
  );
}

/* ----------------------------------------------------------- scenario view */

function ScenarioView({
  scenario,
  catalog,
  summary,
  initialMaterial,
  initialTab,
}: {
  scenario: DemoScenario;
  catalog: DemoCatalog;
  summary: DemoSummary;
  initialMaterial?: string;
  initialTab?: string;
}) {
  const stageProps = { scenario, catalog, summary, initialMaterial };
  if (scenario.id === "objects") return <ObjectsStage {...stageProps} />;
  if (scenario.id === "fire") return <FireStage {...stageProps} />;
  if (scenario.id === "plants") return <PlantsStage {...stageProps} />;
  if (scenario.id === "satellite") return <SatelliteStage {...stageProps} />;
  if (scenario.id === "vegetation") return <VegetationStage {...stageProps} />;
  if (scenario.id === "evidence") return <EvidenceStage {...stageProps} />;
  if (scenario.id === "economics") return <EconomicsDemo summary={summary} />;
  if (scenario.id === "terrain") return <TerrainDemo summary={summary} scenario={scenario} catalog={catalog} />;
  if (scenario.id === "ocr") return <DocumentsDemo summary={summary} />;
  if (scenario.id === "biolab") return <BioLabDemo summary={summary} scenario={scenario} />;
  const tab = initialTab || scenario.workspace || "overview";
  return <DemoWorkspace summary={summary} initialTab={tab === "field-economics" ? "fields" : tab} />;
}

const WORKSPACE_TABS: Array<{ id: string; label: string; icon: IconName }> = [
  { id: "overview", label: "Обзор", icon: "overview" },
  { id: "fields", label: "Поля", icon: "fields" },
  { id: "surveys", label: "Съёмки", icon: "surveys" },
  { id: "analysis", label: "Анализ", icon: "analysis" },
  { id: "tasks", label: "Задачи", icon: "tasks" },
  { id: "biolab", label: "BioLab", icon: "biolab" },
  { id: "reports", label: "Отчёты", icon: "reports" },
  { id: "plan", label: "План работ", icon: "map" },
];

/* -------------------------------------------------------------------- page */

export function Demos({ go, demo, presentation, step, material }: DemosProps) {
  const [catalog, setCatalog] = useState<DemoCatalog | null>(null);
  const [status, setStatus] = useState<DemoStatus | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [workspaceTab, setWorkspaceTab] = useState("overview");
  const prepareRequested = useRef(false);

  const refresh = async () => {
    try {
      const [nextCatalog, nextStatus] = await Promise.all([getDemoCatalog(), getDemoStatus()]);
      setCatalog(nextCatalog);
      setStatus(nextStatus);
      setError("");
      return nextStatus;
    } catch (exc) {
      setError(friendlyError(exc));
      return null;
    }
  };

  useEffect(() => {
    void refresh();
  }, []);

  useEffect(() => {
    if (!status) return;
    if (!status.visible) return;
    if (status.prepared) return;
    if (status.phase === "error") return;
    if (status.phase === "preparing" && prepareRequested.current) return;
    prepareRequested.current = true;
    prepareDemo().then((next) => setStatus(next)).catch((exc) => setError(friendlyError(exc)));
  }, [status]);

  useEffect(() => {
    if (!status || status.prepared || status.phase === "error") return;
    const timer = window.setInterval(() => {
      getDemoStatus().then((next) => {
        setStatus(next);
        if (next.prepared) void refresh();
      }).catch(() => undefined);
    }, 900);
    return () => window.clearInterval(timer);
  }, [status]);

  useEffect(() => {
    setWorkspaceTab("overview");
  }, [demo, presentation]);

  useEffect(() => {
    if (status?.prepared && busy !== "") setBusy("");
  }, [status?.prepared, busy]);

  if (error && !catalog && !status) {
    return (
      <div className="k2-view">
        <PageHeader title="Демонстрации" description="Встроенная демонстрационная среда KARDON." />
        <Notice tone="error" action={<button type="button" className="k2-btn is-small" onClick={() => void refresh()}>Повторить</button>}>
          {error}
        </Notice>
      </div>
    );
  }
  if (!catalog && !status) {
    return <div className="k2-view"><LoadingBlock label="Открываем демонстрации…" /></div>;
  }
  if (!status) {
    return <div className="k2-view"><LoadingBlock label="Проверяем демонстрационный профиль…" /></div>;
  }

  if (!status.visible) {
    return (
      <div className="k2-view">
        <PageHeader title="Демонстрации" description="Раздел скрыт в настройках." />
        <EmptyState
          icon="info"
          title="Демонстрационный раздел скрыт"
          text="Демонстрационные данные изолированы и не влияют на ваши поля и проекты. Раздел можно включить снова в настройках."
          action={<button type="button" className="k2-btn is-primary is-small" onClick={() => go("settings", { tab: "demos" })}>Открыть настройки → Демонстрации</button>}
        />
      </div>
    );
  }

  if (!status.prepared) {
    return (
      <div className="k2-view">
        <PreparationScreen status={status} onRetry={() => { prepareRequested.current = true; setBusy("prepare"); resetDemo().then(setStatus).catch((exc) => setError(friendlyError(exc))).finally(() => setBusy("")); }} />
      </div>
    );
  }

  if (!catalog) {
    return <div className="k2-view"><LoadingBlock label="Читаем каталог демонстраций…" /></div>;
  }
  const summary = status.summary || {};
  const refreshAll = async () => { await refresh(); notifyDemoVisibility(); };

  const hide = async () => {
    setBusy("hide");
    try {
      await setDemoVisibility(false);
      await refreshAll();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  const reset = async () => {
    if (!window.confirm("Сбросить демонстрацию и восстановить исходные учебные данные из встроенного пакета? Реальные поля, проекты, отчёты и настройки не затрагиваются.")) return;
    setBusy("reset");
    prepareRequested.current = true;
    try {
      const next = await resetDemo();
      setStatus(next);
      void refresh();
    } catch (exc) {
      setError(friendlyError(exc));
      setBusy("");
    }
  };

  const remove = async () => {
    if (!window.confirm("Удалить все демонстрационные данные с диска? Реальные поля, проекты, исследования, модели, отчёты и настройки не будут затронуты. Демонстрации можно будет подготовить заново.")) return;
    setBusy("delete");
    try {
      await deleteDemo();
      prepareRequested.current = false;
      await refreshAll();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  const openScenario = (id: string) => {
    setWorkspaceTab("overview");
    go("demos", { demo: id });
  };
  const closeScenario = () => go("demos", {});
  const startPresentation = (id: string) => go("demos", { presentation: id, step: "0" });
  const changeStep = (next: number) => go("demos", { presentation: presentation || "", step: String(next) });

  if (presentation) {
    return (
      <div className="k2-view demo-shell">
        {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
        <PresentationRunner
          catalog={catalog}
          summary={summary}
          presentationId={presentation}
          stepIndex={Number(step || 0) || 0}
          onStep={changeStep}
          onExit={closeScenario}
          onMaterial={material}
        />
      </div>
    );
  }

  const activeScenario = demo ? catalog.scenarios.find((item) => item.id === demo) : null;
  if (activeScenario) {
    const custom = ["objects", "fire", "plants", "satellite", "vegetation", "evidence"].includes(activeScenario.id);
    const isFarm = activeScenario.id === "farm";
    return (
      <div className="k2-view demo-shell">
        <div className="demo-stage-top">
          <button type="button" className="k2-back" onClick={closeScenario}>
            <Icon name="back" size={16} /> Все демонстрации
          </button>
          <span className="demo-isolation-note"><i aria-hidden="true" /> Демонстрационный режим · данные изолированы от реального хозяйства</span>
        </div>
        {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
        {isFarm ? (
          <>
            <PageHeader
              meta="Учебное хозяйство KARDON · изолированный демо-профиль"
              title={activeScenario.title}
              description={activeScenario.description}
              actions={<span className="demo-chip is-warn">учебные данные · не клиент</span>}
            />
            <div className="demo-workspace-nav" role="tablist" aria-label="Разделы учебного хозяйства">
              {WORKSPACE_TABS.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={workspaceTab === tab.id}
                  className={workspaceTab === tab.id ? "is-active" : ""}
                  onClick={() => setWorkspaceTab(tab.id)}
                >
                  <Icon name={tab.icon} size={16} />
                  <span>{tab.label}</span>
                </button>
              ))}
            </div>
            <Notice tone="info">
              Результаты в профиле подготовлены реальным анализом KARDON при первом открытии демонстраций
              (предыдущий запуск). Их можно пересчитать заново: откройте «Анализ», «BioLab», «Экономику» или
              «Демонстрации → Диагностика растений / Evidence» — все вычисления выполняются локально.
            </Notice>
            <DemoWorkspace key={workspaceTab} summary={summary} initialTab={workspaceTab} onDemos={closeScenario} />
          </>
        ) : (
          <>
            {custom ? (
              <div className="demo-stage-title">
                <div>
                  <span className="demo-eyebrow mono">{activeScenario.category} · {activeScenario.offline ? "офлайн" : "онлайн"}</span>
                  <h1>{activeScenario.title}</h1>
                  <p>{activeScenario.tagline}</p>
                </div>
                <div className="demo-stage-title-actions">
                  <button type="button" className="k2-btn is-small" onClick={closeScenario}>К списку сценариев</button>
                  <button type="button" className="k2-btn is-ghost is-small" onClick={() => openScenario("farm")}>Учебное хозяйство</button>
                </div>
              </div>
            ) : null}
            <ScenarioView
              scenario={activeScenario}
              catalog={catalog}
              summary={summary}
              initialMaterial={material}
            />
          </>
        )}
      </div>
    );
  }

  return (
    <div className="k2-view demo-shell">
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      <Gallery
        catalog={catalog}
        status={status}
        busy={busy}
        onOpenScenario={openScenario}
        onStartPresentation={startPresentation}
        onReset={() => void reset()}
        onDelete={() => void remove()}
        onHide={() => void hide()}
        onOpenSettings={() => go("settings", { tab: "demos" })}
      />
    </div>
  );
}


