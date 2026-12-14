import { useEffect, useMemo, useRef, useState } from "react";
import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import { restrictToVerticalAxis } from "@dnd-kit/modifiers";
import {
  SortableContext,
  arrayMove,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import {
  compareModels,
  compareReports,
  copyDemoProject,
  createProject,
  createReport,
  createSeries,
  createSupportBundle,
  deleteFilter,
  getAnalysis,
  getAudit,
  getDemoPreview,
  getDiagnostics,
  getModels,
  getOrganization,
  getProject,
  getProjects,
  getQueue,
  getReportTemplates,
  getReports,
  getSavedFilters,
  getSeriesCulling,
  retrySeriesItem,
  saveFilter,
  saveOrganization,
  saveReportTemplate,
  saveReview,
  searchAll,
  selectModel,
  undoReview,
  uploadSeriesBatch,
  verifyReport,
  type Analysis,
  type CullingResponse,
  type CompareResponse,
  type Diagnostics,
  type ModelEntry,
  type OrganizationProfile,
  type Project,
  type QueueItem,
  type ReportHistoryItem,
  type ReportResult,
  type ReportTemplate,
  type ReviewDecision,
  type Reviews,
  type SavedFilter,
  type SeriesItem,
  type SearchResponse,
} from "../lib/api";
import { shortDate } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { autoCheckDue, checkForUpdates, remindedRecently, remindLater, type UpdateInfo } from "../lib/updater";
import {
  listOfflineDocuments,
  removeOfflineDocument,
  saveOfflineDocument,
  type OfflineDocument,
} from "../lib/offline";
import { AnnotationStudio } from "./AnnotationStudio";
import { BackupsPanel } from "./BackupsPanel";
import { CommandPalette, type PaletteAction } from "./CommandPalette";
import { DiagnosticsPanel } from "./DiagnosticsPanel";
import { HealthCenter } from "./HealthCenter";
import { HomeDashboard } from "./HomeDashboard";
import { LazyImage } from "./LazyImage";
import { ObjectWorkspace } from "./ObjectWorkspace";
import { Onboarding } from "./Onboarding";
import { PluginsPanel } from "./PluginsPanel";
import { ReportsVisualDiff } from "./ReportsVisualDiff";
import { ResultView } from "./ResultView";
import { ReviewDesk } from "./ReviewDesk";
import { UpdatesPanel } from "./UpdatesPanel";
import { VirtualGrid } from "./VirtualGrid";
import { MapPanel } from "./MapWorkbench";
import { ImportPanel, StudioPanel } from "./WorkspaceStudio";

type Tab =
  | "home"
  | "projects"
  | "analysis"
  | "annotate"
  | "queue"
  | "import"
  | "map"
  | "compare"
  | "reports"
  | "studio"
  | "tools"
  | "activity"
  | "settings";
type ProjectView = "overview" | "photos" | "review";
type Role = "operator" | "expert";
type Section = "home" | "projects" | "materials" | "reports" | "tools" | "settings" | "diagnostics";
type SettingsView = "organization" | "interface" | "updates" | "backups" | "extensions" | "models";
type ReportView = "create" | "history";

const TABS: { id: Tab; label: string; section: Section }[] = [
  { id: "home", label: "Главная", section: "home" },
  { id: "projects", label: "Проекты", section: "projects" },
  { id: "analysis", label: "Разбор кадра", section: "materials" },
  { id: "annotate", label: "Разметка", section: "materials" },
  { id: "queue", label: "Очередь", section: "materials" },
  { id: "import", label: "Импорт", section: "materials" },
  { id: "map", label: "Карта", section: "tools" },
  { id: "compare", label: "Сравнение", section: "tools" },
  { id: "reports", label: "Отчёты", section: "reports" },
  { id: "studio", label: "Студия", section: "tools" },
  { id: "tools", label: "Инструменты", section: "tools" },
  { id: "activity", label: "Диагностика", section: "diagnostics" },
  { id: "settings", label: "Настройки", section: "settings" },
];

const NAV: { id: Section; label: string; group: "work" | "system" }[] = [
  { id: "home", label: "nav.home", group: "work" },
  { id: "projects", label: "nav.projects", group: "work" },
  { id: "materials", label: "nav.materials", group: "work" },
  { id: "reports", label: "nav.reports", group: "work" },
  { id: "tools", label: "nav.tools", group: "work" },
  { id: "settings", label: "nav.settings", group: "system" },
  { id: "diagnostics", label: "nav.diagnostics", group: "system" },
];

const STATUS_RU: Record<SeriesItem["status"], string> = {
  pending: "ожидает",
  processing: "обрабатывается",
  ready: "готов",
  error: "ошибка",
};

type ReadyItem = SeriesItem & { series_name: string };

type StoredWorkspace = {
  projectId: string;
  tab: Tab;
  view: ProjectView;
  analysisId?: string;
  index?: number | null;
  settingsView?: SettingsView;
  reportView?: ReportView;
  scrollY?: number;
  filterSeries?: string;
  filterClass?: string;
  filterReview?: string;
  density?: "compact" | "comfortable";
};

const WORKSPACE_KEY = "kardon.workspace.v1";
const VALID_TABS = new Set<Tab>(TABS.map((entry) => entry.id));

function readStoredWorkspace(): StoredWorkspace | null {
  try {
    const raw = window.localStorage.getItem(WORKSPACE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as StoredWorkspace;
    if (!parsed || typeof parsed !== "object") return null;
    if (!VALID_TABS.has(parsed.tab)) return null;
    if (!["overview", "photos", "review"].includes(parsed.view)) parsed.view = "overview";
    return parsed;
  } catch {
    return null;
  }
}

function statusClass(status: SeriesItem["status"]): string {
  return `workspace-status is-${status}`;
}

function openIndex(item: ReadyItem): number | null {
  const total = item.summary?.findings ?? 0;
  const done = Object.keys(item.reviews || {}).length;
  if (done >= total) return null;
  for (let index = 0; index < total; index += 1) {
    if (!item.reviews?.[String(index)]) return index;
  }
  return null;
}

function totalFindings(items: ReadyItem[]): number {
  return items.reduce((sum, item) => sum + (item.summary?.findings || 0), 0);
}

function SortableFrameRow({
  item,
  index,
  onMove,
}: {
  item: ReadyItem;
  index: number;
  onMove: (id: string, delta: number) => void;
}) {
  const id = item.analysis_id as string;
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id });
  return (
    <div
      ref={setNodeRef}
      className={`report-order-row${isDragging ? " is-dragging" : ""}`}
      style={{ transform: CSS.Transform.toString(transform), transition }}
    >
      <button className="drag-handle" aria-label={`Перетащить кадр ${index + 1}`} {...attributes} {...listeners}>
        ⠿
      </button>
      <span className="mono">{String(index + 1).padStart(2, "0")}</span>
      {item.summary?.image_url ? <img src={item.summary.thumb_url || item.summary.image_url} alt="" /> : <span />}
      <span>{item.source_name}</span>
      <span>
        <button aria-label="Выше" onClick={() => onMove(id, -1)}>↑</button>
        <button aria-label="Ниже" onClick={() => onMove(id, 1)}>↓</button>
      </span>
    </div>
  );
}

function reviewedCount(items: ReadyItem[]): number {
  return items.reduce((sum, item) => sum + Object.keys(item.reviews || {}).length, 0);
}

export function WorkspacePage({ onNavigate }: { onNavigate?: (path: string) => void }) {
  const { lang, setLang, t } = useI18n();
  const [tab, setTab] = useState<Tab>("home");
  const [settingsView, setSettingsView] = useState<SettingsView>("organization");
  const [reportView, setReportView] = useState<ReportView>("create");
  const [navOpen, setNavOpen] = useState(false);
  const [navCollapsed, setNavCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem("kardon:nav-collapsed") === "1";
    } catch {
      return false;
    }
  });
  const [density, setDensity] = useState<"compact" | "comfortable">(() => {
    try {
      return window.localStorage.getItem("kardon:density") === "compact" ? "compact" : "comfortable";
    } catch {
      return "comfortable";
    }
  });
  const [updateInfo, setUpdateInfo] = useState<UpdateInfo | null>(null);
  const [updateDismissed, setUpdateDismissed] = useState(false);
  const [supportBusy, setSupportBusy] = useState(false);
  const [supportNotice, setSupportNotice] = useState("");
  const [role, setRole] = useState<Role>(() => {
    try {
      return (window.localStorage.getItem("kardon:role") as Role) === "expert" ? "expert" : "operator";
    } catch {
      return "operator";
    }
  });
  const [view, setView] = useState<ProjectView>("overview");
  const [projects, setProjects] = useState<Project[]>([]);
  const [project, setProject] = useState<Project | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [reviews, setReviews] = useState<Reviews>({});
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [compare, setCompare] = useState<string[]>(["", ""]);
  const [selected, setSelected] = useState<string[]>([]);
  const [reportTitle, setReportTitle] = useState("Осмотр объекта");
  const [reportNote, setReportNote] = useState("");
  const [report, setReport] = useState<ReportResult | null>(null);
  const [templates, setTemplates] = useState<ReportTemplate[]>([]);
  const [templateId, setTemplateId] = useState<string>("");
  const [templateName, setTemplateName] = useState("Мой шаблон");
  const [signatureCheck, setSignatureCheck] = useState<{ ok: boolean; sha256?: string; reason?: string } | null>(null);
  const [filters, setFilters] = useState<SavedFilter[]>([]);
  const [filterSeries, setFilterSeries] = useState("all");
  const [filterClass, setFilterClass] = useState("all");
  const [filterReview, setFilterReview] = useState("all");
  const [filterName, setFilterName] = useState("");
  const [models, setModels] = useState<{
    selected: string;
    selected_vegetation?: string;
    items: ModelEntry[];
  } | null>(null);
  const [saveState, setSaveState] = useState("");
  const [initialIndex, setInitialIndex] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [newProject, setNewProject] = useState({ name: "", description: "" });
  const [newSeries, setNewSeries] = useState({ name: "", captured_at: "", mode: "objects", location: "" });
  const [showProjectForm, setShowProjectForm] = useState(false);
  const [showSeriesForm, setShowSeriesForm] = useState(false);
  const [diagnostics, setDiagnostics] = useState<Diagnostics | null>(null);
  const [healthOpen, setHealthOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState("");
  const [paletteResults, setPaletteResults] = useState<SearchResponse | null>(null);
  const [culling, setCulling] = useState<CullingResponse | null>(null);
  const [cullingBusy, setCullingBusy] = useState(false);
  const [modelCompare, setModelCompare] = useState<CompareResponse | null>(null);
  const [compareBusy, setCompareBusy] = useState(false);
  const [reportHistory, setReportHistory] = useState<ReportHistoryItem[]>([]);
  const [reportHistoryA, setReportHistoryA] = useState("");
  const [reportHistoryB, setReportHistoryB] = useState("");
  const [reportDiff, setReportDiff] = useState<Awaited<ReturnType<typeof compareReports>> | null>(null);
  const [offlineDocs, setOfflineDocs] = useState<OfflineDocument[]>(() => listOfflineDocuments());
  const [offlineBusy, setOfflineBusy] = useState("");
  const [audit, setAudit] = useState<{
    items: Array<{ action: string; entity: string; created_at: string; hash: string }>;
    verify: { ok: boolean; entries: number; broken_at?: number };
  } | null>(null);
  const [organization, setOrganization] = useState<OrganizationProfile | null>(null);
  const [organizationBusy, setOrganizationBusy] = useState(false);
  const [recentProjects, setRecentProjects] = useState<string[]>(() => {
    try {
      return JSON.parse(window.localStorage.getItem("kardon:recent-projects") || "[]") as string[];
    } catch {
      return [];
    }
  });
  const restoreScroll = useRef(0);
  const saveScroll = useRef(0);

  const items = useMemo<ReadyItem[]>(
    () =>
      (project?.series || []).flatMap((series) =>
        series.items.map((item) => ({ ...item, series_name: series.name })),
      ),
    [project],
  );
  const ready = useMemo(
    () => items.filter((item) => item.status === "ready" && item.analysis_id && item.summary),
    [items],
  );
  const demoReadOnly = Boolean(project?.is_demo && !project.is_copy);
  const firstOpen = ready.find((item) => openIndex(item) !== null) || null;
  const orderedProjects = useMemo(() => {
    const rank = (id: string) => {
      const index = recentProjects.indexOf(id);
      return index === -1 ? Number.MAX_SAFE_INTEGER : index;
    };
    return [...projects].sort((left, right) => rank(left.id) - rank(right.id));
  }, [projects, recentProjects]);

  const section = useMemo<Section>(() => {
    if (tab === "projects") return view === "overview" ? "projects" : "materials";
    if (tab === "analysis" || tab === "annotate" || tab === "queue" || tab === "import") return "materials";
    if (tab === "compare" || tab === "map" || tab === "studio" || tab === "tools") return "tools";
    if (tab === "activity") return "diagnostics";
    if (tab === "settings") return "settings";
    if (tab === "reports") return "reports";
    return "home";
  }, [tab, view]);
  const sectionTitle =
    section === "home"
      ? t("nav.home")
      : section === "projects"
        ? t("nav.projects")
        : section === "materials"
          ? t("nav.materials")
          : section === "reports"
            ? t("nav.reports")
            : section === "tools"
              ? t("nav.tools")
              : section === "settings"
                ? t("nav.settings")
                : t("nav.diagnostics");
  const readyReports = reportHistory;

  async function refreshProjects(): Promise<void> {
    try {
      const data = await getProjects();
      setProjects(data.items);
    } catch (exc) {
      setError(String(exc));
    }
  }

  async function refreshProject(): Promise<void> {
    if (!project) return;
    try {
      setProject(await getProject(project.id));
    } catch (exc) {
      setError(String(exc));
    }
  }

  function rememberProject(id: string) {
    setRecentProjects((previous) => {
      const next = [id, ...previous.filter((entry) => entry !== id)].slice(0, 8);
      try {
        window.localStorage.setItem("kardon:recent-projects", JSON.stringify(next));
      } catch {
        // private mode
      }
      return next;
    });
  }

  async function loadReportHistory(): Promise<void> {
    try {
      const data = await getReports();
      setReportHistory(data.items);
    } catch {
      setReportHistory([]);
    }
  }

  async function loadAudit(): Promise<void> {
    try {
      setAudit(await getAudit());
    } catch (exc) {
      setError(String(exc));
    }
  }

  async function loadOrganization(): Promise<void> {
    try {
      setOrganization(await getOrganization());
    } catch {
      setOrganization(null);
    }
  }

  async function saveOrgProfile(next: OrganizationProfile, logoData?: string | null): Promise<void> {
    setOrganizationBusy(true);
    try {
      const saved = await saveOrganization({
        name: next.name,
        unit: next.unit,
        footer: next.footer,
        logo_data_url: logoData,
      });
      setOrganization(saved);
      setSaveState("Профиль организации сохранён");
    } catch (exc) {
      setError(String(exc));
    } finally {
      setOrganizationBusy(false);
    }
  }

  async function loadProject(id: string): Promise<Project | null> {
    rememberProject(id);
    const fresh = await getProject(id);
    setProject(fresh);
    setAnalysis(null);
    setReviews({});
    setCompare(["", ""]);
    setSelected([]);
    setReport(null);
    setView("overview");
    return fresh;
  }

  function goSection(next: Section): void {
    setNavOpen(false);
    setError("");
    if (next === "home") setTab("home");
    else if (next === "projects") {
      setTab("projects");
      setView("overview");
    } else if (next === "materials") {
      if (project) {
        setTab("projects");
        setView("photos");
      } else {
        setTab("projects");
        setView("overview");
        setSaveState("Сначала выберите проект");
      }
    } else if (next === "reports") {
      setTab("reports");
      setReportView("create");
    } else if (next === "tools") {
      setTab("tools");
    } else if (next === "settings") {
      setTab("settings");
    } else if (next === "diagnostics") {
      setTab("activity");
    }
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  async function openProjectWithView(id: string, target: ProjectView): Promise<void> {
    await openProject(id);
    setTab("projects");
    setView(target);
  }

  async function makeSupportBundle(): Promise<void> {
    setSupportBusy(true);
    setSupportNotice("");
    try {
      const result = await createSupportBundle();
      setSupportNotice(`Пакет готов: ${result.name} · ${result.size_mb} МБ`);
      window.open(result.download_url, "_blank");
    } catch (exc) {
      setError(String(exc));
    } finally {
      setSupportBusy(false);
    }
  }

  function goToUpdate(): void {
    setTab("settings");
    setSettingsView("updates");
    setUpdateDismissed(true);
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  useEffect(() => {
    try {
      window.localStorage.setItem("kardon:role", role);
    } catch {
      // private mode may block storage
    }
  }, [role]);

  useEffect(() => {
    document.documentElement.dataset.density = density;
    try {
      window.localStorage.setItem("kardon:density", density);
    } catch {
      // private mode
    }
  }, [density]);

  useEffect(() => {
    document.documentElement.dataset.nav = navCollapsed ? "collapsed" : "expanded";
    try {
      window.localStorage.setItem("kardon:nav-collapsed", navCollapsed ? "1" : "0");
    } catch {
      // private mode
    }
  }, [navCollapsed]);

  useEffect(() => {
    if (!autoCheckDue()) return;
    const timer = window.setTimeout(() => {
      checkForUpdates()
        .then((info) => {
          if (info.available && !remindedRecently()) setUpdateInfo(info);
        })
        .catch(() => undefined);
    }, 6000);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    void refreshProjects();
    const params = new URLSearchParams(window.location.search);
    const stored = readStoredWorkspace();
    const projectParam = params.get("project");
    if (projectParam) {
      void openProject(projectParam, stored?.projectId === projectParam ? stored : null);
    } else if (params.get("demo")) {
      const kind = params.get("demo") === "vegetation" ? "vegetation" : "objects";
      getDemoPreview(kind)
        .then((preview) => setProject(preview))
        .catch((exc) => setError(String(exc)));
    } else if (stored?.projectId) {
      void openProject(stored.projectId, stored);
    }
    getReportTemplates()
      .then((data) => setTemplates(data.items))
      .catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (tab === "reports" || tab === "home") {
      void loadReportHistory();
      setOfflineDocs(listOfflineDocuments());
    }
    if (tab === "activity") void loadAudit();
    if (tab === "settings") void loadOrganization();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  useEffect(() => {
    if (!project) return;
    const payload: StoredWorkspace = {
      projectId: project.id,
      tab,
      view,
      analysisId: analysis?.analysis_id,
      index: initialIndex,
      settingsView,
      reportView,
      scrollY: saveScroll.current,
      filterSeries,
      filterClass,
      filterReview,
      density,
    };
    try {
      window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(payload));
    } catch {
      // приватный режим может запрещать storage
    }
  }, [project?.id, tab, view, analysis?.analysis_id, initialIndex, settingsView, reportView, filterSeries, filterClass, filterReview, density]);

  useEffect(() => {
    const onScroll = () => {
      saveScroll.current = window.scrollY;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!project || !restoreScroll.current) return;
    const target = restoreScroll.current;
    restoreScroll.current = 0;
    const timer = window.setTimeout(() => window.scrollTo({ top: target, behavior: "instant" }), 80);
    return () => window.clearTimeout(timer);
  }, [project?.id, tab, view]);

  useEffect(() => {
    let alive = true;
    const load = () => {
      getDiagnostics()
        .then((value) => {
          if (alive) setDiagnostics(value);
        })
        .catch(() => undefined);
    };
    load();
    const timer = window.setInterval(load, 30000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((value) => !value);
      }
      if (event.key === "Escape") {
        setNavOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!paletteOpen || paletteQuery.trim().length < 2) {
      setPaletteResults(null);
      return;
    }
    let alive = true;
    const timer = window.setTimeout(() => {
      searchAll(paletteQuery.trim(), 12)
        .then((value) => {
          if (alive) setPaletteResults(value);
        })
        .catch(() => {
          if (alive) setPaletteResults(null);
        });
    }, 220);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [paletteOpen, paletteQuery]);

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
    if (models) return;
    getModels().then(setModels).catch(() => undefined);
  }, [models]);

  useEffect(() => {
    if (!project || view !== "photos") return;
    getSavedFilters(project.id)
      .then((data) => setFilters(data.items))
      .catch(() => undefined);
  }, [project?.id, view]);

  async function openProject(id: string, restore?: StoredWorkspace | null): Promise<void> {
    setBusy(true);
    setError("");
    try {
      await loadProject(id);
      if (restore) {
        setTab(restore.tab);
        setView(restore.view);
        setInitialIndex(restore.index ?? null);
        if (restore.settingsView) setSettingsView(restore.settingsView);
        if (restore.reportView) setReportView(restore.reportView);
        if (restore.filterSeries) setFilterSeries(restore.filterSeries);
        if (restore.filterClass) setFilterClass(restore.filterClass);
        if (restore.filterReview) setFilterReview(restore.filterReview);
        if (typeof restore.scrollY === "number") restoreScroll.current = restore.scrollY;
        if (restore.analysisId) {
          try {
            const fresh = await getAnalysis(restore.analysisId);
            setAnalysis(fresh);
            setReviews(fresh.reviews || {});
          } catch {
            setTab("projects");
          }
        }
      } else {
        setTab("projects");
      }
      if (window.location.pathname === "/workspace") {
        window.history.replaceState({}, "", `/workspace?project=${id}`);
      }
      window.scrollTo({ top: 0, behavior: "instant" });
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
      await createSeries(
        project.id,
        newSeries.name,
        newSeries.captured_at,
        newSeries.mode as "objects" | "fire" | "vegetation",
        newSeries.location,
        "local",
      );
      setNewSeries({ name: "", captured_at: "", mode: "objects", location: "" });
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
      setInitialIndex(null);
      setTab("analysis");
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function runCulling(seriesId: string): Promise<void> {
    setCullingBusy(true);
    try {
      setCulling(await getSeriesCulling(seriesId));
    } catch (exc) {
      setError(String(exc));
    } finally {
      setCullingBusy(false);
    }
  }

  async function runModelCompare(analysisId: string): Promise<void> {
    setCompareBusy(true);
    try {
      setModelCompare(await compareModels(analysisId));
    } catch (exc) {
      setError(String(exc));
    } finally {
      setCompareBusy(false);
    }
  }

  async function openReview(item: ReadyItem, index: number | null): Promise<void> {
    if (!item.analysis_id) return;
    setBusy(true);
    setError("");
    setView("review");
    setSaveState("");
    setInitialIndex(index);
    try {
      const fresh = await getAnalysis(item.analysis_id);
      setAnalysis(fresh);
      setReviews(fresh.reviews || {});
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function decide(index: number, decision: ReviewDecision, note: string): Promise<void> {
    if (!analysis) return;
    if (demoReadOnly) {
      setError("Это общий демонстрационный проект. Создайте рабочую копию, чтобы менять решения.");
      return;
    }
    setSaveState("Сохраняем…");
    try {
      const saved = await saveReview(analysis.analysis_id, index, decision, note);
      setReviews((current) => ({ ...current, [String(index)]: saved }));
      setSaveState(`Сохранено · ${new Date().toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`);
    } catch (exc) {
      setSaveState("Не сохранено");
      setError(String(exc));
    }
  }

  async function undo(): Promise<void> {
    if (!analysis) return;
    const index = Object.keys(reviews).map(Number).sort((a, b) => b - a)[0];
    if (index === undefined) return;
    setSaveState("Отменяем…");
    try {
      await undoReview(analysis.analysis_id, index);
      const fresh = await getAnalysis(analysis.analysis_id);
      setReviews(fresh.reviews || {});
      setSaveState("Последнее решение отменено");
    } catch (exc) {
      setSaveState("Не удалось отменить");
      setError(String(exc));
    }
  }

  async function startCopy(): Promise<void> {
    setBusy(true);
    setError("");
    try {
      const key = `kardon-demo-${new Date().toISOString().slice(0, 10)}`;
      const kind = project?.name.includes("растительность") ? "vegetation" : "objects";
      const copy = await copyDemoProject(key, kind);
      setProject(copy);
      setView("overview");
      setTab("projects");
      window.history.replaceState({}, "", `/workspace?project=${copy.id}`);
      await refreshProjects();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function saveCurrentFilter(): Promise<void> {
    if (!project || !filterName.trim()) return;
    try {
      const created = await saveFilter(project.id, filterName, {
        series: filterSeries,
        class: filterClass,
        review: filterReview,
      });
      setFilters((current) => [created, ...current]);
      setFilterName("");
    } catch (exc) {
      setError(String(exc));
    }
  }

  function applyFilter(filter: SavedFilter): void {
    setFilterSeries(filter.payload.series || "all");
    setFilterClass(filter.payload.class || "all");
    setFilterReview(filter.payload.review || "all");
  }

  async function removeFilter(id: string): Promise<void> {
    try {
      await deleteFilter(id);
      setFilters((current) => current.filter((entry) => entry.id !== id));
    } catch (exc) {
      setError(String(exc));
    }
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
        template_id: templateId || undefined,
        frame_order: selected,
        comparisons: compare.filter(Boolean).length === 2 ? [compare] : [],
      });
      setReport(result);
      setSignatureCheck(null);
      void loadReportHistory();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function runReportCompare(): Promise<void> {
    if (!reportHistoryA || !reportHistoryB) return;
    try {
      setReportDiff(await compareReports(reportHistoryA, reportHistoryB));
    } catch (exc) {
      setError(String(exc));
    }
  }

  async function saveOffline(url: string, title: string): Promise<void> {
    setOfflineBusy(url);
    try {
      await saveOfflineDocument(url, title);
      setOfflineDocs(listOfflineDocuments());
      setSaveState("Документ сохранён для офлайн-просмотра");
    } catch (exc) {
      setError(String(exc));
    } finally {
      setOfflineBusy("");
    }
  }

  async function forgetOffline(url: string): Promise<void> {
    try {
      await removeOfflineDocument(url);
      setOfflineDocs(listOfflineDocuments());
    } catch (exc) {
      setError(String(exc));
    }
  }

  async function persistTemplate(): Promise<void> {
    if (!templateName.trim()) return;
    try {
      await saveReportTemplate({
        name: templateName.trim(),
        description: "Пользовательский шаблон KARDON",
        payload: {
          title: reportTitle,
          sections: ["summary", "frames", "findings"],
          comparison: compare.filter(Boolean).length === 2,
        },
      });
      const data = await getReportTemplates();
      setTemplates(data.items);
    } catch (exc) {
      setError(String(exc));
    }
  }

  async function checkReportSignature(): Promise<void> {
    if (!report) return;
    try {
      setSignatureCheck(await verifyReport(report.report_id));
    } catch (exc) {
      setError(String(exc));
    }
  }

  async function chooseModel(key: string): Promise<void> {
    try {
      const data = await selectModel(key);
      setModels((current) =>
        current
          ? {
              ...current,
              ...(data.task === "vegetation"
                ? { selected_vegetation: data.selected }
                : { selected: data.selected }),
            }
          : current,
      );
    } catch (exc) {
      setError(String(exc));
    }
  }

  function modelSelected(model: ModelEntry): boolean {
    if (!models) return false;
    return (model.task || "detection") === "vegetation"
      ? models.selected_vegetation === model.key
      : models.selected === model.key;
  }

  function toggleSelected(id: string): void {
    setSelected((current) => (current.includes(id) ? current.filter((entry) => entry !== id) : [...current, id]));
  }

  function moveSelected(id: string, delta: number): void {
    setSelected((current) => {
      const index = current.indexOf(id);
      const next = index + delta;
      if (index < 0 || next < 0 || next >= current.length) return current;
      const copy = [...current];
      [copy[index], copy[next]] = [copy[next], copy[index]];
      return copy;
    });
  }

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  function onDragEnd(event: DragEndEvent): void {
    const { active, over } = event;
    if (!over || active.id === over.id) return;
    setSelected((current) => {
      const from = current.indexOf(String(active.id));
      const to = current.indexOf(String(over.id));
      if (from < 0 || to < 0) return current;
      return arrayMove(current, from, to);
    });
  }

  const filtered = useMemo(() => {
    return ready.filter((item) => {
      if (filterSeries !== "all" && item.series_id !== filterSeries) return false;
      if (filterClass !== "all" && !(item.summary?.classes?.[filterClass] || 0)) return false;
      if (filterReview === "pending" && openIndex(item) === null) return false;
      if (filterReview === "reviewed" && Object.keys(item.reviews || {}).length === 0) return false;
      if (filterReview === "empty" && (item.summary?.findings || 0) > 0) return false;
      return true;
    });
  }, [ready, filterSeries, filterClass, filterReview]);

  const compared = compare
    .map((id) => ready.find((item) => item.analysis_id === id))
    .filter(Boolean) as ReadyItem[];
  const reviewItems = items.map((item) =>
    analysis && item.analysis_id === analysis.analysis_id ? { ...item, reviews } : item,
  );
  const selectedItems = selected
    .map((id) => ready.find((item) => item.analysis_id === id))
    .filter(Boolean) as ReadyItem[];

  const paletteActions: PaletteAction[] = [
    ...TABS.map((entry) => ({
      id: `tab-${entry.id}`,
      label: `Раздел: ${entry.label}`,
      group: "Навигация",
      run: () => {
        setTab(entry.id);
        window.scrollTo({ top: 0, behavior: "instant" });
      },
    })),
    ...projects.map((entry) => ({
      id: `project-${entry.id}`,
      label: entry.name,
      group: "Проект",
      hint: `${entry.stats.photos} фото`,
      run: () => void openProject(entry.id),
    })),
    ...ready.slice(0, 30).map((item) => ({
      id: `frame-${item.analysis_id}`,
      label: item.source_name,
      group: "Кадр",
      hint: `${item.series_name} · ${item.summary?.findings ?? 0} находок`,
      run: () => void openAnalysis(item.analysis_id!),
    })),
    ...(paletteResults?.frames || []).map((frame) => ({
      id: `search-${frame.analysis_id}`,
      label: frame.source_name || frame.analysis_id,
      group: "Архив",
      hint: `${frame.category} · ${frame.project_name || frame.source_id}`,
      run: () => {
        if (frame.project_id && frame.project_id !== project?.id) {
          void openProject(frame.project_id).then(() => openAnalysis(frame.analysis_id));
        } else {
          void openAnalysis(frame.analysis_id);
        }
      },
    })),
    ...(paletteResults?.documents || []).map((document) => ({
      id: `doc-${document.doc_id}`,
      label: document.title,
      group: "Документы",
      hint: document.kind === "report" ? "отчёт" : document.kind === "annotation" ? "разметка" : document.kind,
      run: () => window.open(document.url, "_blank", "noopener"),
    })),
    {
      id: "action-new-project",
      label: "Создать проект",
      group: "Действие",
      run: () => {
        setTab("projects");
        setShowProjectForm(true);
      },
    },
    {
      id: "action-demo",
      label: "Открыть демонстрационный проект",
      group: "Действие",
      run: () => {
        getDemoPreview("objects").then(setProject).catch((exc) => setError(String(exc)));
      },
    },
    {
      id: "action-health",
      label: "Health Center",
      group: "Действие",
      hint: "диагностика и бэкапы",
      run: () => setHealthOpen(true),
    },
  ];

  const primaryAction =
    section === "home"
      ? { label: t("home.newProject"), run: () => { setTab("projects"); setShowProjectForm(true); } }
      : section === "projects"
        ? {
            label: project ? t("home.import") : t("home.newProject"),
            run: () => {
              if (project) setShowSeriesForm(true);
              else setShowProjectForm(true);
            },
          }
        : section === "materials"
          ? { label: t("materials.import"), run: () => (project ? setTab("import") : goSection("projects")) }
          : section === "reports"
            ? { label: t("reports.new"), run: () => { setReportView("create"); window.scrollTo({ top: 0, behavior: "instant" }); } }
            : null;

  return (
    <main className={`workspace app-workspace role-${role}${tab === "projects" && view === "review" ? " is-reviewing" : ""}`} id="workspace-main">
      <div className={`app-frame${navCollapsed ? " is-collapsed" : ""}${navOpen ? " is-nav-open" : ""}`}>
        {navOpen ? (
          <button className="nav-scrim" type="button" aria-label={t("common.close")} onClick={() => setNavOpen(false)} />
        ) : null}
        <aside className="side-nav" aria-label={t("nav.menu")}>
          <div className="side-brand">
            <button className="brand" onClick={() => (onNavigate ? onNavigate("/") : goSection("home"))} aria-label="KARDON, на главную">
              <span className="brand-mark" aria-hidden="true" />
              <span className="brand-word">KARDON</span>
            </button>
            <button
              className="icon-button collapse-button"
              type="button"
              aria-label={navCollapsed ? t("nav.expand") : t("nav.collapse")}
              onClick={() => setNavCollapsed((value) => !value)}
            >
              {navCollapsed ? "›" : "‹"}
            </button>
          </div>

          <nav className="side-groups">
            {(["work", "system"] as const).map((group) => (
              <div className="side-group" key={group}>
                <span className="side-group-label">{t(group === "work" ? "nav.group.work" : "nav.group.system")}</span>
                {NAV.filter((entry) => entry.group === group).map((entry) => (
                  <button
                    key={entry.id}
                    type="button"
                    className={`side-link${section === entry.id ? " is-active" : ""}`}
                    aria-current={section === entry.id ? "page" : undefined}
                    onClick={() => goSection(entry.id)}
                    title={t(entry.label)}
                  >
                    <span className={`side-icon is-${entry.id}`} aria-hidden="true" />
                    <span>{t(entry.label)}</span>
                    {entry.id === "diagnostics" && diagnostics?.recovery.interrupted ? (
                      <em className="side-badge">{diagnostics.recovery.interrupted}</em>
                    ) : null}
                  </button>
                ))}
              </div>
            ))}
          </nav>

          <nav className="side-routes" aria-label="Переходы между разделами">
            <span className="side-group-label">Переходы</span>
            <button className="side-link" type="button" onClick={() => onNavigate?.("/agro")}>
              <span className="side-dot" aria-hidden="true" />Агро-план
            </button>
            <button className="side-link" type="button" onClick={() => onNavigate?.("/app")}>
              <span className="side-dot" aria-hidden="true" />Анализатор
            </button>
            <button className="side-link" type="button" onClick={() => onNavigate?.("/documents")}>
              <span className="side-dot" aria-hidden="true" />Документы
            </button>
            <button className="side-link" type="button" onClick={() => onNavigate?.("/console")}>
              <span className="side-dot" aria-hidden="true" />Пульт · симуляция
            </button>
            <button className="side-link" type="button" onClick={() => onNavigate?.("/")}>
              <span className="side-dot" aria-hidden="true" />На главную
            </button>
          </nav>

          <div className="side-foot">
            <button className="side-status" type="button" onClick={() => (updateInfo?.available ? goToUpdate() : setHealthOpen(true))}>
              <span className={`status-dot ${updateInfo?.available ? "is-new" : "is-ok"}`} aria-hidden="true" />
              <span>
                <b>KARDON {diagnostics?.app.version || "1.3.0"}</b>
                <em>{updateInfo?.available ? `${t("updates.available")} ${updateInfo.version}` : t("app.local")}</em>
              </span>
            </button>
          </div>
        </aside>

        <div className="app-body">
          <header className="topbar">
            <div className="topbar-left">
              <button className="icon-button menu-button" type="button" aria-label={t("nav.menu")} onClick={() => setNavOpen(true)}>
                ☰
              </button>
              <div className="breadcrumb">
                <span>{sectionTitle}</span>
                {project && section !== "home" ? (
                  <>
                    <i aria-hidden="true">/</i>
                    <b>{project.name}</b>
                  </>
                ) : null}
              </div>
            </div>
            <div className="topbar-actions">
              <button className="search-trigger" type="button" onClick={() => setPaletteOpen(true)} aria-label={t("common.search")}>
                <span aria-hidden="true">⌕</span>
                <span className="search-trigger-text">{t("common.search")}</span>
                <kbd>Ctrl K</kbd>
              </button>
              {primaryAction ? (
                <button className="btn topbar-primary" type="button" onClick={primaryAction.run}>
                  {primaryAction.label}
                </button>
              ) : null}
              <button
                className={`icon-button notification-button${updateInfo?.available ? " has-dot" : ""}`}
                type="button"
                aria-label={t("updates.title")}
                onClick={goToUpdate}
              >
                <span aria-hidden="true">◔</span>
              </button>
            </div>
          </header>

          {updateInfo?.available && !updateDismissed ? (
            <div className="update-banner" role="status">
              <div>
                <b>{t("updates.available")} {updateInfo.version}</b>
                <span>{t("updates.signature")}</span>
              </div>
              <div className="update-banner-actions">
                <button className="btn small" type="button" onClick={goToUpdate}>{t("updates.install")}</button>
                <button className="link" type="button" onClick={() => { remindLater(); setUpdateDismissed(true); }}>
                  {t("updates.later")}
                </button>
              </div>
            </div>
          ) : null}

          <div className="workspace-content">
        {error && (
          <p className="workspace-alert" role="alert">
            {error}
            <button type="button" onClick={() => setError("")}>{t("common.close")}</button>
          </p>
        )}

        {tab === "home" && (
          <HomeDashboard
            projects={projects}
            recent={recentProjects}
            reports={reportHistory}
            diagnostics={diagnostics}
            onOpenProject={(id) => void openProjectWithView(id, "photos")}
            onReviewProject={(id) => void openProjectWithView(id, "review")}
            onNewProject={() => { setTab("projects"); setShowProjectForm(true); }}
            onDemo={() => {
              getDemoPreview("objects")
                .then((preview) => { setProject(preview); rememberProject(preview.id); setTab("projects"); })
                .catch((exc) => setError(String(exc)));
            }}
            onReports={() => { setTab("reports"); setReportView("history"); }}
          />
        )}

        {tab === "tools" && (
          <section className="tools-hub" aria-labelledby="tools-title">
            <header className="section-heading">
              <div>
                <h1 id="tools-title">{t("tools.title")}</h1>
                <p>{t("home.subtitle")}</p>
              </div>
            </header>
            <div className="tool-grid">
              <button className="tool-card" onClick={() => setTab("compare")}>
                <span className="tool-icon" aria-hidden="true">◫</span>
                <b>{t("tools.compare")}</b>
                <span>{t("tools.compareHint")}</span>
              </button>
              <button className="tool-card" onClick={() => setTab("map")} disabled={!project}>
                <span className="tool-icon" aria-hidden="true">◎</span>
                <b>{t("tools.map")}</b>
                <span>{t("tools.mapHint")}</span>
              </button>
              <button className="tool-card" onClick={() => setTab("studio")} disabled={!project}>
                <span className="tool-icon" aria-hidden="true">◇</span>
                <b>{t("tools.studio")}</b>
                <span>{t("tools.studioHint")}</span>
              </button>
            </div>
          </section>
        )}

        {section === "materials" && (
          <nav className="materials-subnav" aria-label={t("materials.title")}>
            <button className={tab === "projects" && view === "photos" ? "is-active" : ""} onClick={() => { setTab("projects"); setView("photos"); }}>
              {t("materials.archive")}<span className="count">{ready.length}</span>
            </button>
            <button className={tab === "projects" && view === "review" ? "is-active" : ""} onClick={() => { setTab("projects"); setView("review"); }} disabled={!project}>
              {t("materials.review")}<span className="count">{Math.max(0, totalFindings(ready) - reviewedCount(ready))}</span>
            </button>
            <button className={tab === "analysis" ? "is-active" : ""} onClick={() => setTab("analysis")} disabled={!project}>
              {t("materials.analysis")}
            </button>
            <button className={tab === "annotate" ? "is-active" : ""} onClick={() => setTab("annotate")} disabled={!project}>
              {t("materials.annotate")}
            </button>
            <button className={tab === "import" ? "is-active" : ""} onClick={() => setTab("import")} disabled={!project}>
              {t("materials.import")}
            </button>
            <button className={tab === "queue" ? "is-active" : ""} onClick={() => setTab("queue")}>
              {t("materials.queue")}
            </button>
          </nav>
        )}

        {section === "materials" && !project && (
          <section className="workspace-empty">
            <h2>{t("materials.empty")}</h2>
            <p>{t("materials.emptyHint")}</p>
            <button className="btn" onClick={() => goSection("projects")}>{t("materials.choose")}</button>
          </section>
        )}

        {project?.is_demo && !project.is_copy && tab === "projects" && (
          <div className="demo-banner">
            <p>
              Это общий пример. Для проверки находок создайте рабочую копию.
            </p>
            <button className="btn" disabled={busy} onClick={() => void startCopy()}>
              Создать рабочую копию
            </button>
          </div>
        )}

        {tab === "projects" && !project && (
          <section className="workspace-section" aria-labelledby="projects-title">
            <div className="workspace-section-head">
              <h2 id="projects-title">Проекты</h2>
              <button className="btn" onClick={() => setShowProjectForm((value) => !value)}>Новый проект</button>
            </div>
            <Onboarding
              onDemo={() => {
                getDemoPreview()
                  .then((preview) => {
                    setProject(preview);
                    rememberProject(preview.id);
                  })
                  .catch((exc) => setError(String(exc)));
              }}
              onNewProject={() => setShowProjectForm(true)}
            />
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
                <p>Создайте проект или откройте демонстрационный пример с главной.</p>
                <div className="workspace-actions">
                  <button className="btn" onClick={() => setShowProjectForm(true)}>Создать проект</button>
                  <button className="btn ghost" onClick={() => getDemoPreview().then(setProject)}>Открыть пример</button>
                </div>
              </div>
            ) : (
              <div className="workspace-projects">
                {orderedProjects.map((entry) => (
                  <button key={entry.id} className="workspace-project" onClick={() => void openProject(entry.id)}>
                    <span className="mono">
                      {recentProjects.includes(entry.id) ? "Недавний · " : ""}
                      {entry.is_copy ? "Рабочая копия" : entry.is_demo ? "Пример" : `${entry.series_count} серии`}
                    </span>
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
                {section === "projects" ? (
                  <button className="link-back" onClick={() => { setProject(null); setAnalysis(null); }}>← Все проекты</button>
                ) : null}
                <h2 id="project-title" className={section === "materials" ? "visually-hidden" : ""}>{view === "overview" ? "Обзор проекта" : view === "photos" ? "Снимки" : "На проверке"}</h2>
              </div>
              <div className="workspace-actions">
                {project.is_copy && <span className="mono workspace-note">Рабочая копия</span>}
                {view === "overview" && <button className="btn" onClick={() => setShowSeriesForm((value) => !value)}>Новая серия</button>}
                {view === "review" && firstOpen && (
                  <button className="btn" onClick={() => void openReview(firstOpen, openIndex(firstOpen))}>Продолжить проверку</button>
                )}
              </div>
            </div>

            {section === "projects" && (
              <nav className="project-subnav" aria-label="Разделы проекта">
                <button className={view === "overview" ? "is-active" : ""} onClick={() => setView("overview")}>Обзор</button>
                <button className={view === "photos" ? "is-active" : ""} onClick={() => setView("photos")}>
                  Снимки<span className="count">{ready.length}</span>
                </button>
                <button className={view === "review" ? "is-active" : ""} onClick={() => setView("review")}>
                  На проверке<span className="count">{totalFindings(ready) - reviewedCount(ready)}</span>
                </button>
              </nav>
            )}

            {showSeriesForm && view === "overview" && (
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
                    placeholder="Повторный осмотр в июле"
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
                <label>
                  Режим
                  <select
                    value={newSeries.mode}
                    onChange={(event) => setNewSeries({ ...newSeries, mode: event.target.value })}
                  >
                    <option value="objects">Люди и транспорт</option>
                    <option value="fire">Дым и огонь</option>
                    <option value="vegetation">Растительность</option>
                  </select>
                </label>
                <label>
                  Место / источник
                  <input
                    value={newSeries.location}
                    onChange={(event) => setNewSeries({ ...newSeries, location: event.target.value })}
                    placeholder="Порламар / SD-карта"
                  />
                </label>
                <button className="btn" disabled={busy}>Добавить серию</button>
              </form>
            )}

            {view === "overview" && (
              <div className="project-overview">
                <div className="project-next">
                  <h3>{firstOpen ? "Находки на проверке" : "Все находки проверены"}</h3>
                  <p>
                    {firstOpen
                      ? `Следующий кадр — «${firstOpen.source_name}» из серии «${firstOpen.series_name}».`
                      : "Можно собрать отчёт или добавить новую серию снимков."}
                  </p>
                  {firstOpen ? (
                    <button className="btn" onClick={() => void openReview(firstOpen, openIndex(firstOpen))}>
                      Продолжить проверку
                    </button>
                  ) : (
                    <button className="btn" onClick={() => setTab("reports")}>Перейти к отчёту</button>
                  )}
                </div>
                <div className="workspace-stats">
                  <div><b>{project.stats.photos}</b><span>фото</span></div>
                  <div><b>{project.stats.ready}</b><span>готово</span></div>
                  <div><b>{project.stats.waiting}</b><span>в очереди</span></div>
                  <div><b>{project.stats.errors}</b><span>ошибок</span></div>
                  <div><b>{project.stats.findings}</b><span>находок</span></div>
                  <div><b>{project.stats.pending_review}</b><span>ждут проверки</span></div>
                </div>
                <div className="workspace-series">
                  {project.series.map((series) => (
                    <article key={series.id} className="workspace-series-card">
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
                        {series.errors > 0 && <span className="workspace-note">{series.errors} с ошибкой</span>}
                      </div>
                      {series.items.length === 0 ? (
                        <p className="workspace-note">Снимков пока нет. Перетащите пачку или выберите файлы.</p>
                      ) : (
                        <ul className="workspace-items">
                          {series.items.map((item) => (
                            <li key={item.id}>
                              <div className="workspace-thumb">
                                {item.summary?.image_url ? (
                        <LazyImage src={item.summary.thumb_url || item.summary.image_url} />
                      ) : null}
                              </div>
                              <div className="workspace-item-body">
                                <b>{item.source_name}</b>
                                <span className={statusClass(item.status)}>{STATUS_RU[item.status]}</span>
                                {item.status === "ready" && item.analysis_id ? (
                                  <button className="link" onClick={() => void openAnalysis(item.analysis_id as string)}>Открыть кадр</button>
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
              </div>
            )}

            {view === "photos" && (
              <div className="photos-toolbar">
                <div className="photos-filter-row">
                  <label>
                    Серия
                    <select value={filterSeries} onChange={(event) => setFilterSeries(event.target.value)}>
                      <option value="all">Все серии</option>
                      {project.series.map((series) => (
                        <option key={series.id} value={series.id}>{series.name}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Класс
                    <select value={filterClass} onChange={(event) => setFilterClass(event.target.value)}>
                      <option value="all">Все классы</option>
                      <option value="person">Человек</option>
                      <option value="car">Автомобиль</option>
                      <option value="truck">Грузовик</option>
                      <option value="bus">Автобус</option>
                      <option value="motorcycle">Мотоцикл</option>
                      <option value="bicycle">Велосипед</option>
                    </select>
                  </label>
                  <label>
                    Проверка
                    <select value={filterReview} onChange={(event) => setFilterReview(event.target.value)}>
                      <option value="all">Любая</option>
                      <option value="pending">Есть открытые</option>
                      <option value="reviewed">Есть решения</option>
                      <option value="empty">Без находок</option>
                    </select>
                  </label>
                  <span className="mono workspace-note">Кадров: {filtered.length} · окно прокрутки</span>
                </div>
                <div className="photos-saved">
                  {filters.map((filter) => (
                    <span key={filter.id} className="photos-saved">
                      <button className="chip" onClick={() => applyFilter(filter)}>{filter.name}</button>
                      <button className="chip chip-remove" aria-label={`Удалить фильтр ${filter.name}`} onClick={() => void removeFilter(filter.id)}>×</button>
                    </span>
                  ))}
                  <input
                    className="filter-name"
                    placeholder="Название фильтра"
                    value={filterName}
                    onChange={(event) => setFilterName(event.target.value)}
                  />
                  <button className="chip" disabled={!filterName.trim()} onClick={() => void saveCurrentFilter()}>Сохранить фильтр</button>
                </div>
                {filterSeries !== "all" && (
                  <div className="workspace-actions">
                    <button className="btn ghost" type="button" disabled={cullingBusy} onClick={() => void runCulling(filterSeries)}>
                      {cullingBusy ? "Считаю…" : "Умный отбор"}
                    </button>
                    {culling && (
                      <span className="mono workspace-note">
                        оставить {culling.counts.keep} · проверить {culling.counts.review} · отсеять {culling.counts.reject}
                      </span>
                    )}
                    {culling && <button className="chip" type="button" onClick={() => setCulling(null)}>Скрыть</button>}
                  </div>
                )}
                {culling && (
                  <div className="culling-report">
                    <p className="workspace-note">
                      {culling.note} Дубли определяются по dHash, качество — по резкости и экспозиции.
                    </p>
                    <ul className="workspace-queue">
                      {culling.items
                        .filter((item) => item.decision !== "keep")
                        .slice(0, 12)
                        .map((item) => (
                          <li key={item.id}>
                            <div>
                              <b>{item.source_name}</b>
                              <span className="mono">
                                {item.flags.join(" · ") || "проверить"}
                                {item.duplicate_of ? ` · дубль ${item.duplicate_of.slice(0, 10)}` : ""}
                              </span>
                              {item.advice && <span className="workspace-note">{item.advice}</span>}
                            </div>
                            <span className={item.decision === "reject" ? "workspace-note" : "status-ok"}>
                              {item.decision === "reject" ? "отсеять" : "проверить"}
                            </span>
                            {item.analysis_id && (
                              <button className="link" type="button" onClick={() => void openAnalysis(item.analysis_id)}>
                                Открыть
                              </button>
                            )}
                          </li>
                        ))}
                    </ul>
                  </div>
                )}
                {selected.length > 0 && (
                  <div className="workspace-actions">
                    <span className="mono">Выбрано кадров: {selected.length}</span>
                    <button className="btn" onClick={() => { setTab("reports"); setView("overview"); }}>Добавить в отчёт</button>
                    <button className="btn ghost" onClick={() => setSelected([])}>Снять выбор</button>
                  </div>
                )}
                <VirtualGrid
                  items={filtered}
                  itemKey={(item) => item.id}
                  itemHeight={322}
                  minColumnWidth={252}
                  maxHeight="64vh"
                  className="photos-virtual"
                  ariaLabel="Кадры проекта"
                  empty={<div className="workspace-empty"><h3>Ничего не найдено</h3><p>Измените фильтры или сохраните новый набор.</p></div>}
                  renderItem={(item) => (
                    <article className={`photos-card${selected.includes(item.analysis_id as string) ? " is-selected" : ""}`}>
                      <input
                        className="photos-check"
                        type="checkbox"
                        checked={selected.includes(item.analysis_id as string)}
                        aria-label={`Выбрать ${item.source_name}`}
                        onChange={() => toggleSelected(item.analysis_id as string)}
                      />
                      {item.summary?.image_url ? (
                        <LazyImage src={item.summary.thumb_url || item.summary.image_url} />
                      ) : null}
                      <b>{item.source_name}</b>
                      <footer>
                        <span>{item.series_name}</span>
                        <span>{item.summary?.findings || 0} находок</span>
                        <span>{Object.keys(item.reviews || {}).length} проверено</span>
                      </footer>
                      <div className="workspace-item-body">
                        <button className="link" onClick={() => void openReview(item, openIndex(item))}>Проверить</button>
                        <button className="link" onClick={() => void openAnalysis(item.analysis_id as string)}>В анализатор</button>
                      </div>
                    </article>
                  )}
                />
              </div>
            )}

            {view === "review" && (
              <ReviewDesk
                key={analysis?.analysis_id || "empty"}
                items={reviewItems}
                active={analysis}
                reviews={reviews}
                initialIndex={initialIndex}
                saveState={saveState}
                canUndo={Object.keys(reviews).length > 0}
                onOpen={(item, index) => void openReview(item, index ?? null)}
                onReview={(index, decision, note) => void decide(index, decision, note)}
                onUndo={() => void undo()}
              />
            )}
          </section>
        )}

        {tab === "analysis" && (
          <section className="workspace-section" aria-labelledby="analysis-title">
            <h2 id="analysis-title" className="visually-hidden">Проверка находок</h2>
            {analysis ? (
              <>
                <button className="link-back" onClick={() => setAnalysis(null)}>← К списку кадров</button>
                {analysis.category === "objects" ? (
                  <ObjectWorkspace
                    analysis={analysis}
                    source={analysis.source_id}
                    onReset={() => setAnalysis(null)}
                    reviews={reviews}
                    onReview={(index, decision) => void decide(index, decision, "")}
                  />
                ) : (
                  <ResultView
                    analysis={analysis}
                    source={analysis.source_id}
                    onReset={() => setAnalysis(null)}
                  />
                )}
                <div className="workspace-section model-compare">
                  <div className="workspace-section-head">
                    <div>
                      <h3>Сравнение детекторов</h3>
                      <p className="workspace-note">Один кадр, два детектора: время, уверенность и находки. Результат не записывается в архив.</p>
                    </div>
                    <button
                      className="btn ghost"
                      type="button"
                      disabled={compareBusy}
                      onClick={() => void runModelCompare(analysis.analysis_id)}
                    >
                      {compareBusy ? "Считаю…" : "Сравнить детекторы"}
                    </button>
                  </div>
                  {modelCompare && (
                    <ul className="compare-runs">
                      {modelCompare.runs.map((run) => (
                        <li key={run.key} className={run.ok ? "" : "is-warn"}>
                          <b>{run.title}</b>
                          {run.ok ? (
                            <span className="mono">
                              {run.category} · {Math.round((run.confidence || 0) * 100)}% · {run.detections?.length || 0} находок · {run.ms} мс
                            </span>
                          ) : (
                            <span className="mono">недоступно: {run.reason || run.degraded}</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </>
            ) : (
              <div className="workspace-empty">
                <h3>Выберите кадр для анализа</h3>
                <p>Откройте готовый снимок из проекта — находки, рамки и решения хранятся в архиве.</p>
                {ready.length > 0 ? (
                  <div className="workspace-pick">
                    {ready.map((item) => (
                      <button key={item.id} onClick={() => void openAnalysis(item.analysis_id as string)}>
                        {item.summary?.image_url ? (
                        <LazyImage src={item.summary.thumb_url || item.summary.image_url} />
                      ) : null}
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

        {tab === "annotate" && (
          <AnnotationStudio
            ready={ready}
            initialAnalysisId={analysis?.analysis_id || null}
            onNotice={setSaveState}
          />
        )}

        {tab === "queue" && (
          <section className="workspace-section" aria-labelledby="queue-title">
            <div className="workspace-section-head">
              <div>
                <h2 id="queue-title">Очередь</h2>
                <p>Состояния сохраняются в базе. После перезагрузки видно фактический результат.</p>
              </div>
              <button className="btn ghost" onClick={() => getQueue(project?.id).then((data) => setQueue(data.items))}>Обновить</button>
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
                <p>Выберите два снимка, чтобы рассмотреть их рядом.</p>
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
                          <option
                            key={item.analysis_id}
                            value={item.analysis_id as string}
                            disabled={item.analysis_id === compare[1 - slot]}
                          >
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
                        <span className="mono">
                          {project?.series.find((series) => series.id === item.series_id)?.captured_at || "Дата съёмки не указана"} · {item.series_name}
                        </span>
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
                        setTemplateId("");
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

        {tab === "import" && (
          project ? (
            <ImportPanel project={project} onRefresh={refreshProject} />
          ) : (
            <section className="workspace-section"><div className="workspace-empty"><h3>Сначала выберите проект</h3></div></section>
          )
        )}

        {tab === "map" && (
          project ? (
            <MapPanel project={project} onRefresh={refreshProject} />
          ) : (
            <section className="workspace-section"><div className="workspace-empty"><h3>Сначала выберите проект</h3></div></section>
          )
        )}

        {tab === "studio" && (
          project ? (
            <StudioPanel project={project} analysis={analysis} onRefresh={refreshProject} />
          ) : (
            <section className="workspace-section"><div className="workspace-empty"><h3>Сначала выберите проект</h3></div></section>
          )
        )}

        {tab === "reports" && (
          <section className="workspace-section" aria-labelledby="reports-title">
            <div className="workspace-section-head">
              <div>
                <h2 id="reports-title">{t("reports.title")}</h2>
                <p>Шаблон задаёт структуру, порядок кадров и комментарии задаёте вы.</p>
              </div>
            </div>
            <nav className="section-subnav" aria-label={t("reports.title")}>
              <button className={reportView === "create" ? "is-active" : ""} onClick={() => setReportView("create")}>{t("reports.create")}</button>
              <button className={reportView === "history" ? "is-active" : ""} onClick={() => { setReportView("history"); void loadReportHistory(); }}>{t("reports.history")}</button>
            </nav>
            {reportView === "create" && (
              <>
            <div className="template-strip" role="group" aria-label="Шаблоны отчётов">
              {templates.map((template) => (
                <button
                  key={template.id}
                  className={`template-chip${templateId === template.id ? " is-active" : ""}`}
                  title={template.description}
                  onClick={() => {
                    setTemplateId(template.id);
                    if (template.payload.title) setReportTitle(template.payload.title);
                    if (template.payload.comparison && compared.length === 2) {
                      setSelected(compared.map((item) => item.analysis_id as string));
                    }
                  }}
                >
                  <b>{template.name}</b>
                  <span>{template.payload.comparison ? "Сравнение" : "Один осмотр"}</span>
                </button>
              ))}
            </div>
            <div className="workspace-template-save">
              <input value={templateName} onChange={(event) => setTemplateName(event.target.value)} placeholder="Название шаблона" />
              <button className="btn" type="button" onClick={() => void persistTemplate()}>Сохранить шаблон</button>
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
                        onChange={() => toggleSelected(item.analysis_id as string)}
                      />
                      {item.summary?.image_url ? (
                        <LazyImage src={item.summary.thumb_url || item.summary.image_url} />
                      ) : null}
                      <span>{item.source_name}</span>
                    </label>
                  ))}
                </div>
                <div className="workspace-report-form">
                  <p className="mono">ВЫБРАНО КАДРОВ: {selected.length}</p>
                  {selectedItems.length > 0 && (
                    <DndContext
                      sensors={sensors}
                      collisionDetection={closestCenter}
                      modifiers={[restrictToVerticalAxis]}
                      onDragEnd={onDragEnd}
                    >
                      <SortableContext
                        items={selectedItems.map((item) => item.analysis_id as string)}
                        strategy={verticalListSortingStrategy}
                      >
                        <div className="report-order" aria-label="Порядок кадров">
                          {selectedItems.map((item, index) => (
                            <SortableFrameRow
                              key={item.analysis_id}
                              item={item}
                              index={index}
                              onMove={moveSelected}
                            />
                          ))}
                        </div>
                      </SortableContext>
                    </DndContext>
                  )}
                  <label>
                    Титул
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
                        <a href={report.pdf_url}>PDF для отправки</a>
                        <a href={report.csv_url}>CSV</a>
                        <a href={report.json_url}>JSON</a>
                        <a href={report.zip_url}>ZIP с оригиналами</a>
                        {report.signature_url ? <a href={report.signature_url}>Подпись .sig</a> : null}
                      </div>
                      <div className="workspace-report-actions">
                        <button className="btn" type="button" onClick={() => window.open(report.pdf_url, "_blank")}>Печать / PDF</button>
                        <button className="btn ghost" type="button" disabled={offlineBusy === report.pdf_url} onClick={() => void saveOffline(report.pdf_url, report.title)}>
                          {offlineBusy === report.pdf_url ? "Сохраняю…" : "Сохранить офлайн"}
                        </button>
                        <button className="btn" type="button" onClick={() => void checkReportSignature()}>Проверить подпись</button>
                      </div>
                      {signatureCheck ? (
                        <p className={signatureCheck.ok ? "studio-ok" : "studio-bad"}>
                          {signatureCheck.ok
                            ? `Подпись верна · SHA-256 ${signatureCheck.sha256?.slice(0, 16)}…`
                            : signatureCheck.reason || "Подпись неверна или PDF изменился."}
                        </p>
                      ) : null}
                      <object className="workspace-pdf" data={`${report.pdf_url}?inline=1`} type="application/pdf" aria-label="Предпросмотр PDF-отчёта">
                        <a href={report.pdf_url}>Открыть PDF</a>
                      </object>
                    </div>
                  )}
                </div>
              </div>
            )}
              </>
            )}

            {reportView === "history" && (
            <div className="report-history">
              <div className="workspace-section-head">
                <div>
                  <h3>{t("reports.history")}</h3>
                  <p className="workspace-note">Каждый сформированный отчёт сохраняется отдельной версией с подписью и файлами.</p>
                </div>
                <button className="btn ghost" type="button" onClick={() => void loadReportHistory()}>Обновить</button>
              </div>
              <ReportsVisualDiff reports={readyReports} />
              {reportHistory.length === 0 ? (
                <p className="workspace-note">Сформированных отчётов пока нет.</p>
              ) : (
                <>
                  <ul className="report-history-list">
                    {reportHistory.map((item) => (
                      <li key={item.report_id}>
                        <div>
                          <b>{item.title}</b>
                          <span className="workspace-note">
                            {shortDate(item.generated_at)} · {item.frames} кадров · {item.findings} находок
                            {item.signed ? " · подпись" : ""}
                          </span>
                        </div>
                        <div className="workspace-actions">
                          <a className="chip" href={item.pdf_url} target="_blank" rel="noreferrer">PDF</a>
                          <button className="chip" type="button" disabled={offlineBusy === item.pdf_url} onClick={() => void saveOffline(item.pdf_url, item.title)}>Офлайн</button>
                          <a className="chip" href={item.zip_url}>ZIP</a>
                          <a className="chip" href={item.json_url} target="_blank" rel="noreferrer">JSON</a>
                        </div>
                      </li>
                    ))}
                  </ul>
                  <div className="report-compare">
                    <label>
                      Версия A
                      <select value={reportHistoryA} onChange={(event) => setReportHistoryA(event.target.value)}>
                        <option value="">Выберите отчёт</option>
                        {reportHistory.map((item) => <option key={item.report_id} value={item.report_id}>{shortDate(item.generated_at)} · {item.title}</option>)}
                      </select>
                    </label>
                    <label>
                      Версия B
                      <select value={reportHistoryB} onChange={(event) => setReportHistoryB(event.target.value)}>
                        <option value="">Выберите отчёт</option>
                        {reportHistory.map((item) => <option key={item.report_id} value={item.report_id}>{shortDate(item.generated_at)} · {item.title}</option>)}
                      </select>
                    </label>
                    <button className="btn" type="button" disabled={!reportHistoryA || !reportHistoryB || reportHistoryA === reportHistoryB} onClick={() => void runReportCompare()}>Сравнить</button>
                  </div>
                  {reportDiff && (
                    <div className="report-diff">
                      <p className="workspace-note">{reportDiff.note}</p>
                      {reportDiff.changes.length === 0 ? (
                        <p>Состав и паспорт отчётов совпадают.</p>
                      ) : (
                        <ul>
                          {reportDiff.changes.map((change, index) => (
                            <li key={`${change.kind}-${index}`}>
                              <b>{change.label}</b>
                              <span className="mono">
                                {change.from !== undefined ? `${String(change.from)} → ${String(change.to ?? "")}` : change.value}
                              </span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </>
              )}
              <div className="offline-docs">
                <h3>Офлайн-копии</h3>
                <p className="workspace-note">Сохранённые PDF открываются без сети на этом компьютере или в установленном приложении.</p>
                {offlineDocs.length === 0 ? (
                  <p className="workspace-note">Пока ничего не сохранено.</p>
                ) : (
                  <ul className="report-history-list">
                    {offlineDocs.map((item) => (
                      <li key={item.url}>
                        <div>
                          <b>{item.title}</b>
                          <span className="workspace-note">{shortDate(item.saved_at)}</span>
                        </div>
                        <div className="workspace-actions">
                          <a className="chip" href={item.url} target="_blank" rel="noreferrer">Открыть</a>
                          <button className="chip" type="button" onClick={() => void forgetOffline(item.url)}>Удалить</button>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
            )}
          </section>
        )}

        {tab === "activity" && (
          <DiagnosticsPanel
            diagnostics={diagnostics}
            audit={audit}
            onOpenHealth={() => setHealthOpen(true)}
            onSupport={() => void makeSupportBundle()}
            supportBusy={supportBusy}
            notice={supportNotice}
          />
        )}

        {tab === "settings" && (
          <section className="workspace-section settings-section" aria-labelledby="settings-title">
            <header className="section-heading">
              <div>
                <h1 id="settings-title">{t("settings.title")}</h1>
                <p>{t("settings.orgHint")}</p>
              </div>
            </header>
            <nav className="section-subnav" aria-label={t("settings.title")}>
              {([
                ["organization", t("settings.organization")],
                ["interface", t("settings.interface")],
                ["updates", t("settings.updates")],
                ["backups", t("settings.backups")],
                ["extensions", t("settings.extensions")],
                ["models", t("settings.models")],
              ] as Array<[SettingsView, string]>).map(([id, label]) => (
                <button key={id} className={settingsView === id ? "is-active" : ""} onClick={() => setSettingsView(id)}>{label}</button>
              ))}
            </nav>

            {settingsView === "organization" && organization && (
              <div className="org-profile">
                <div className="workspace-section-head">
                  <div>
                    <h2>{t("settings.organization")}</h2>
                    <p>{t("settings.orgHint")}</p>
                  </div>
                  {organization.logo_url ? <img className="org-logo" src={organization.logo_url} alt="Логотип организации" /> : null}
                </div>
                <div className="org-grid">
                  <label>
                    Название
                    <input
                      value={organization.name}
                      onChange={(event) => setOrganization({ ...organization, name: event.target.value })}
                      placeholder="ООО «Северный мониторинг»"
                    />
                  </label>
                  <label>
                    Подразделение
                    <input
                      value={organization.unit}
                      onChange={(event) => setOrganization({ ...organization, unit: event.target.value })}
                      placeholder="Группа экологического обследования"
                    />
                  </label>
                  <label>
                    Подпись в отчёте
                    <input
                      value={organization.footer}
                      onChange={(event) => setOrganization({ ...organization, footer: event.target.value })}
                      placeholder="Материалы подготовлены для внутреннего использования"
                    />
                  </label>
                  <label>
                    Логотип PNG
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      onChange={(event) => {
                        const file = event.target.files?.[0];
                        if (!file) return;
                        if (file.size > 2 * 1024 * 1024) {
                          setError("Логотип больше 2 МБ.");
                          return;
                        }
                        const reader = new FileReader();
                        reader.onload = () => {
                          if (typeof reader.result === "string") void saveOrgProfile(organization, reader.result);
                        };
                        reader.readAsDataURL(file);
                        event.target.value = "";
                      }}
                    />
                  </label>
                </div>
                <div className="workspace-actions">
                  <button className="btn" type="button" disabled={organizationBusy} onClick={() => void saveOrgProfile(organization)}>
                    {organizationBusy ? "Сохраняю…" : "Сохранить профиль"}
                  </button>
                  {organization.logo_url && (
                    <button className="btn ghost" type="button" disabled={organizationBusy} onClick={() => void saveOrgProfile(organization, "")}>
                      Удалить логотип
                    </button>
                  )}
                </div>
              </div>
            )}

            {settingsView === "interface" && (
              <div className="settings-panel">
                <div className="section-heading">
                  <div>
                    <h2>{t("settings.interface")}</h2>
                    <p>{t("settings.languageHint")}</p>
                  </div>
                </div>
                <div className="settings-row">
                  <div>
                    <b>{t("settings.language")}</b>
                    <span>{t("settings.languageHint")}</span>
                  </div>
                  <div className="segmented" role="group" aria-label={t("settings.language")}>
                    <button className={lang === "ru" ? "is-active" : ""} onClick={() => setLang("ru")}>Русский</button>
                    <button className={lang === "en" ? "is-active" : ""} onClick={() => setLang("en")}>English</button>
                  </div>
                </div>
                <div className="settings-row">
                  <div>
                    <b>{t("settings.density")}</b>
                    <span>{t("settings.density.compact")} / {t("settings.density.comfortable")}</span>
                  </div>
                  <div className="segmented" role="group" aria-label={t("settings.density")}>
                    <button className={density === "comfortable" ? "is-active" : ""} onClick={() => setDensity("comfortable")}>{t("settings.density.comfortable")}</button>
                    <button className={density === "compact" ? "is-active" : ""} onClick={() => setDensity("compact")}>{t("settings.density.compact")}</button>
                  </div>
                </div>
                <div className="settings-row">
                  <div>
                    <b>{t("settings.role")}</b>
                    <span>{t("settings.roleHint")}</span>
                  </div>
                  <div className="segmented" role="group" aria-label={t("settings.role")}>
                    <button className={role === "operator" ? "is-active" : ""} onClick={() => setRole("operator")}>{t("settings.role.operator")}</button>
                    <button className={role === "expert" ? "is-active" : ""} onClick={() => setRole("expert")}>{t("settings.role.expert")}</button>
                  </div>
                </div>
                <div className="settings-row">
                  <div>
                    <b>{t("settings.shortcuts")}</b>
                    <span>{t("settings.shortcutsHint")}</span>
                  </div>
                  <kbd>Ctrl K</kbd>
                </div>
              </div>
            )}

            {settingsView === "updates" && <UpdatesPanel />}
            {settingsView === "backups" && <BackupsPanel />}
            {settingsView === "extensions" && <PluginsPanel projectId={project?.id} />}
            {settingsView === "models" && (
              <>
            <div className="workspace-section-head">
              <div>
                <h2>Модели</h2>
                <p>Локальные модели объектов и растительности. Прошлые результаты сохраняют паспорт модели, с которой получены.</p>
              </div>
            </div>
            {!models ? (
              <p className="workspace-note">Читаем реестр моделей…</p>
            ) : (
              <div className="models-list">
                {models.items.map((model) => (
                  <article key={model.key} className={`model-row${modelSelected(model) ? " is-selected" : ""}`}>
                    <div>
                      <h3>
                        {model.title}
                        <span className={`model-badge${model.present && model.verified ? " is-ok" : ""}`}>
                          {model.present && model.verified ? "доступна" : !model.present ? "нет весов" : "не проверена"}
                        </span>
                      </h3>
                      <p>{model.model_id} · {model.license} · {model.device.toUpperCase()}</p>
                      <p>
                        Классы: {model.classes.join(", ")}
                        {model.threshold != null ? ` · порог ${model.threshold}` : ""}
                      </p>
                      <p>
                        {model.runtime}
                        {model.latency_ms ? ` · ${Math.round(model.latency_ms)} мс/кадр` : ""}
                        {model.sha256 ? ` · SHA-256 ${model.sha256.slice(0, 12)}…` : ""}
                      </p>
                      {model.note && <p>{model.note}</p>}
                    </div>
                    {modelSelected(model) ? (
                      <span className="mono">Выбрана</span>
                    ) : (
                      <button
                        className="btn"
                        disabled={!model.present || !model.verified}
                        onClick={() => void chooseModel(model.key)}
                      >
                        Выбрать
                      </button>
                    )}
                  </article>
                ))}
              </div>
            )}
              </>
            )}
          </section>
        )}
      </div>
      </div>
      </div>

      <HealthCenter open={healthOpen} onClose={() => setHealthOpen(false)} />
      <CommandPalette
        open={paletteOpen}
        actions={paletteActions}
        onQuery={setPaletteQuery}
        onClose={() => {
          setPaletteOpen(false);
          setPaletteQuery("");
        }}
      />
    </main>
  );
}
