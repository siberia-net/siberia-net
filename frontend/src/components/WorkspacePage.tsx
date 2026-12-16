import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { getHealth, getSetupState } from "../lib/api";
import { pl, type BootInfo, type SearchHit } from "../lib/platformApi";
import { FirstRunSetup } from "./FirstRunSetup";
import { CommandPalette, type PaletteAction } from "./CommandPalette";
import { Icon, LoadingBlock, Notice, type IconName } from "../features/shared";
import type { PlatformCtx, PlatformSectionId } from "../features/platform/common";
import { LoginGate } from "../features/platform/GenesisPanels";

const FarmSection = lazy(() => import("../features/platform/FarmSection").then((module) => ({ default: module.FarmSection })));
const EquipmentSection = lazy(() => import("../features/platform/EquipmentSection").then((module) => ({ default: module.EquipmentSection })));
const LandSection = lazy(() => import("../features/platform/LandSection").then((module) => ({ default: module.LandSection })));
const ProductionSection = lazy(() => import("../features/platform/ProductionSection").then((module) => ({ default: module.ProductionSection })));
const MemorySection = lazy(() => import("../features/platform/MemorySection").then((module) => ({ default: module.MemorySection })));
const SettingsSection = lazy(() => import("../features/platform/SettingsSection").then((module) => ({ default: module.SettingsSection })));

const TerrainPanel = lazy(() => import("./TerrainPanel").then(({ TerrainPanel }) => ({ default: TerrainPanel })));

const NAV: Array<{ id: PlatformSectionId; label: string; icon: IconName; title: string }> = [
  { id: "farm", label: "Хозяйство", icon: "farm", title: "Хозяйство" },
  { id: "equipment", label: "Оборудование", icon: "equipment", title: "Оборудование" },
  { id: "land", label: "Земля", icon: "land", title: "Земля" },
  { id: "memory", label: "Память", icon: "memory", title: "Память" },
];
const ALIASES: Record<string, "farm" | "equipment" | "land" | "memory" | "settings"> = {
  overview: "farm",
  demos: "farm",
  production: "farm",
  analysis: "farm",
  biolab: "farm",
  tasks: "farm",
  plan: "farm",
  fields: "land",
  surveys: "land",
  reports: "memory",
  integrations: "settings",
  box: "settings",
};

type Route = { section: PlatformSectionId; tab: string; item: string; enterprise: string };

function normalizeSection(raw: string): PlatformSectionId {
  if (raw === "settings") return "settings";
  if (raw === "farm" || raw === "equipment" || raw === "land" || raw === "memory") return raw;
  return ALIASES[raw] || "farm";
}

function readRoute(): Route {
  const path = window.location.pathname.replace(/\/+$/, "");
  const params = new URLSearchParams(window.location.search);
  const enterprise = params.get("enterprise") || "";
  const item = params.get("item") || "";
  const rawTab = params.get("tab") || "";
  if (path === "/agro") return { section: "land", tab: "fields", item, enterprise };
  if (path === "/app") return { section: "farm", tab: "production", item: "", enterprise: "" };
  if (path === "/documents") return { section: "memory", tab: rawTab || "documents", item, enterprise: "" };
  if (path === "/console") return { section: "farm", tab: "", item: "", enterprise: "" };
  const raw = params.get("section") || "farm";
  const section = normalizeSection(raw);
  let tab = rawTab;
  if (raw === "production" || raw === "analysis" || raw === "biolab" || raw === "tasks" || raw === "plan") tab = "production";
  if (raw === "box") tab = "box";
  if (raw === "integrations") tab = "integrations";
  return { section, tab, item, enterprise };
}

function buildUrl(route: Route): string {
  const params = new URLSearchParams();
  if (route.section !== "farm") params.set("section", route.section);
  if (route.tab) params.set("tab", route.tab);
  if (route.item) params.set("item", route.item);
  if (route.enterprise) params.set("enterprise", route.enterprise);
  const q = params.toString();
  return `/workspace${q ? `?${q}` : ""}`;
}

export function WorkspacePage({ onNavigate }: { onNavigate?: (path: string) => void }) {
  const [boot, setBoot] = useState<BootInfo | null>(null);
  const [bootError, setBootError] = useState("");
  const [route, setRoute] = useState<Route>(readRoute);
  const [enterpriseId, setEnterpriseId] = useState("");
  const [version, setVersion] = useState("3.0");
  const [bumpCount, setBumpCount] = useState(0);
  const [setupOpen, setSetupOpen] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const [busyDemo, setBusyDemo] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState("");
  const [paletteHits, setPaletteHits] = useState<SearchHit[]>([]);
  const sessionToken = typeof window !== "undefined" ? window.localStorage.getItem("kardon:session") || "" : "";

  const reloadBoot = useCallback(async () => {
    try {
      const next = await pl.boot();
      setBoot(next);
      setBootError("");
      setEnterpriseId((current) => {
        const stored = window.localStorage.getItem("kardon:enterprise") || "";
        const preferred = route.enterprise || current || stored || next.default_enterprise_id;
        const valid = next.enterprises.some((item) => item.id === preferred) ? preferred : next.default_enterprise_id;
        return valid;
      });
    } catch (exc) {
      setBootError(exc instanceof Error ? exc.message : String(exc));
    }
  }, [route.enterprise]);

  useEffect(() => { void reloadBoot(); }, [reloadBoot]);
  useEffect(() => {
    getHealth().then((data) => setVersion(data.version || "3.0")).catch(() => undefined);
    getSetupState().then((state) => { if (state.needs_setup) setSetupOpen(true); }).catch(() => undefined);
  }, []);
  useEffect(() => { if (enterpriseId) window.localStorage.setItem("kardon:enterprise", enterpriseId); }, [enterpriseId]);

  useEffect(() => {
    const onPop = () => setRoute(readRoute());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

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

  useEffect(() => {
    if (!paletteOpen) { setPaletteQuery(""); setPaletteHits([]); return; }
    const query = paletteQuery.trim();
    if (!query || !enterpriseId) { setPaletteHits([]); return; }
    const timer = window.setTimeout(() => {
      pl.globalSearch(enterpriseId, query)
        .then((res) => setPaletteHits(res.items))
        .catch(() => setPaletteHits([]));
    }, 180);
    return () => window.clearTimeout(timer);
  }, [paletteOpen, paletteQuery, enterpriseId]);

  useEffect(() => {
    const meta = NAV.find((item) => item.id === route.section);
    document.title = `KARDON — ${meta?.title || "Настройки"}`;
  }, [route.section]);

  const go = useCallback((section: PlatformSectionId, params: { tab?: string; item?: string; enterprise?: string } = {}) => {
    let targetSection: PlatformSectionId = section;
    let targetTab = params.tab || "";
    if (section === "production") { targetSection = "farm"; targetTab = "production"; }
    else if (section === "integrations") { targetSection = "settings"; targetTab = "integrations"; }
    else if (section === "box") { targetSection = "settings"; targetTab = "box"; }
    const next: Route = { section: targetSection, tab: targetTab, item: params.item || "", enterprise: params.enterprise ?? enterpriseId };
    const url = buildUrl(next);
    const apply = () => {
      window.history.pushState({}, "", url);
      setRoute(next);
      setNavOpen(false);
      window.scrollTo({ top: 0, behavior: "instant" });
    };
    if (!document.startViewTransition) { apply(); return; }
    const transition = document.startViewTransition(apply);
    void transition.finished.catch(() => undefined);
  }, [enterpriseId]);

  const selectEnterprise = useCallback((id: string) => {
    setEnterpriseId(id);
    window.localStorage.setItem("kardon:enterprise", id);
    setRoute((current) => {
      const next = { ...current, enterprise: id };
      window.history.replaceState({}, "", buildUrl(next));
      return next;
    });
    setBumpCount((v) => v + 1);
  }, []);

  const openDemo = useCallback(async () => {
    setBusyDemo(true);
    try {
      let info = boot || await pl.boot();
      if (!info.demo_enterprise_id) {
        await pl.seedDemo();
        info = await pl.boot();
        setBoot(info);
      }
      const demoId = info.demo_enterprise_id || info.enterprises.find((item) => item.is_demo)?.id || "";
      if (demoId) {
        selectEnterprise(demoId);
        go("farm", { enterprise: demoId });
      }
    } finally { setBusyDemo(false); }
  }, [boot, go, selectEnterprise]);

  const ctx: PlatformCtx = useMemo(() => ({
    enterpriseId,
    enterprise: boot?.enterprises.find((item) => item.id === enterpriseId) || null,
    enterprises: boot?.enterprises || [],
    section: route.section,
    tab: route.tab,
    item: route.item,
    setEnterpriseId: selectEnterprise,
    reloadBoot,
    openDemo,
    go,
    bump: () => setBumpCount((value) => value + 1),
    version: bumpCount,
  }), [enterpriseId, boot, route.section, route.tab, route.item, selectEnterprise, reloadBoot, openDemo, go, bumpCount]);

  if (!boot && !bootError) {
    return <main className="k2-shell pf-app"><div className="pf-boot"><LoadingBlock label="Открываем платформу хозяйства…" /></div></main>;
  }
  if (bootError && !boot) {
    return <main className="k2-shell pf-app"><div className="pf-boot"><Notice tone="error" action={<button type="button" className="pf-btn" onClick={() => void reloadBoot()}>Повторить</button>}>{bootError}</Notice></div></main>;
  }
  if (boot?.auth?.enabled && !sessionToken) {
    return <main className="k2-shell pf-app"><LoginGate boot={boot} onReady={async () => { await reloadBoot(); setBumpCount((value) => value + 1); }} /></main>;
  }

  const profileKey = ctx.enterprise?.profile || "mixed";
  const allowedSections = new Set<string>(boot?.profiles?.[profileKey]?.sections || [...NAV.map((item) => item.id), "production", "integrations"]);
  const visibleNav = NAV.filter((item) => allowedSections.has(item.id) || (item.id === "farm" && allowedSections.has("production")));
  const demoEnterprise = boot?.enterprises.find((item) => item.is_demo);
  const workspace = boot?.enterprises.find((item) => !item.is_demo);
  const paletteActions: PaletteAction[] = paletteQuery.trim()
    ? paletteHits.map((hit) => ({
        id: `${hit.type}-${hit.id}`,
        label: hit.title,
        group: hit.type_label,
        hint: hit.subtitle,
        run: () => go(hit.section as PlatformSectionId, { tab: hit.tab, item: hit.item }),
      }))
    : [
        ...visibleNav.map((item) => ({ id: `nav-${item.id}`, label: item.label, group: "Раздел", hint: "перейти", run: () => go(item.id) })),
        ...(visibleNav.some((item) => item.id === "farm") ? [{ id: "nav-production", label: "Производство", group: "Хозяйство", hint: "записи и диагностика", run: () => go("farm", { tab: "production" }) }] : []),
        { id: "nav-settings", label: "Настройки", group: "Раздел", run: () => go("settings") },
        { id: "new-memory", label: "Новая запись памяти", group: "Действие", run: () => go("memory", { tab: "entries", item: "" }) },
        ...(ctx.enterprise?.is_demo ? (workspace ? [{ id: "leave-demo", label: "Перейти в " + workspace.name, group: "Хозяйство", run: () => { selectEnterprise(workspace.id); go("farm", { enterprise: workspace.id }); } }] : []) : [{ id: "open-demo", label: "Открыть демо-хозяйство", group: "Демо", run: () => { void openDemo(); } }]),
      ];

  return (
    <main className="k2-shell pf-app" id="workspace-main">
      {navOpen ? <button type="button" className="pf-nav-scrim" aria-label="Закрыть меню" onClick={() => setNavOpen(false)} /> : null}
      <aside className={`pf-sidebar${navOpen ? " is-open" : ""}`} aria-label="Основная навигация">
        <div className="pf-brand-row">
          <button type="button" className="pf-brand" onClick={() => onNavigate ? onNavigate("/") : go("farm")} aria-label="KARDON — на главную">
            <span className="pf-brand-mark" aria-hidden="true"><Icon name="farm" size={18} /></span>
            <span><b>KARDON</b><small>операционная платформа хозяйства</small></span>
          </button>
          <button type="button" className="pf-icon-btn pf-side-close" aria-label="Закрыть меню" onClick={() => setNavOpen(false)}><Icon name="close" size={18} /></button>
        </div>

        <div className="pf-enterprise-switch">
          <span className="pf-side-label">Предприятие</span>
          <select value={enterpriseId} onChange={(event) => selectEnterprise(event.target.value)} aria-label="Выбор предприятия">
            {(boot?.enterprises || []).map((ent) => <option key={ent.id} value={ent.id}>{ent.is_demo ? "★ " : ""}{ent.name}</option>)}
          </select>
          <button type="button" className="pf-side-new" onClick={() => go("settings", { tab: "enterprise" })}>+ Новое хозяйство</button>
        </div>

        <nav className="pf-nav">
          {visibleNav.map((item) => (
            <button key={item.id} type="button" className={`pf-nav-item${route.section === item.id ? " is-active" : ""}`} aria-current={route.section === item.id ? "page" : undefined} onClick={() => go(item.id)}>
              <Icon name={item.icon} size={18} /><span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="pf-side-foot">
          {!ctx.enterprise?.is_demo && demoEnterprise ? (
            <button type="button" className="pf-nav-item" onClick={() => { selectEnterprise(demoEnterprise.id); go("farm", { enterprise: demoEnterprise.id }); }}>
              <Icon name="farm" size={18} /><span>Демо-хозяйство</span>
            </button>
          ) : null}
          {!demoEnterprise ? (
            <button type="button" className="pf-side-demo" disabled={busyDemo} onClick={() => void openDemo()}>{busyDemo ? "Готовим демо…" : "Открыть демо-хозяйство"}</button>
          ) : null}
          <button type="button" className={`pf-nav-item${route.section === "settings" ? " is-active" : ""}`} onClick={() => go("settings")}>
            <Icon name="settings" size={18} /><span>Настройки</span>
          </button>
          <div className="pf-side-meta"><span>KARDON {version}</span><span>{boot?.backend === "postgres" ? "PostgreSQL" : "SQLite"} · локально</span></div>
        </div>
      </aside>

      <div className="pf-main-shell">
        <header className="pf-topbar">
          <button type="button" className="pf-icon-btn pf-menu-btn" aria-label="Открыть меню" onClick={() => setNavOpen(true)}><Icon name="menu" size={20} /></button>
          <div className="pf-topbar-title">
            <span>{route.section === "farm" && route.tab === "production" ? "Хозяйство · Производство" : NAV.find((n) => n.id === route.section)?.label || "Настройки"}</span>
            {ctx.enterprise?.is_demo ? <em className="pf-demo-tag">учебные данные</em> : null}
          </div>
          <div className="pf-topbar-actions">
            <button type="button" className="pf-search-trigger" onClick={() => setPaletteOpen(true)} aria-label="Глобальный поиск" title="Глобальный поиск по KARDON">
              <Icon name="search" size={15} /><span>Найти…</span><kbd>Ctrl K</kbd>
            </button>
            {boot?.auth?.enabled ? <button type="button" className="pf-btn is-small is-ghost" onClick={() => { window.localStorage.removeItem("kardon:session"); window.location.reload(); }}>Выйти</button> : null}
          </div>
        </header>

        <div className="pf-content">
          {bootError ? <Notice tone="error" onClose={() => setBootError("")}>{bootError}</Notice> : null}
          {route.section === "land" && !ctx.enterprise?.is_demo ? (
            <nav className="pf-subnav" aria-label="Разделы земли">
              <button type="button" className={route.tab !== "terrain" ? "is-active" : ""} onClick={() => go("land")}>Поля и участки</button>
              <button type="button" className={route.tab === "terrain" ? "is-active" : ""} onClick={() => go("land", { tab: "terrain" })}>3D-съёмки</button>
            </nav>
          ) : null}
          {route.section === "farm" ? (
            <div className="pf-subnav" role="tablist" aria-label="Разделы хозяйства">
              <button type="button" role="tab" aria-selected={route.tab !== "production"} className={route.tab !== "production" ? "is-active" : ""} onClick={() => go("farm")}>Сводка</button>
              <button type="button" role="tab" aria-selected={route.tab === "production"} className={route.tab === "production" ? "is-active" : ""} onClick={() => go("farm", { tab: "production" })}>Производство</button>
            </div>
          ) : null}
          {!enterpriseId ? <LoadingBlock label="Выбираем предприятие…" /> : (
            <Suspense fallback={<LoadingBlock label="Открываем раздел…" />}>
              {route.section === "farm" ? (route.tab === "production" ? <ProductionSection ctx={ctx} embedded /> : <FarmSection ctx={ctx} />) : null}
              {route.section === "equipment" ? <EquipmentSection ctx={ctx} /> : null}
              {route.section === "land" ? (route.tab === "terrain" && !ctx.enterprise?.is_demo ? <section className="pf-view"><h1>3D-съёмки на этом устройстве</h1><p className="pf-muted">Общая библиотека для всех хозяйств на этом компьютере.</p><TerrainPanel /></section> : <LandSection ctx={ctx} />) : null}
              {route.section === "memory" ? <MemorySection ctx={ctx} /> : null}
              {route.section === "settings" ? <SettingsSection ctx={ctx} initialTab={route.tab} /> : null}
            </Suspense>
          )}
        </div>
      </div>

      <CommandPalette open={paletteOpen} actions={paletteActions} onClose={() => setPaletteOpen(false)} onQuery={(value) => setPaletteQuery(value)} />
      {setupOpen ? <FirstRunSetup force onClose={() => setSetupOpen(false)} onOpenDemos={() => { setSetupOpen(false); void openDemo(); }} /> : null}
    </main>
  );
}
