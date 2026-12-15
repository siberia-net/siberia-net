import { lazy, Suspense, useEffect, useMemo, useState, type ChangeEvent, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { ContourBand, LeafSpecimen } from "./ContourBand";
import { FieldMap } from "./FieldMap";
import "../styles/kardon/agro.css";

const LivingField = lazy(() => import("./LivingField").then((module) => ({ default: module.LivingField })));
import {
  agroExchangeUrl,
  agroExportUrl,
  agroReportUrl,
  agroServiceReportUrl,
  agroSummaryUrl,
  agroTrainingExportUrl,
  approveAgroPlan,
  addAgroService,
  askAgro,
  buildAgroPlan,
  createAgroEquipment,
  createAgroField,
  diagnoseBatch,
  diagnoseLeaf,
  getAgroEquipment,
  getAgroEconomics,
  getAgroExchanges,
  getAgroField,
  getAgroFields,
  getAgroHistory,
  getAgroModel,
  getAgroPlan,
  getAgroPlans,
  getAgroRole,
  getAgroService,
  getOneCStatus,
  previewAgroExchange,
  previewOneC,
  reviewObservation,
  searchAgroHistory,
  selectAgroModel,
  setAgroRole,
  type AgroComparison,
  type AgroDiagnosis,
  type AgroAnswer,
  type AgroBatchItem,
  type AgroEquipment,
  type AgroEconomics,
  type AgroExchangePreview,
  type AgroExchangeRecord,
  type AgroField,
  type AgroFieldRecord,
  type AgroModelInfo,
  type AgroObservation,
  type AgroPlan,
  type AgroPlanSummary,
  type AgroRole,
  type AgroServiceEntry,
  type OneCStatus,
} from "../lib/api";

const STRATEGY: Record<string, string> = {
  input: "Исходный порядок",
  cv: "По уверенности CV",
  ml: "По риску (эвристика)",
  aco: "Феромонный план",
};

const SERVICE_KIND: Record<string, string> = {
  maintenance: "ТО",
  repair: "Ремонт",
  inspection: "Осмотр",
};

type AgroTab = "overview" | "field" | "diagnosis" | "fleet" | "economics" | "reports";

const AGRO_TABS: { id: AgroTab; label: string; hint: string }[] = [
  { id: "overview", label: "Обзор", hint: "Карта секторов, план и утверждение" },
  { id: "field", label: "Поле", hint: "Паспорт поля и отчёт" },
  { id: "diagnosis", label: "Диагностика", hint: "Лист, пакетная проверка, вопрос по записям" },
  { id: "fleet", label: "Техника", hint: "Паспорта, журнал ТО, борта" },
  { id: "economics", label: "Экономика", hint: "Сценарий и фактические затраты" },
  { id: "reports", label: "Отчёты", hint: "PDF, последние планы, обмен с 1С" },
];

function TabPanel({
  id,
  active,
  children,
}: {
  id: AgroTab;
  active: boolean;
  children: ReactNode;
}) {
  return active ? (
    <div
      className="agro-tabpanel"
      role="tabpanel"
      id={`agro-panel-${id}`}
      aria-labelledby={`agro-tab-${id}`}
    >
      {children}
    </div>
  ) : null;
}

const MODEL_LABEL: Record<string, string> = {
  "plantvillage-mobilenetv3": "PlantVillage · лабораторная",
  "plantdoc-mobilenetv3": "PlantDoc v1 · полевая",
  "plantdoc-mobilenetv3-v2": "PlantDoc v2 · полевая",
};

function modelLabel(id: string): string {
  return MODEL_LABEL[id] ?? id;
}

const SKIP: Record<string, string> = {
  no_finding: "нет находки",
  review_multiple_findings: "нужна проверка",
  no_rule: "нет регламента",
  wind: "ветер выше нормы",
  drone_wind: "ветер борта",
  tank: "не хватает бака",
  no_worker: "нет борта",
  no_scout: "нет разведчика",
};

const DEFAULT_BUDGET = 48;
const DEFAULT_WIND = 6;

function pct(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function AgroPage({ onNavigate }: { onNavigate?: (path: string) => void }) {
  const [tab, setTab] = useState<AgroTab>("overview");
  const [field, setField] = useState<AgroField | null>(null);
  const [plan, setPlan] = useState<AgroPlan | null>(null);
  const [comparison, setComparison] = useState<AgroComparison[]>([]);
  const [budget, setBudget] = useState(DEFAULT_BUDGET);
  const [wind, setWind] = useState(DEFAULT_WIND);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [operator, setOperator] = useState("агроном");
  const [role, setRole] = useState<AgroRole>("operator");
  const [modelInfo, setModelInfo] = useState<AgroModelInfo | null>(null);
  const [leafFile, setLeafFile] = useState<File | null>(null);
  const [leafUrl, setLeafUrl] = useState("");
  const [live, setLive] = useState(false);

  useEffect(() => {
    setLive(window.matchMedia("(min-width: 960px) and (prefers-reduced-motion: no-preference)").matches);
  }, []);
  const [diagnosis, setDiagnosis] = useState<AgroDiagnosis | null>(null);
  const [diagBusy, setDiagBusy] = useState(false);
  const [diagError, setDiagError] = useState("");
  const [history, setHistory] = useState<AgroObservation[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<AgroObservation[] | null>(null);
  const [searchBusy, setSearchBusy] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [exchange, setExchange] = useState<AgroExchangePreview | null>(null);
  const [exchanges, setExchanges] = useState<AgroExchangeRecord[]>([]);
  const [exchangeError, setExchangeError] = useState("");
  const [oneC, setOneC] = useState<OneCStatus | null>(null);
  const [oneCPreview, setOneCPreview] = useState<{ rows: number; liters: number; issues: string[] } | null>(null);
  const [equipment, setEquipment] = useState<AgroEquipment[]>([]);
  const [showEquipmentForm, setShowEquipmentForm] = useState(false);
  const [eqName, setEqName] = useState("");
  const [eqKind, setEqKind] = useState("");
  const [eqSerial, setEqSerial] = useState("");
  const [eqYear, setEqYear] = useState("2020");
  const [eqHours, setEqHours] = useState("0");
  const [eqNext, setEqNext] = useState("");
  const [equipmentError, setEquipmentError] = useState("");
  const [serviceFor, setServiceFor] = useState("");
  const [serviceItems, setServiceItems] = useState<AgroServiceEntry[]>([]);
  const [serviceError, setServiceError] = useState("");
  const [serviceNotice, setServiceNotice] = useState("");
  const [serviceKind, setServiceKind] = useState<AgroServiceEntry["kind"]>("maintenance");
  const [serviceText, setServiceText] = useState("");
  const [serviceHours, setServiceHours] = useState("0");
  const [serviceCost, setServiceCost] = useState("0");
  const [serviceDate, setServiceDate] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<AgroAnswer | null>(null);
  const [askBusy, setAskBusy] = useState(false);
  const [askError, setAskError] = useState("");
  const [batchFiles, setBatchFiles] = useState<File[]>([]);
  const [batchItems, setBatchItems] = useState<AgroBatchItem[]>([]);
  const [batchBusy, setBatchBusy] = useState(false);
  const [batchError, setBatchError] = useState("");
  const [editingId, setEditingId] = useState("");
  const [editCrop, setEditCrop] = useState("");
  const [editDisease, setEditDisease] = useState("");
  const [plans, setPlans] = useState<AgroPlanSummary[]>([]);
  const [fields, setFields] = useState<AgroFieldRecord[]>([]);
  const [activeFieldId, setActiveFieldId] = useState("");
  const [showFieldForm, setShowFieldForm] = useState(false);
  const [newName, setNewName] = useState("");
  const [newCrop, setNewCrop] = useState("");
  const [newSeason, setNewSeason] = useState("2026");
  const [newArea, setNewArea] = useState("100");
  const [fieldError, setFieldError] = useState("");
  const [pricePerLiter, setPricePerLiter] = useState(1200);
  const [lossPerSector, setLossPerSector] = useState(15000);
  const [economics, setEconomics] = useState<AgroEconomics | null>(null);

  useEffect(() => {
    const sync = () => {
      const fromHash = window.location.hash.replace("#", "");
      if (AGRO_TABS.some((item) => item.id === fromHash)) {
        setTab(fromHash as AgroTab);
      }
    };
    sync();
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  function selectTab(next: AgroTab) {
    setTab(next);
    window.history.replaceState(null, "", `#${next}`);
  }

  function onTabKey(event: KeyboardEvent<HTMLButtonElement>) {
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const index = AGRO_TABS.findIndex((item) => item.id === tab);
    let next = index;
    if (event.key === "ArrowRight") next = (index + 1) % AGRO_TABS.length;
    if (event.key === "ArrowLeft") next = (index - 1 + AGRO_TABS.length) % AGRO_TABS.length;
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = AGRO_TABS.length - 1;
    selectTab(AGRO_TABS[next].id);
    document.getElementById(`agro-tab-${AGRO_TABS[next].id}`)?.focus();
  }

  useEffect(() => {
    getAgroModel()
      .then(setModelInfo)
      .catch(() => setModelInfo(null));
    getAgroFields()
      .then((data) => {
        setFields(data.items);
        setActiveFieldId((current) => current || data.items[0]?.field_id || "");
      })
      .catch(() => setFields([]));
    getAgroPlans(6)
      .then((data) => setPlans(data.items))
      .catch(() => setPlans([]));
    getAgroExchanges(6)
      .then((data) => setExchanges(data.items))
      .catch(() => setExchanges([]));
    getAgroEquipment()
      .then((data) => setEquipment(data.items))
      .catch(() => setEquipment([]));
    getAgroEconomics()
      .then(setEconomics)
      .catch(() => setEconomics(null));
    getAgroRole()
      .then((data) => setRole(data.role))
      .catch(() => setRole("operator"));
    getOneCStatus()
      .then(setOneC)
      .catch(() => setOneC(null));
  }, []);

  useEffect(() => {
    getAgroHistory(6, activeFieldId || undefined)
      .then((data) => setHistory(data.items))
      .catch(() => setHistory([]));
  }, [activeFieldId]);

  useEffect(() => {
    return () => {
      if (leafUrl) URL.revokeObjectURL(leafUrl);
    };
  }, [leafUrl]);

  useEffect(() => {
    let cancelled = false;
    getAgroField()
      .then((data) => {
        if (cancelled) return;
        setField(data.field);
        setComparison(data.comparison);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "Не удалось загрузить карту поля");
        }
      });
    getAgroPlans(1)
      .then((data) => {
        const latest = data.items[0];
        return latest ? getAgroPlan(latest.plan_id) : null;
      })
      .then((loaded) => {
        if (!cancelled && loaded) setPlan(loaded.plan);
      })
      .catch(() => undefined)
      .finally(() => {
        if (!cancelled) setBusy(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const taskBySector = useMemo(() => {
    const map = new Map<string, { kind: string; risk: number; drone: string }>();
    for (const task of plan?.tasks ?? []) {
      map.set(task.sector_id, { kind: task.kind, risk: task.risk, drone: task.drone_id });
    }
    return map;
  }, [plan]);

  const skippedCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const [key, reason] of Object.entries(plan?.skipped ?? {})) {
      if (key.startsWith("_")) continue;
      counts[reason] = (counts[reason] ?? 0) + 1;
    }
    return counts;
  }, [plan]);

  const visibleTasks = useMemo(() => {
    const tasks = plan?.tasks ?? [];
    const treats = tasks.filter((task) => task.kind === "treat");
    const scouts = tasks.filter((task) => task.kind === "scout");
    return [...treats.slice(0, 6), ...scouts.slice(0, 4)];
  }, [plan]);

  async function rebuild() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const data = await buildAgroPlan({ budget_l: budget, wind_ms: wind });
      setField(data.field);
      setPlan(data.plan);
      setComparison(data.comparison);
      setExchange(null);
      getAgroPlans(6)
        .then((items) => setPlans(items.items))
        .catch(() => undefined);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось построить план");
    } finally {
      setBusy(false);
    }
  }

  async function changeRole(next: AgroRole) {
    try {
      const data = await setAgroRole(next);
      setRole(data.role);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось сменить роль");
    }
  }

  async function confirm() {
    if (!plan) return;
    setBusy(true);
    setError("");
    try {
      const data = await approveAgroPlan(plan.plan_id, operator.trim() || "оператор");
      setPlan(data.plan);
      setNotice("План утверждён. Экспорт доступен.");
      getAgroPlans(6)
        .then((items) => setPlans(items.items))
        .catch(() => undefined);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не удалось утвердить план");
    } finally {
      setBusy(false);
    }
  }

  function pickLeaf(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setLeafFile(file);
    setLeafUrl(URL.createObjectURL(file));
    setDiagnosis(null);
    setDiagError("");
  }

  async function checkLeaf() {
    if (!leafFile) return;
    setDiagBusy(true);
    setDiagError("");
    try {
      const data = await diagnoseLeaf(leafFile, activeFieldId || undefined);
      setDiagnosis(data.diagnosis);
      getAgroHistory(6, activeFieldId || undefined)
        .then((items) => setHistory(items.items))
        .catch(() => undefined);
    } catch (reason) {
      setDiagError(reason instanceof Error ? reason.message : "Не удалось проверить фото");
    } finally {
      setDiagBusy(false);
    }
  }

  async function changeModel(id: string) {
    try {
      await selectAgroModel(id);
      const info = await getAgroModel();
      setModelInfo(info);
      setDiagnosis(null);
      setDiagError("");
    } catch (reason) {
      setDiagError(reason instanceof Error ? reason.message : "Не удалось выбрать модель");
    }
  }

  async function addEquipment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setEquipmentError("");
    const year = Number(eqYear);
    const hours = Number(eqHours.replace(",", "."));
    if (!eqName.trim() || !eqKind.trim()) {
      setEquipmentError("Укажите название и тип.");
      return;
    }
    try {
      const data = await createAgroEquipment({
        name: eqName.trim(),
        kind: eqKind.trim(),
        serial: eqSerial.trim(),
        year: Number.isFinite(year) ? year : 0,
        hours: Number.isFinite(hours) ? hours : 0,
        next_service: eqNext,
      });
      setEquipment((current) => [data.equipment, ...current]);
      setShowEquipmentForm(false);
      setEqName("");
      setEqKind("");
      setEqSerial("");
      setEqNext("");
      setEqHours("0");
    } catch (reason) {
      setEquipmentError(reason instanceof Error ? reason.message : "Не удалось добавить");
    }
  }

  async function openService(equipmentId: string) {
    if (serviceFor === equipmentId) {
      setServiceFor("");
      return;
    }
    setServiceFor(equipmentId);
    setServiceError("");
    setServiceNotice("");
    try {
      const data = await getAgroService(equipmentId);
      setServiceItems(data.items);
    } catch (reason) {
      setServiceItems([]);
      setServiceError(reason instanceof Error ? reason.message : "Журнал недоступен");
    }
  }

  async function submitService(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!serviceFor) return;
    setServiceError("");
    setServiceNotice("");
    if (!serviceText.trim()) {
      setServiceError("Опишите выполненные работы.");
      return;
    }
    const hours = Number(serviceHours.replace(",", "."));
    const cost = Number(serviceCost.replace(",", "."));
    try {
      const data = await addAgroService(serviceFor, {
        kind: serviceKind,
        description: serviceText.trim(),
        hours: Number.isFinite(hours) && hours > 0 ? hours : 0,
        cost: Number.isFinite(cost) && cost > 0 ? cost : 0,
        performed_at: serviceDate,
      });
      setServiceItems(data.items);
      setServiceText("");
      setServiceHours("0");
      setServiceCost("0");
      setServiceNotice("Запись добавлена в журнал");
    } catch (reason) {
      setServiceError(reason instanceof Error ? reason.message : "Не удалось сохранить");
    }
  }

  async function previewOData() {
    if (!plan) return;
    setExchangeError("");
    try {
      const data = await previewOneC(plan.plan_id);
      const totals = (data.payload as { totals?: { rows?: number; liters?: number } }).totals;
      setOneCPreview({
        rows: totals?.rows ?? 0,
        liters: totals?.liters ?? 0,
        issues: data.issues ?? [],
      });
    } catch (reason) {
      setExchangeError(reason instanceof Error ? reason.message : "OData недоступен");
    }
  }

  async function checkExchange() {
    if (!plan) return;
    setExchangeError("");
    try {
      const data = await previewAgroExchange(plan.plan_id);
      setExchange(data);
      const journal = await getAgroExchanges(6);
      setExchanges(journal.items);
    } catch (reason) {
      setExchangeError(reason instanceof Error ? reason.message : "Проверка не удалась");
    }
  }

  async function askFarm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    if (text.length < 2) {
      setAskError("Введите вопрос подлиннее.");
      return;
    }
    setAskBusy(true);
    setAskError("");
    try {
      setAnswer(await askAgro(text, 5));
    } catch (reason) {
      setAskError(reason instanceof Error ? reason.message : "Не удалось ответить");
      setAnswer(null);
    } finally {
      setAskBusy(false);
    }
  }

  function pickBatch(event: ChangeEvent<HTMLInputElement>) {
    setBatchFiles(Array.from(event.target.files ?? []));
    setBatchItems([]);
    setBatchError("");
  }

  async function runBatch() {
    if (!batchFiles.length) return;
    setBatchBusy(true);
    setBatchError("");
    try {
      const data = await diagnoseBatch(batchFiles, activeFieldId || undefined);
      setBatchItems(data.items);
      getAgroHistory(6, activeFieldId || undefined)
        .then((items) => setHistory(items.items))
        .catch(() => undefined);
    } catch (reason) {
      setBatchError(reason instanceof Error ? reason.message : "Пакет не обработан");
    } finally {
      setBatchBusy(false);
    }
  }

  async function review(id: string, decision: "confirm" | "reject") {
    try {
      await reviewObservation(id, decision, { reviewer: operator });
      getAgroHistory(6, activeFieldId || undefined)
        .then((items) => setHistory(items.items))
        .catch(() => undefined);
    } catch (reason) {
      setSearchError(reason instanceof Error ? reason.message : "Не удалось сохранить проверку");
    }
  }

  function startEdit(item: AgroObservation) {
    setEditingId(item.id);
    setEditCrop(item.corrected_crop || item.crop);
    setEditDisease(item.corrected_disease || item.disease);
  }

  async function saveEdit() {
    if (!editingId) return;
    try {
      await reviewObservation(editingId, "correct", {
        crop: editCrop,
        disease: editDisease,
        reviewer: operator,
      });
      setEditingId("");
      getAgroHistory(6, activeFieldId || undefined)
        .then((items) => setHistory(items.items))
        .catch(() => undefined);
    } catch (reason) {
      setSearchError(reason instanceof Error ? reason.message : "Не удалось исправить");
    }
  }

  async function runSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = searchQuery.trim();
    setSearchError("");
    if (!text) {
      setSearchResults(null);
      return;
    }
    setSearchBusy(true);
    try {
      const data = await searchAgroHistory(text, 20);
      setSearchResults(data.items);
    } catch (reason) {
      setSearchError(reason instanceof Error ? reason.message : "Поиск не удался");
      setSearchResults([]);
    } finally {
      setSearchBusy(false);
    }
  }

  async function addField(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFieldError("");
    const area = Number(newArea.replace(",", "."));
    if (!newName.trim() || !Number.isFinite(area) || area <= 0) {
      setFieldError("Укажите название и площадь больше нуля.");
      return;
    }
    try {
      const data = await createAgroField({
        name: newName.trim(),
        crop: newCrop.trim(),
        season: newSeason.trim(),
        area_ha: area,
      });
      setFields((current) => [data.field, ...current]);
      setActiveFieldId(data.field.field_id);
      setShowFieldForm(false);
      setNewName("");
      setNewCrop("");
    } catch (reason) {
      setFieldError(reason instanceof Error ? reason.message : "Не удалось создать поле");
    }
  }

  if (!field) {
    return (
      <main className="agro-page" id="agro-main">
        <div className="agro-shell">
          {error ? (
            <p className="agro-alert" role="alert">{error}</p>
          ) : (
            <p className="agro-loading" role="status">Считаем план и риски секторов…</p>
          )}
        </div>
      </main>
    );
  }

  const approved = plan?.state === "APPROVED";
  const activeField = fields.find((item) => item.field_id === activeFieldId);
  const serviceOverdue = equipment.filter(
    (item) => typeof item.service_days_left === "number" && item.service_days_left < 0,
  ).length;
  const shownHistory = searchResults ?? history;
  const treatTasks = (plan?.tasks ?? []).filter((task) => task.kind === "treat");
  const expected = treatTasks.reduce((sum, task) => sum + task.risk, 0);
  const saved = expected * lossPerSector;
  const cost = (plan?.liters ?? 0) * pricePerLiter;
  const net = saved - cost;
  const roi = cost > 0 ? (saved - cost) / cost : 0;
  const money = (value: number) =>
    `${new Intl.NumberFormat("ru-RU").format(Math.round(value))} ₽`;

  return (
    <main className="agro-page" id="agro-main">
      <div className="agro-shell">
        <header className="agro-head instrument-rise">
          <ContourBand tone="pollen" className="agro-head-band" seed={11} />
          {live && (
            <Suspense fallback={null}>
              <LivingField compact forcedTier="low" />
            </Suspense>
          )}
          <div className="agro-head-copy">
            <p className="agro-kicker">KARDON Agro · офлайн-планировщик</p>
            <h1>Очередь работ <em>по полю</em></h1>
            <p className="agro-lead">
              Модель оценивает риск, «феромон» ведёт план, оператор утверждает.
              Данные синтетические — это демонстрация метода, а не поля клиента.
            </p>
            <div className="agro-head-actions">
              <button className="agro-textlink" type="button" onClick={() => onNavigate?.("/app")}>
                Анализатор кадров →
              </button>
            </div>
          </div>
          <dl className="agro-stats">
            <div><dt>Площадь</dt><dd>{field.area_ha.toFixed(1)} га</dd></div>
            <div><dt>Секторов</dt><dd>{field.sectors.length}</dd></div>
            <div><dt>С находками</dt><dd>{field.candidates}</dd></div>
            <div><dt>Проблемных</dt><dd>{field.problem_sectors}</dd></div>
          </dl>
        </header>

        <nav
          className="agro-tabs"
          aria-label="Разделы агропрофиля"
          role="tablist"
        >
          {AGRO_TABS.map((item) => (
            <button
              key={item.id}
              id={`agro-tab-${item.id}`}
              type="button"
              role="tab"
              className={tab === item.id ? "agro-tab is-active" : "agro-tab"}
              aria-selected={tab === item.id}
              aria-controls={`agro-panel-${item.id}`}
              tabIndex={tab === item.id ? 0 : -1}
              title={item.hint}
              onClick={() => selectTab(item.id)}
              onKeyDown={(event) => onTabKey(event)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <TabPanel id="overview" active={tab === "overview"}>
          <section className="agro-controls" aria-label="Параметры плана">
            <label>
              <span>Остаток жидкости</span>
              <input
                type="range"
                min={10}
                max={60}
                step={1}
                value={budget}
                onChange={(event) => setBudget(Number(event.target.value))}
              />
              <output>{budget} л</output>
            </label>
            <label>
              <span>Ветер у земли</span>
              <input
                type="range"
                min={0}
                max={10}
                step={0.5}
                value={wind}
                onChange={(event) => setWind(Number(event.target.value))}
              />
              <output>{wind} м/с</output>
            </label>
            <button className="btn" type="button" onClick={() => void rebuild()} disabled={busy}>
              {busy ? "Считаем…" : "Построить план"}
            </button>
            {error ? <p className="agro-alert" role="alert">{error}</p> : null}
            {notice ? <p className="agro-notice" role="status">{notice}</p> : null}
          </section>
          <div className="agro-grid">
            <section className="agro-panel" aria-labelledby="agro-map-title">
              <div className="agro-panel-head">
                <h2 id="agro-map-title">Карта секторов</h2>
                <span className="agro-meta">риск · разведка · пропуск</span>
              </div>
              <FieldMap sectors={field.sectors} tasks={taskBySector} />
              <ul className="agro-legend">
                <li><i className="is-treat" /> обработка</li>
                <li><i className="is-scout" /> разведка</li>
                <li><i className="is-idle" /> вне плана</li>
              </ul>
            </section>

            <section className="agro-panel" aria-labelledby="agro-plan-title">
              <div className="agro-panel-head">
                <h2 id="agro-plan-title">План обработки</h2>
                <div className="agro-plan-meta">
                  <span className="agro-meta mono">{plan?.plan_id ?? "черновик"}</span>
                  <span className={`agro-badge is-${(plan?.state ?? "draft").toLowerCase()}`}>
                    {plan?.state === "approved" ? "утверждён" : plan?.state ? plan.state : "черновик"}
                  </span>
                </div>
              </div>
              <div className="agro-plan-stats">
                <div><span>Разведка</span><b>{plan?.scout_count ?? 0}</b></div>
                <div><span>Обработка</span><b>{plan?.treat_count ?? 0}</b></div>
                <div><span>Жидкость</span><b>{(plan?.liters ?? 0).toFixed(1)} л</b></div>
              </div>
              <ol className="agro-tasks">
                {visibleTasks.map((task) => (
                  <li key={task.task_id}>
                    <span className="agro-task-id">{task.task_id}</span>
                    <span className="agro-task-sector">{task.sector_id}</span>
                    <span className={`agro-task-kind is-${task.kind}`}>
                      {task.kind === "treat" ? "обработка" : "разведка"}
                    </span>
                    <span className="agro-task-drone">{task.drone_id}</span>
                    <span className="agro-task-risk">{pct(task.risk)}</span>
                    <span className="agro-task-volume">{task.volume_l.toFixed(1)} л</span>
                  </li>
                ))}
              </ol>
              {Object.keys(skippedCounts).length ? (
                <p className="agro-skips">
                  Пропуски:{" "}
                  {Object.entries(skippedCounts)
                    .map(([reason, count]) => `${SKIP[reason] ?? reason} — ${count}`)
                    .join(", ")}
                </p>
              ) : null}
            </section>
          </div>
          <section className="agro-approve" aria-labelledby="agro-approve-title">
            <div>
              <h2 id="agro-approve-title">Утверждение оператора</h2>
              <p>Без утверждения экспорт закрыт: план остаётся черновиком.</p>
            </div>
            <label>
              <span>Роль</span>
              <select
                value={role}
                onChange={(event) => void changeRole(event.target.value as AgroRole)}
              >
                <option value="viewer">наблюдатель (только просмотр)</option>
                <option value="operator">оператор</option>
                <option value="expert">эксперт</option>
              </select>
            </label>
            <label>
              <span>Оператор</span>
              <input
                type="text"
                value={operator}
                maxLength={120}
                onChange={(event) => setOperator(event.target.value)}
              />
            </label>
            {role === "viewer" ? (
              <p className="agro-note">Роль наблюдателя не позволяет утверждать план.</p>
            ) : null}
            <button
              className="btn"
              type="button"
              onClick={() => void confirm()}
              disabled={!plan || approved || busy || role === "viewer"}
            >
              {approved ? "План утверждён" : "Утвердить план"}
            </button>
            {approved && plan ? (
              <div className="agro-exports">
                <span>Экспорт:</span>
                <a href={agroReportUrl(plan.plan_id)} download>PDF</a>
                <a href={agroExportUrl(plan.plan_id, "csv")} download>CSV</a>
                <a href={agroExportUrl(plan.plan_id, "json")} download>JSON</a>
                <a href={agroExportUrl(plan.plan_id, "xml")} download>XML</a>
              </div>
            ) : null}
          </section>
        </TabPanel>

        <TabPanel id="field" active={tab === "field"}>
          <section className="agro-panel agro-instrument" aria-labelledby="agro-field-title">
            <ContourBand tone="chlorophyll" className="agro-panel-band" seed={29} />
            <div className="agro-panel-head">
              <h2 id="agro-field-title">Паспорт поля</h2>
              <span className="agro-meta">{fields.length} в базе</span>
            </div>
            <div className="agro-field-bar">
              <label>
                <span>Поле</span>
                <select
                  value={activeFieldId}
                  onChange={(event) => setActiveFieldId(event.target.value)}
                >
                  {fields.map((item) => (
                    <option key={item.field_id} value={item.field_id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
              <button
                className="btn small ghost"
                type="button"
                onClick={() => setShowFieldForm((value) => !value)}
              >
                {showFieldForm ? "Отмена" : "Новое поле"}
              </button>
              {activeField ? (
                <a
                  className="btn small ghost"
                  href={`/api/agro/fields/${activeField.field_id}/report.pdf`}
                  download
                >
                  PDF паспорта
                </a>
              ) : null}
            </div>
            {activeField ? (
              <>
                <dl className="agro-field-card">
                  <div><dt>Название</dt><dd>{activeField.name}</dd></div>
                  <div><dt>Культура</dt><dd>{activeField.crop || "—"}</dd></div>
                  <div><dt>Сезон</dt><dd>{activeField.season || "—"}</dd></div>
                  <div><dt>Площадь</dt><dd>{activeField.area_ha.toFixed(1)} га</dd></div>
                  <div><dt>Почва</dt><dd>{activeField.soil || "—"}</dd></div>
                  <div><dt>ID</dt><dd className="mono">{activeField.field_id}</dd></div>
                  <div className="agro-field-notes">
                    <dt>Заметки</dt><dd>{activeField.notes || "—"}</dd>
                  </div>
                </dl>
                <div className="agro-field-links">
                  <button
                    className="agro-textlink"
                    type="button"
                    onClick={() => selectTab("diagnosis")}
                  >
                    История наблюдений · {history.length} последних →
                  </button>
                  <button
                    className="agro-textlink"
                    type="button"
                    onClick={() => selectTab("reports")}
                  >
                    Отчёты по полю →
                  </button>
                </div>
              </>
            ) : (
              <p className="agro-note">Поле ещё не создано.</p>
            )}
            {showFieldForm ? (
              <form className="agro-field-form" onSubmit={(event) => void addField(event)}>
                <label>
                  <span>Название</span>
                  <input
                    value={newName}
                    maxLength={120}
                    required
                    onChange={(event) => setNewName(event.target.value)}
                  />
                </label>
                <label>
                  <span>Культура</span>
                  <input
                    value={newCrop}
                    maxLength={80}
                    onChange={(event) => setNewCrop(event.target.value)}
                  />
                </label>
                <label>
                  <span>Сезон</span>
                  <input
                    value={newSeason}
                    maxLength={20}
                    onChange={(event) => setNewSeason(event.target.value)}
                  />
                </label>
                <label>
                  <span>Площадь, га</span>
                  <input
                    type="number"
                    min={0.1}
                    step={0.1}
                    value={newArea}
                    onChange={(event) => setNewArea(event.target.value)}
                  />
                </label>
                <button className="btn" type="submit">Создать поле</button>
                {fieldError ? <p className="agro-alert" role="alert">{fieldError}</p> : null}
              </form>
            ) : null}
          </section>
        </TabPanel>

        <TabPanel id="diagnosis" active={tab === "diagnosis"}>
          <section className="agro-panel agro-leaf agro-instrument" aria-labelledby="agro-leaf-title">
            <ContourBand tone="chlorophyll" className="agro-panel-band" seed={23} />
            <div className="agro-panel-head">
              <h2 id="agro-leaf-title">Диагностика листа</h2>
              {modelInfo?.items?.length ? (
                <select
                  className="agro-model-select"
                  value={modelInfo.model}
                  aria-label="Активная модель"
                  onChange={(event) => void changeModel(event.target.value)}
                >
                  {modelInfo.items.map((item) => (
                    <option key={item.id} value={item.id} title={item.id}>
                      {modelLabel(item.id)} · F1{" "}
                      {item.metrics?.test_macro_f1?.toFixed(2) ?? "—"}
                    </option>
                  ))}
                </select>
              ) : (
                <span className="agro-meta">
                  {modelInfo?.available
                    ? `${modelInfo.model} · macro-F1 ${(modelInfo.metrics?.test_macro_f1 ?? 0).toFixed(3)}`
                    : "модель не установлена"}
                </span>
              )}
            </div>
            <div className="agro-leaf-grid">
              <div className="agro-leaf-preview">
                {leafUrl ? <img src={leafUrl} alt="Выбранный лист" /> : <LeafSpecimen />}
                <label className="agro-file">
                  <input type="file" accept="image/*" onChange={pickLeaf} />
                  <span>Выбрать фото</span>
                </label>
              </div>
              <div className="agro-leaf-result">
                {diagnosis ? (
                  <>
                    <p className="agro-diagnosis">
                      <b>{diagnosis.crop}</b> · {diagnosis.disease}
                    </p>
                    <p className="agro-confidence">
                      уверенность {(diagnosis.confidence * 100).toFixed(1)}%
                    </p>
                    {diagnosis.needs_review ? (
                      <p className="agro-warn">низкая уверенность: нужно подтверждение специалиста</p>
                    ) : null}
                    {diagnosis.alternatives.length ? (
                      <ul className="agro-alts">
                        {diagnosis.alternatives.map((item) => (
                          <li key={item.label}>
                            {item.label} — {(item.confidence * 100).toFixed(1)}%
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </>
                ) : (
                  <p className="agro-note">
                    {modelInfo?.available
                      ? "Загрузите снимок листа. Модель обучена на PlantVillage и предупреждает о низкой уверенности."
                      : "Модель ещё не обучена. Запустите ml/training/plant_classifier.py, затем повторите."}
                  </p>
                )}
                {diagError ? <p className="agro-alert" role="alert">{diagError}</p> : null}
                <button
                  className="btn"
                  type="button"
                  onClick={() => void checkLeaf()}
                  disabled={!leafFile || diagBusy || !modelInfo?.available}
                >
                  {diagBusy ? "Проверяем…" : "Проверить фото"}
                </button>
              </div>
            </div>
            <div className="agro-history">
              <div className="agro-history-head">
                <h3>История наблюдений</h3>
                <form className="agro-search" onSubmit={(event) => void runSearch(event)}>
                  <input
                    value={searchQuery}
                    maxLength={120}
                    placeholder="Культура, болезнь, сектор"
                    onChange={(event) => setSearchQuery(event.target.value)}
                  />
                  <button className="btn small" type="submit" disabled={searchBusy}>
                    {searchBusy ? "…" : "Найти"}
                  </button>
                  {searchResults !== null ? (
                    <button
                      className="link"
                      type="button"
                      onClick={() => {
                        setSearchResults(null);
                        setSearchQuery("");
                      }}
                    >
                      Сброс
                    </button>
                  ) : null}
                </form>
                <a className="link" href={agroTrainingExportUrl("jsonl")} download>
                  Экспорт разметки
                </a>
              </div>
              {searchError ? (
                <p className="agro-alert" role="alert">{searchError}</p>
              ) : null}
              {shownHistory.length ? (
                <ul>
                  {shownHistory.map((item) => (
                    <li key={item.id}>
                      <time dateTime={item.created_at}>
                        {new Date(item.created_at).toLocaleString("ru-RU", {
                          dateStyle: "short",
                          timeStyle: "short",
                        })}
                      </time>
                      <span className="agro-history-label">
                        {item.crop ? `${item.crop} · ${item.disease}` : item.disease}
                      </span>
                      <span>{Math.round(item.confidence * 100)}%</span>
                      <span className="agro-history-meta">{item.sector_id}</span>
                      <span className="agro-history-meta">{item.model}</span>
                      <div className="agro-review-row">
                        <span className={`agro-badge is-${item.review_status || "pending"}`}>
                          {item.review_status || "pending"}
                        </span>
                        <button className="link" type="button" onClick={() => void review(item.id, "confirm")}>
                          Подтвердить
                        </button>
                        <button className="link" type="button" onClick={() => startEdit(item)}>
                          Исправить
                        </button>
                        <button className="link" type="button" onClick={() => void review(item.id, "reject")}>
                          Отклонить
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="agro-note">
                  {searchResults !== null
                    ? "Ничего не найдено."
                    : "Пока нет сохранённых наблюдений."}
                </p>
              )}
              {editingId ? (
                <div className="agro-edit">
                  <input
                    value={editCrop}
                    maxLength={80}
                    placeholder="Культура"
                    onChange={(event) => setEditCrop(event.target.value)}
                  />
                  <input
                    value={editDisease}
                    maxLength={120}
                    placeholder="Болезнь"
                    onChange={(event) => setEditDisease(event.target.value)}
                  />
                  <button className="btn small" type="button" onClick={() => void saveEdit()}>
                    Сохранить
                  </button>
                  <button className="link" type="button" onClick={() => setEditingId("")}>
                    Отмена
                  </button>
                </div>
              ) : null}
            </div>
          </section>
          <section className="agro-panel" aria-labelledby="agro-batch-title">
            <div className="agro-panel-head">
              <h2 id="agro-batch-title">Пакетная проверка</h2>
              <span className="agro-meta">до 20 фото за раз</span>
            </div>
            <div className="agro-batch-bar">
              <input type="file" accept="image/*" multiple onChange={pickBatch} />
              <span>{batchFiles.length} файлов</span>
              <button
                className="btn"
                type="button"
                onClick={() => void runBatch()}
                disabled={!batchFiles.length || batchBusy}
              >
                {batchBusy ? "Обрабатываем…" : "Проверить пачку"}
              </button>
            </div>
            {batchError ? <p className="agro-alert" role="alert">{batchError}</p> : null}
            {batchItems.length ? (
              <ul className="agro-batch-list">
                {batchItems.map((item, index) => (
                  <li key={`${item.file}-${index}`}>
                    <span className="agro-history-meta">{item.file}</span>
                    {item.error ? (
                      <em className="agro-exchange-issue">{item.error}</em>
                    ) : (
                      <>
                        <b>{item.diagnosis?.crop} · {item.diagnosis?.disease}</b>
                        <span>{Math.round((item.diagnosis?.confidence ?? 0) * 100)}%</span>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            ) : null}
          </section>
          <section className="agro-panel" aria-labelledby="agro-ask-title">
            <div className="agro-panel-head">
              <h2 id="agro-ask-title">Вопрос по хозяйству</h2>
              <span className="agro-meta">ответ только по сохранённым записям</span>
            </div>
            <form className="agro-ask" onSubmit={(event) => void askFarm(event)}>
              <input
                value={question}
                maxLength={120}
                placeholder="Например: какие болезни были у Apple?"
                onChange={(event) => setQuestion(event.target.value)}
              />
              <button className="btn" type="submit" disabled={askBusy}>
                {askBusy ? "Ищем…" : "Спросить"}
              </button>
            </form>
            {askError ? <p className="agro-alert" role="alert">{askError}</p> : null}
            {answer ? (
              <div className="agro-answer">
                <p>{answer.answer}</p>
                {answer.references.length ? (
                  <ul>
                    {answer.references.map((ref) => (
                      <li key={`${ref.type}-${ref.id}`}>
                        <span className="agro-badge">{ref.type}</span>
                        <b>{ref.label}</b>
                        <span>{ref.detail}</span>
                      </li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : null}
          </section>
        </TabPanel>

        <TabPanel id="fleet" active={tab === "fleet"}>
          <section className="agro-panel agro-instrument" aria-labelledby="agro-equipment-title">
            <ContourBand tone="steel" className="agro-panel-band" seed={31} />
            <div className="agro-panel-head">
              <h2 id="agro-equipment-title">Оборудование</h2>
              {serviceOverdue ? (
                <span className="agro-meta agro-meta-warn">
                  просрочено ТО: {serviceOverdue}
                </span>
              ) : (
                <span className="agro-meta">{equipment.length} в парке</span>
              )}
            </div>
            <div className="agro-field-bar">
              <button
                className="btn small ghost"
                type="button"
                onClick={() => setShowEquipmentForm((value) => !value)}
              >
                {showEquipmentForm ? "Отмена" : "Добавить единицу"}
              </button>
            </div>
            {equipment.length > 0 && (
              <div className="agro-fleet-strip" role="list" aria-label="Сроки технического обслуживания">
                {equipment.map((item) => {
                  const days = typeof item.service_days_left === "number" ? item.service_days_left : null;
                  const tone = days === null ? "idle" : days < 0 ? "overdue" : days <= 14 ? "soon" : "ok";
                  const fill = days === null ? 0 : days < 0 ? 100 : Math.max(4, Math.min(100, (days / 90) * 100));
                  return (
                    <div key={item.equipment_id} className={`agro-fleet-row is-${tone}`} role="listitem">
                      <span className="agro-fleet-name">{item.name}</span>
                      <span className="agro-fleet-track" aria-hidden="true"><i style={{ width: `${fill}%` }} /></span>
                      <span className="agro-fleet-days mono">
                        {days === null ? "—" : days < 0 ? `−${Math.abs(days)} дн.` : `${days} дн.`}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
            <div className="agro-table-wrap">
              <table className="agro-table">
                <thead>
                  <tr>
                    <th>Название</th><th>Тип</th><th>Серийный</th>
                    <th>Моточасы</th><th>Статус</th><th>ТО</th><th>Аномалии</th>
                    <th>Журнал</th>
                  </tr>
                </thead>
                <tbody>
                  {equipment.map((item) => (
                    <tr key={item.equipment_id}>
                      <td>{item.name}</td>
                      <td>{item.kind}</td>
                      <td className="mono">{item.serial || "—"}</td>
                      <td>{item.hours.toFixed(0)}</td>
                      <td>
                        <span className={`agro-status is-${item.status.toLowerCase()}`}>
                          {item.status}
                        </span>
                      </td>
                      <td>
                        {item.next_service || "—"}
                        {typeof item.service_days_left === "number" ? (
                          <span
                            className={
                              item.service_days_left < 0
                                ? "agro-service-due is-overdue"
                                : item.service_days_left <= 14
                                  ? "agro-service-due is-soon"
                                  : "agro-service-due"
                            }
                          >
                            {item.service_days_left < 0
                              ? `просрочено ${Math.abs(item.service_days_left)} дн.`
                              : `через ${item.service_days_left} дн.`}
                          </span>
                        ) : null}
                      </td>
                      <td>
                        {item.anomalies
                          ? <span className="agro-exchange-issue">есть ({item.anomalies})</span>
                          : "—"}
                      </td>
                      <td>
                        <button
                          className="btn small ghost"
                          type="button"
                          aria-expanded={serviceFor === item.equipment_id}
                          onClick={() => void openService(item.equipment_id)}
                        >
                          {serviceFor === item.equipment_id ? "Скрыть" : "Открыть"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {serviceFor ? (
              <div className="agro-service" aria-live="polite">
                <div className="agro-panel-head">
                  <h3>
                    Журнал ТО · {equipment.find((item) => item.equipment_id === serviceFor)?.name ?? serviceFor}
                  </h3>
                  <div className="agro-service-meta">
                    <span className="agro-meta">{serviceItems.length} записей</span>
                    <a
                      className="btn small ghost"
                      href={agroServiceReportUrl(serviceFor)}
                      download
                    >
                      PDF отчёта
                    </a>
                  </div>
                </div>
                {serviceItems.length ? (
                  <ul className="agro-service-list">
                    {serviceItems.map((entry) => (
                      <li key={entry.id}>
                        <span className={`agro-status is-${entry.kind === "repair" ? "warn" : "ok"}`}>
                          {SERVICE_KIND[entry.kind] ?? entry.kind}
                        </span>
                        <span className="agro-service-text">{entry.description}</span>
                        <span className="agro-meta">
                          {entry.performed_at}
                          {entry.hours ? ` · ${entry.hours} ч` : ""}
                          {entry.cost ? ` · ${entry.cost.toLocaleString("ru-RU")} ₽` : ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="agro-meta">Записей пока нет — добавьте первое ТО.</p>
                )}
                <form className="agro-field-form" onSubmit={(event) => void submitService(event)}>
                  <label>
                    <span>Вид работ</span>
                    <select
                      value={serviceKind}
                      onChange={(event) =>
                        setServiceKind(event.target.value as AgroServiceEntry["kind"])
                      }
                    >
                      <option value="maintenance">ТО</option>
                      <option value="repair">Ремонт</option>
                      <option value="inspection">Осмотр</option>
                    </select>
                  </label>
                  <label>
                    <span>Описание</span>
                    <input
                      value={serviceText}
                      maxLength={500}
                      required
                      placeholder="Замена фильтра, долив масла…"
                      onChange={(event) => setServiceText(event.target.value)}
                    />
                  </label>
                  <label>
                    <span>Моточасы</span>
                    <input
                      type="number"
                      min={0}
                      step={0.5}
                      value={serviceHours}
                      onChange={(event) => setServiceHours(event.target.value)}
                    />
                  </label>
                  <label>
                    <span>Стоимость, ₽</span>
                    <input
                      type="number"
                      min={0}
                      step={100}
                      value={serviceCost}
                      onChange={(event) => setServiceCost(event.target.value)}
                    />
                  </label>
                  <label>
                    <span>Дата</span>
                    <input
                      type="date"
                      value={serviceDate}
                      onChange={(event) => setServiceDate(event.target.value)}
                    />
                  </label>
                  <button className="btn" type="submit">Добавить запись</button>
                  {serviceError ? (
                    <p className="agro-alert" role="alert">{serviceError}</p>
                  ) : null}
                  {serviceNotice ? (
                    <p className="agro-notice" role="status">{serviceNotice}</p>
                  ) : null}
                </form>
              </div>
            ) : null}
            {showEquipmentForm ? (
              <form className="agro-field-form" onSubmit={(event) => void addEquipment(event)}>
                <label>
                  <span>Название</span>
                  <input value={eqName} maxLength={120} required
                    onChange={(event) => setEqName(event.target.value)} />
                </label>
                <label>
                  <span>Тип</span>
                  <input value={eqKind} maxLength={60} required
                    onChange={(event) => setEqKind(event.target.value)} />
                </label>
                <label>
                  <span>Серийный</span>
                  <input value={eqSerial} maxLength={80}
                    onChange={(event) => setEqSerial(event.target.value)} />
                </label>
                <label>
                  <span>Год</span>
                  <input type="number" min={0} max={2100} value={eqYear}
                    onChange={(event) => setEqYear(event.target.value)} />
                </label>
                <label>
                  <span>Моточасы</span>
                  <input type="number" min={0} step={1} value={eqHours}
                    onChange={(event) => setEqHours(event.target.value)} />
                </label>
                <label>
                  <span>Следующее ТО</span>
                  <input type="date" value={eqNext}
                    onChange={(event) => setEqNext(event.target.value)} />
                </label>
                <button className="btn" type="submit">Добавить</button>
                {equipmentError ? (
                  <p className="agro-alert" role="alert">{equipmentError}</p>
                ) : null}
              </form>
            ) : null}
          </section>
          <section className="agro-panel" aria-labelledby="agro-fleet-title">
            <div className="agro-panel-head">
              <h2 id="agro-fleet-title">Паспорта бортов</h2>
              <span className="agro-meta">допуск по состоянию, баку и ветру</span>
            </div>
            <div className="agro-table-wrap">
              <table className="agro-table">
                <thead>
                  <tr>
                    <th>Борт</th><th>Роль</th><th>Статус</th><th>Бак</th>
                    <th>Заряд</th><th>Ветер</th><th>Допуск</th>
                  </tr>
                </thead>
                <tbody>
                  {field.fleet.map((drone) => {
                    const denied = !drone.available
                      ? drone.status === "CRITICAL" ? "CRITICAL" : drone.is_anomaly ? "аномалия" : "нет допуска"
                      : "";
                    return (
                      <tr key={drone.drone_id} className={denied ? "is-denied" : undefined}>
                        <td className="mono">{drone.drone_id}</td>
                        <td>{drone.role}</td>
                        <td><span className={`agro-status is-${drone.status.toLowerCase()}`}>{drone.status}</span></td>
                        <td>{drone.tank_l.toFixed(0)} / {drone.tank_capacity_l.toFixed(0)} л</td>
                        <td>{drone.battery_pct.toFixed(0)}%</td>
                        <td>до {drone.max_wind_ms.toFixed(0)} м/с</td>
                        <td>{denied ? <em>{denied}</em> : "допущен"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        </TabPanel>

        <TabPanel id="economics" active={tab === "economics"}>
          <section className="agro-panel" aria-labelledby="agro-compare-title">
            <div className="agro-panel-head">
              <h2 id="agro-compare-title">Сравнение стратегий</h2>
              <span className="agro-meta">одинаковый бак и ветер</span>
            </div>
            <div className="agro-table-wrap">
              <table className="agro-table">
                <thead>
                  <tr>
                    <th>Стратегия</th><th>Выбрано</th><th>Проблемных</th>
                    <th>Ожидаемо</th><th>Жидкость</th>
                  </tr>
                </thead>
                <tbody>
                  {comparison.map((row) => (
                    <tr key={row.name} className={row.name === "aco" ? "is-best" : undefined}>
                      <td>{STRATEGY[row.name] ?? row.name}</td>
                      <td>{row.selected}</td>
                      <td>{row.positive}</td>
                      <td>{row.expected.toFixed(1)}</td>
                      <td>{row.liters.toFixed(1)} л</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="agro-note">
              «Проблемных» считается по скрытой разметке синтетического демо. Метка не
              участвует в построении плана — только в оценке результата.
            </p>
          </section>
          <section className="agro-panel" aria-labelledby="agro-econ-title">
            <div className="agro-panel-head">
              <h2 id="agro-econ-title">Экономика сценария</h2>
              <span className="agro-meta">оценка, не факт</span>
            </div>
            <div className="agro-econ">
              <label>
                <span>Цена препарата, ₽/л</span>
                <input
                  type="number"
                  min={0}
                  step={10}
                  value={pricePerLiter}
                  onChange={(event) => setPricePerLiter(Number(event.target.value) || 0)}
                />
              </label>
              <label>
                <span>Потери с проблемного сектора, ₽</span>
                <input
                  type="number"
                  min={0}
                  step={500}
                  value={lossPerSector}
                  onChange={(event) => setLossPerSector(Number(event.target.value) || 0)}
                />
              </label>
              <dl className="agro-econ-metrics">
                <div><dt>Ожидаемая польза</dt><dd>{money(saved)}</dd></div>
                <div><dt>Стоимость обработки</dt><dd>{money(cost)}</dd></div>
                <div><dt>Чистый эффект</dt><dd>{money(net)}</dd></div>
                <div><dt>ROI</dt><dd>{(roi * 100).toFixed(0)}%</dd></div>
              </dl>
              {economics && economics.service_records ? (
                <dl className="agro-econ-metrics">
                  <div>
                    <dt>Затраты на ТО, факт</dt>
                    <dd>{money(economics.service_cost_total)}</dd>
                  </div>
                  <div>
                    <dt>Записей в журнале</dt>
                    <dd>{economics.service_records}</dd>
                  </div>
                  <div>
                    <dt>ТО на гектар</dt>
                    <dd>
                      {economics.service_cost_per_ha === null
                        ? "—"
                        : money(economics.service_cost_per_ha)}
                    </dd>
                  </div>
                  <div>
                    <dt>Моточасы работ</dt>
                    <dd>{economics.service_hours_total} ч</dd>
                  </div>
                </dl>
              ) : null}
            </div>
            <p className="agro-note">
              Сценарная оценка: ожидаемая польза = Σ риска обработанных задач × потери
              с сектора. Это не измерение урожая и не обещание экономии.
            </p>
          </section>
        </TabPanel>

        <TabPanel id="reports" active={tab === "reports"}>
          <section className="agro-panel" aria-labelledby="agro-reports-title">
            <div className="agro-panel-head">
              <h2 id="agro-reports-title">Отчётность</h2>
              <span className="agro-meta">PDF из сохранённых записей</span>
            </div>
            <div className="agro-exports">
              <a className="btn small ghost" href={agroSummaryUrl()} download>
                Сводка хозяйства
              </a>
              {activeField ? (
                <a
                  className="btn small ghost"
                  href={`/api/agro/fields/${activeField.field_id}/report.pdf`}
                  download
                >
                  Паспорт поля
                </a>
              ) : null}
              {approved && plan ? (
                <a
                  className="btn small ghost"
                  href={agroReportUrl(plan.plan_id)}
                  download
                >
                  Задание на обработку
                </a>
              ) : null}
            </div>
            <p className="agro-note">
              Отчёты собираются локально и не требуют интернета. Задание на обработку
              доступно только после утверждения плана.
            </p>
          </section>
          <section className="agro-panel" aria-labelledby="agro-plans-title">
            <div className="agro-panel-head">
              <h2 id="agro-plans-title">Последние планы</h2>
              <span className="agro-meta">сохраняются в базе KARDON</span>
            </div>
            {plans.length ? (
              <ul className="agro-plan-list">
                {plans.map((item) => (
                  <li key={item.plan_id}>
                    <span className="mono">{item.plan_id}</span>
                    <time dateTime={item.created_at}>
                      {new Date(item.created_at).toLocaleString("ru-RU", {
                        dateStyle: "short",
                        timeStyle: "short",
                      })}
                    </time>
                    <span className={`agro-badge is-${item.state.toLowerCase()}`}>
                      {item.state}
                    </span>
                    <span>{item.treat_count} задач · {item.liters.toFixed(1)} л</span>
                    <span className="agro-history-meta">{item.approved_by || "—"}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="agro-note">Планы появятся после построения.</p>
            )}
          </section>
          <section className="agro-panel" aria-labelledby="agro-exchange-title">
            <div className="agro-panel-head">
              <h2 id="agro-exchange-title">Обмен с 1С</h2>
              <span className="agro-meta">файловый контур, не сертифицирован</span>
            </div>
            {approved && plan ? (
              <>
                <div className="agro-exchange-actions">
                  <button
                    className="btn small"
                    type="button"
                    onClick={() => void checkExchange()}
                  >
                    Проверить выгрузку
                  </button>
                  <a href={agroExchangeUrl(plan.plan_id, "xml")} download>XML 1С</a>
                  <a href={agroExchangeUrl(plan.plan_id, "csv")} download>CSV 1С</a>
                  <span className="agro-meta">
                    OData: {oneC?.configured ? "настроена" : "не настроена"}
                  </span>
                  <button
                    className="btn small ghost"
                    type="button"
                    onClick={() => void previewOData()}
                  >
                    Предпросмотр OData
                  </button>
                  {oneCPreview ? (
                    <span>{oneCPreview.rows} строк · {oneCPreview.liters.toFixed(1)} л</span>
                  ) : null}
                  {oneCPreview?.issues.length ? (
                    <span className="agro-exchange-issues">
                      {oneCPreview.issues.map((issue) => (
                        <em key={issue} className="agro-exchange-issue">{issue}</em>
                      ))}
                    </span>
                  ) : null}
                </div>
                {exchange ? (
                  <div className="agro-exchange-summary">
                    <b>{exchange.valid ? "Проверка пройдена" : "Есть ошибки"}</b>
                    <span>{exchange.rows} строк · {exchange.liters.toFixed(1)} л</span>
                    <span className="mono">sha {exchange.sha256.slice(0, 12)}…</span>
                    <span>схема {exchange.schema_version}</span>
                    {exchange.issues.map((issue) => (
                      <em key={issue} className="agro-exchange-issue">{issue}</em>
                    ))}
                    {exchange.warnings.map((warning) => (
                      <em key={warning} className="agro-exchange-warning">{warning}</em>
                    ))}
                  </div>
                ) : null}
                {exchangeError ? (
                  <p className="agro-alert" role="alert">{exchangeError}</p>
                ) : null}
                <div className="agro-exchange-log">
                  <h3>Журнал обмена</h3>
                  {exchanges.length ? (
                    <ul>
                      {exchanges.slice(0, 5).map((item) => (
                        <li key={item.id}>
                          <span className="mono">{item.id}</span>
                          <span>
                            {new Date(item.created_at).toLocaleString("ru-RU", {
                              dateStyle: "short",
                              timeStyle: "short",
                            })}
                          </span>
                          <span>{item.format.toUpperCase()}</span>
                          <span>{item.rows} строк · {item.liters.toFixed(1)} л</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="agro-note">Выгрузок ещё не было.</p>
                  )}
                </div>
              </>
            ) : (
              <p className="agro-note">Доступно после утверждения плана.</p>
            )}
          </section>
        </TabPanel>

      </div>
    </main>
  );
}