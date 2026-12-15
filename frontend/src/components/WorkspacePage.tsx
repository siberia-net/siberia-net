import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from "react";
import { flushSync } from "react-dom";
import { getHealth, getSetupState } from "../lib/api";
import { getDemoStatus } from "../lib/demoApi";
import { CommandPalette, type PaletteAction } from "../components/CommandPalette";
import { Overview } from "../features/Overview";
import { Icon, LoadingBlock, type IconName } from "../features/shared";
import { getFieldCards, getQueue, type FieldCard } from "../features/workApi";

const FirstRunSetup = lazy(() => import("./FirstRunSetup").then((module) => ({ default: module.FirstRunSetup })));
const Analysis = lazy(() => import("../features/Analysis").then((module) => ({ default: module.Analysis })));
const BioLab = lazy(() => import("../features/BioLab").then((module) => ({ default: module.BioLab })));
const Fields = lazy(() => import("../features/Fields").then((module) => ({ default: module.Fields })));
const Plan = lazy(() => import("../features/Plan").then((module) => ({ default: module.Plan })));
const Reports = lazy(() => import("../features/Reports").then((module) => ({ default: module.Reports })));
const Settings = lazy(() => import("../features/Settings").then((module) => ({ default: module.Settings })));
const Surveys = lazy(() => import("../features/Surveys").then((module) => ({ default: module.Surveys })));
const Tasks = lazy(() => import("../features/Tasks").then((module) => ({ default: module.Tasks })));
const Demos = lazy(() => import("../features/Demos").then((module) => ({ default: module.Demos })));

type Section = "overview" | "demos" | "fields" | "surveys" | "analysis" | "tasks" | "biolab" | "reports" | "plan" | "settings";

type Route = {
  section: Section;
  field: string;
  project: string;
  analysis: string;
  item: string;
  study: string;
  tab: string;
  importOpen: boolean;
  newOpen: boolean;
  demo: string;
  presentation: string;
  step: string;
  material: string;
};

const SECTIONS: Array<{ id: Section; label: string; icon: IconName }> = [
  { id: "overview", label: "Обзор", icon: "overview" },
  { id: "demos", label: "Демонстрации", icon: "demos" },
  { id: "fields", label: "Поля", icon: "fields" },
  { id: "surveys", label: "Съёмки", icon: "surveys" },
  { id: "analysis", label: "Анализ", icon: "analysis" },
  { id: "tasks", label: "Задачи", icon: "tasks" },
  { id: "biolab", label: "BioLab", icon: "biolab" },
  { id: "reports", label: "Отчёты", icon: "reports" },
  { id: "plan", label: "План работ", icon: "map" },
  { id: "settings", label: "Настройки", icon: "settings" },
];

const SECTION_IDS = new Set<string>(SECTIONS.map((section) => section.id));
const TITLES: Record<Section, string> = {
  overview: "Обзор",
  demos: "Демонстрации",
  fields: "Поля",
  surveys: "Съёмки",
  analysis: "Анализ",
  tasks: "Задачи",
  biolab: "BioLab",
  reports: "Отчёты",
  plan: "План работ",
  settings: "Настройки",
};

const EMPTY_ROUTE: Route = {
  section: "overview",
  field: "",
  project: "",
  analysis: "",
  item: "",
  study: "",
  tab: "",
  importOpen: false,
  newOpen: false,
  demo: "",
  presentation: "",
  step: "",
  material: "",
};

function parseRoute(): Route {
  const path = window.location.pathname.replace(/\/+$/, "");
  const params = new URLSearchParams(window.location.search);
  if (path === "/agro") {
    return { ...EMPTY_ROUTE, section: "plan", tab: params.get("tab") || "" };
  }
  if (path === "/app") {
    return { ...EMPTY_ROUTE, section: "analysis", tab: params.get("tab") || "frame" };
  }
  if (path === "/documents") {
    return { ...EMPTY_ROUTE, section: "reports", tab: params.get("tab") || "documents" };
  }
  if (path === "/console") {
    return { ...EMPTY_ROUTE, section: "overview" };
  }
  const raw = params.get("section") || "overview";
  const section = (SECTION_IDS.has(raw) ? raw : "overview") as Section;
  return {
    section,
    field: params.get("field") || "",
    project: params.get("project") || "",
    analysis: params.get("analysis") || "",
    item: params.get("item") || "",
    study: params.get("study") || "",
    tab: params.get("tab") || "",
    importOpen: params.get("import") === "1",
    newOpen: params.get("new") === "1",
    demo: params.get("demo") || "",
    presentation: params.get("presentation") || "",
    step: params.get("step") || "",
    material: params.get("material") || "",
  };
}

function buildUrl(route: Route): string {
  const params = new URLSearchParams();
  if (route.section !== "overview") params.set("section", route.section);
  if (route.field) params.set("field", route.field);
  if (route.project) params.set("project", route.project);
  if (route.analysis) params.set("analysis", route.analysis);
  if (route.item) params.set("item", route.item);
  if (route.study) params.set("study", route.study);
  if (route.tab) params.set("tab", route.tab);
  if (route.importOpen) params.set("import", "1");
  if (route.newOpen) params.set("new", "1");
  if (route.demo) params.set("demo", route.demo);
  if (route.presentation) params.set("presentation", route.presentation);
  if (route.step) params.set("step", route.step);
  if (route.material) params.set("material", route.material);
  const query = params.toString();
  return `/workspace${query ? `?${query}` : ""}`;
}

function routeFromParams(section: Section, params: Record<string, string | undefined> = {}): Route {
  return {
    section,
    field: params.field || "",
    project: params.project || "",
    analysis: params.analysis || "",
    item: params.item || "",
    study: params.study || "",
    tab: params.tab || "",
    importOpen: params.import === "1",
    newOpen: params.new === "1",
    demo: params.demo || "",
    presentation: params.presentation || "",
    step: params.step || "",
    material: params.material || "",
  };
}

export function WorkspacePage({ onNavigate }: { onNavigate?: (path: string) => void }) {
  const forcedSetup = useMemo(() => new URLSearchParams(window.location.search).get("setup") === "1", []);
  const [route, setRoute] = useState<Route>(parseRoute);
  const [navOpen, setNavOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [setupOpen, setSetupOpen] = useState(forcedSetup);
  const [fieldCards, setFieldCards] = useState<FieldCard[]>([]);
  const [pendingCount, setPendingCount] = useState(0);
  const [version, setVersion] = useState("2.0");
  const [demoVisible, setDemoVisible] = useState(true);

  useEffect(() => {
    const onPop = () => setRoute(parseRoute());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    if (forcedSetup) return;
    let cancelled = false;
    getSetupState()
      .then((state) => {
        if (!cancelled && state.needs_setup) setSetupOpen(true);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [forcedSetup]);

  useEffect(() => {
    const loadVisibility = () => {
      getDemoStatus().then((state) => setDemoVisible(Boolean(state.visible))).catch(() => undefined);
    };
    loadVisibility();
    window.addEventListener("kardon:demo-visibility", loadVisibility);
    return () => window.removeEventListener("kardon:demo-visibility", loadVisibility);
  }, []);

  useEffect(() => {
    document.title = `KARDON — ${TITLES[route.section]}`;
  }, [route.section]);

  const refreshShellData = useCallback(() => {
    getFieldCards()
      .then((data) => setFieldCards(data.items.filter((card) => !card.is_demo)))
      .catch(() => undefined);
    getQueue(1)
      .then((data) => setPendingCount(data.total))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    refreshShellData();
    getHealth()
      .then((data) => setVersion(data.version || "2.0"))
      .catch(() => undefined);
  }, [refreshShellData]);

  useEffect(() => {
    refreshShellData();
  }, [route.section, route.field, route.project, refreshShellData]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((value) => !value);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const go = useCallback((section: string, params: Record<string, string | undefined> = {}) => {
    const next = routeFromParams((SECTION_IDS.has(section) ? section : "overview") as Section, params);
    const url = buildUrl(next);
    const apply = () => {
      window.history.pushState({}, "", url);
      setRoute(next);
      setNavOpen(false);
      window.scrollTo({ top: 0, behavior: "instant" });
    };
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced || !document.startViewTransition || url === `${window.location.pathname}${window.location.search}`) {
      apply();
      return;
    }
    const transition = document.startViewTransition(() => flushSync(apply));
    void transition.finished.catch(() => undefined);
  }, []);

  const openSetup = () => setSetupOpen(true);

  const paletteActions: PaletteAction[] = useMemo(() => {
    const actions: PaletteAction[] = [
      ...SECTIONS.filter((section) => section.id !== "demos" || demoVisible).map((section) => ({
        id: `section-${section.id}`,
        label: section.label,
        group: "Раздел",
        run: () => go(section.id),
      })),
      {
        id: "action-import",
        label: "Загрузить съёмку",
        group: "Действие",
        hint: "поле → файлы → анализ",
        run: () => go("surveys", { import: "1" }),
      },
      {
        id: "action-leaf",
        label: "Диагностика листа по фото",
        group: "Действие",
        run: () => go("analysis"),
      },
      {
        id: "action-batch",
        label: "Пакетный анализ фотографий листьев",
        group: "Действие",
        hint: "до 20 снимков за раз",
        run: () => go("analysis", { tab: "batch" }),
      },
      {
        id: "action-frame",
        label: "Анализ кадра: дым, растительность, объекты",
        group: "Действие",
        run: () => go("analysis", { tab: "frame" }),
      },
      {
        id: "action-documents",
        label: "Документы, OCR и поиск",
        group: "Раздел",
        run: () => go("reports", { tab: "documents" }),
      },
      {
        id: "action-plan",
        label: "План работ, техника и обмен 1С",
        group: "Раздел",
        run: () => go("plan"),
      },
      {
        id: "action-new-field",
        label: "Новое поле",
        group: "Действие",
        run: () => go("fields", { new: "1" }),
      },
      {
        id: "action-models",
        label: "Модели и комплекты",
        group: "Настройки",
        run: () => go("settings", { tab: "models" }),
      },
      {
        id: "action-setup",
        label: "Мастер первого запуска",
        group: "Настройки",
        run: openSetup,
      },
      ...fieldCards.map((card) => ({
        id: `field-${card.id}`,
        label: card.name,
        group: "Поле",
        hint: card.crop || (card.field_id ? "паспорт поля" : "проект без паспорта"),
        run: () => go("fields", card.field_id ? { field: card.field_id } : { project: card.project_id }),
      })),
    ];
    return actions;
  }, [demoVisible, fieldCards, go]);

  return (
    <main className="k2-shell" id="workspace-main">
      {navOpen ? (
        <button type="button" className="k2-nav-scrim" aria-label="Закрыть меню" onClick={() => setNavOpen(false)} />
      ) : null}

      <aside className={`k2-side${navOpen ? " is-open" : ""}`} aria-label="Основная навигация">
        <div className="k2-brand-row">
          <button type="button" className="k2-brand" onClick={() => onNavigate ? onNavigate("/") : go("overview")} aria-label="KARDON — на главную страницу">
            <span className="k2-brand-mark" aria-hidden="true"><Icon name="leaf" size={18} /></span>
            <span>
              <b>KARDON</b>
              <small>агрономическая станция</small>
            </span>
          </button>
          <button type="button" className="k2-icon-btn k2-side-close" aria-label="Закрыть меню" onClick={() => setNavOpen(false)}>
            <Icon name="close" size={18} />
          </button>
        </div>

        <nav className="k2-nav">
          {SECTIONS.filter((section) => section.id !== "demos" || demoVisible).map((section) => (
            <button
              key={section.id}
              type="button"
              className={`k2-nav-item${route.section === section.id ? " is-active" : ""}`}
              aria-current={route.section === section.id ? "page" : undefined}
              onClick={() => go(section.id)}
            >
              <Icon name={section.icon} size={18} />
              <span>{section.label}</span>
              {section.id === "tasks" && pendingCount > 0 ? <em className="k2-nav-badge">{pendingCount > 99 ? "99+" : pendingCount}</em> : null}
            </button>
          ))}
        </nav>

        <div className="k2-side-foot">
          <button type="button" className="k2-side-setup" onClick={openSetup}>
            <span className="k2-status-dot" aria-hidden="true" />
            <span>
              <b>Локальные модели</b>
              <small>Проверить комплекты</small>
            </span>
          </button>
          <div className="k2-side-meta">
            <span>KARDON {version}</span>
            <span>офлайн · ваши данные</span>
          </div>
        </div>
      </aside>

      <div className="k2-main">
        <header className="k2-top">
          <div className="k2-top-left">
            <button type="button" className="k2-icon-btn k2-menu-btn" aria-label="Открыть меню" onClick={() => setNavOpen(true)}>
              <Icon name="menu" size={20} />
            </button>
          </div>
          <div className="k2-top-right">
            <button type="button" className="k2-search-btn" onClick={() => setPaletteOpen(true)} aria-label="Поиск и переходы">
              <Icon name="search" size={16} />
              <span>Поиск и переходы</span>
              <kbd>Ctrl K</kbd>
            </button>
            <button type="button" className="k2-icon-btn k2-search-mobile" onClick={() => setPaletteOpen(true)} aria-label="Поиск и переходы">
              <Icon name="search" size={18} />
            </button>
          </div>
        </header>

        <div className="k2-content">
          <Suspense fallback={<LoadingBlock label="Открываем раздел…" />}>
            {route.section === "overview" ? <Overview go={go} /> : null}
            {route.section === "demos" ? (
              <Demos
                go={go}
                demo={route.demo}
                presentation={route.presentation}
                step={route.step}
                material={route.material}
              />
            ) : null}
            {route.section === "fields" ? (
              <Fields go={go} fieldId={route.field} projectId={route.project} openNew={route.newOpen} />
            ) : null}
            {route.section === "surveys" ? (
              <Surveys
                go={go}
                projectId={route.project}
                importOpen={route.importOpen}
                initialFieldId={route.field}
              />
            ) : null}
            {route.section === "analysis" ? (
              <Analysis go={go} analysisId={route.analysis} fieldId={route.field} projectId={route.project} initialTab={route.tab} />
            ) : null}
            {route.section === "tasks" ? (
              <Tasks
                go={go}
                initialItemId={route.item}
                projectId={route.project}
                initialFieldId={route.field}
                initialTab={route.tab}
              />
            ) : null}
            {route.section === "biolab" ? <BioLab go={go} studyId={route.study} /> : null}
            {route.section === "reports" ? (
              <Reports
                go={go}
                fieldId={route.field}
                projectId={route.project}
                analysisId={route.analysis}
                initialTab={route.tab}
              />
            ) : null}
            {route.section === "plan" ? <Plan go={go} initialTab={route.tab} /> : null}
            {route.section === "settings" ? (
              <Settings onOpenSetup={openSetup} openPath={onNavigate} initialTab={route.tab} go={go} />
            ) : null}
          </Suspense>
        </div>
      </div>

      {setupOpen ? (
        <Suspense fallback={null}>
          <FirstRunSetup
            force
            onClose={() => setSetupOpen(false)}
            onOpenDemos={() => {
              setSetupOpen(false);
              go("demos", {});
            }}
          />
        </Suspense>
      ) : null}

      <CommandPalette
        open={paletteOpen}
        actions={paletteActions}
        onClose={() => setPaletteOpen(false)}
      />
    </main>
  );
}
