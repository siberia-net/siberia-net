import { useEffect, useMemo, useState } from "react";
import {
  addAgroService,
  agroExchangeUrl,
  agroExportUrl,
  agroReportUrl,
  agroServiceReportUrl,
  agroSummaryUrl,
  approveAgroPlan,
  buildAgroPlan,
  createAgroEquipment,
  getAgroEquipment,
  getAgroExchanges,
  getAgroField,
  getAgroPlan,
  getAgroPlans,
  getAgroRole,
  getAgroService,
  getOneCStatus,
  previewAgroExchange,
  previewOneC,
  setAgroRole,
  type AgroComparison,
  type AgroEquipment,
  type AgroExchangePreview,
  type AgroExchangeRecord,
  type AgroField,
  type AgroPlan,
  type AgroPlanSummary,
  type AgroRole,
  type AgroServiceEntry,
  type OneCStatus,
} from "../lib/api";
import { friendlyError, formatDate } from "../lib/format";
import {
  Disclosure,
  EmptyState,
  Icon,
  LoadingBlock,
  Modal,
  Notice,
  PageHeader,
  Spinner,
  Tabs,
  type GoFn,
} from "./shared";

const PLAN_STATE: Record<string, string> = {
  DRAFT: "Черновик",
  REVIEW: "На проверке",
  APPROVED: "Утверждён",
};
const ROLE_LABEL: Record<AgroRole, string> = {
  viewer: "Наблюдатель",
  operator: "Оператор",
  expert: "Эксперт",
};
const ROLE_HINT: Record<AgroRole, string> = {
  viewer: "Только просмотр и экспорт, утверждать план нельзя.",
  operator: "Может строить и утверждать план работ.",
  expert: "Полный доступ к плану и проверке.",
};
const SERVICE_KIND: Record<AgroServiceEntry["kind"], string> = {
  maintenance: "ТО",
  repair: "Ремонт",
  inspection: "Осмотр",
};
const STATUS_LABEL: Record<string, string> = { OK: "Норма", WARN: "Внимание", CRITICAL: "Критично" };

export function Plan({ go, initialTab }: { go: GoFn; initialTab?: string }) {
  const [tab, setTab] = useState(initialTab || "plan");
  useEffect(() => {
    if (initialTab) setTab(initialTab);
  }, [initialTab]);

  return (
    <div className="k2-view">
      <PageHeader
        title="План работ"
        description="Учебный план обработки демонстрационного поля, журнал техники и файловый обмен с 1С. Это офлайн-планирование, а не управление техникой."
      />
      <Tabs
        ariaLabel="Разделы плана работ"
        active={tab}
        onChange={setTab}
        tabs={[
          { id: "plan", label: "План и сравнение" },
          { id: "fleet", label: "Техника и ТО" },
          { id: "exchange", label: "Обмен 1С" },
        ]}
      />
      <div className="k2-tab-body">
        {tab === "plan" ? <PlanTab go={go} /> : null}
        {tab === "fleet" ? <FleetTab /> : null}
        {tab === "exchange" ? <ExchangeTab /> : null}
      </div>
    </div>
  );
}

function PlanTab({ go }: { go: GoFn }) {
  const [field, setField] = useState<AgroField | null>(null);
  const [plan, setPlan] = useState<AgroPlan | null>(null);
  const [comparison, setComparison] = useState<AgroComparison[]>([]);
  const [plans, setPlans] = useState<AgroPlanSummary[]>([]);
  const [budget, setBudget] = useState("120");
  const [wind, setWind] = useState("4");
  const [operator, setOperator] = useState("агроном");
  const [role, setRole] = useState<AgroRole>("operator");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refreshPlans = () => getAgroPlans(8).then((data) => setPlans(data.items)).catch(() => undefined);

  useEffect(() => {
    let cancelled = false;
    getAgroRole().then((data) => !cancelled && setRole(data.role)).catch(() => undefined);
    getAgroField()
      .then((data) => {
        if (cancelled) return;
        setField(data.field);
        setComparison(data.comparison);
      })
      .catch((reason) => !cancelled && setError(friendlyError(reason)));
    getAgroPlans(1)
      .then((data) => (data.items[0] ? getAgroPlan(data.items[0].plan_id) : null))
      .then((loaded) => !cancelled && loaded && setPlan(loaded.plan))
      .catch(() => undefined)
      .finally(() => !cancelled && setBusy(false));
    refreshPlans();
    return () => {
      cancelled = true;
    };
  }, []);

  const rebuild = async () => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const b = Number(budget.replace(",", "."));
      const w = Number(wind.replace(",", "."));
      if (!Number.isFinite(b) || b <= 0 || !Number.isFinite(w) || w < 0) {
        setError("Бюджет должен быть больше нуля, ветер — неотрицательным числом.");
        return;
      }
      const data = await buildAgroPlan({ budget_l: b, wind_ms: w });
      setField(data.field);
      setPlan(data.plan);
      setComparison(data.comparison);
      await refreshPlans();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const approve = async () => {
    if (!plan) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const data = await approveAgroPlan(plan.plan_id, operator.trim() || "агроном");
      setPlan(data.plan);
      setNotice("План утверждён. Доступны экспорт и отчёт.");
      await refreshPlans();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const changeRole = async (next: AgroRole) => {
    try {
      const data = await setAgroRole(next);
      setRole(data.role);
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  const skipped = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const [key, reason] of Object.entries(plan?.skipped || {})) {
      if (!key.startsWith("_")) counts[reason] = (counts[reason] || 0) + 1;
    }
    return Object.entries(counts).sort((a, b) => b[1] - a[1]);
  }, [plan]);

  if (!field && busy) return <LoadingBlock label="Загружаем демонстрационное поле…" />;

  return (
    <>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>{field?.title || "Демонстрационное поле"}</h2>
            <p>
              Синтетическое учебное поле: {field?.area_ha ?? "—"} га, секторов {field?.sectors.length ?? "—"}, кандидатов на обработку{" "}
              {field?.candidates ?? "—"}. План — рекомендация алгоритма, а не команда технике.
            </p>
          </div>
        </div>
        <div className="k2-form-grid is-three">
          <label className="k2-field">
            <span>Бюджет раствора, л</span>
            <input inputMode="decimal" value={budget} onChange={(event) => setBudget(event.target.value)} />
          </label>
          <label className="k2-field">
            <span>Ветер, м/с</span>
            <input inputMode="decimal" value={wind} onChange={(event) => setWind(event.target.value)} />
          </label>
          <div className="k2-field">
            <span>Действие</span>
            <button type="button" className="k2-btn is-primary" disabled={busy} onClick={() => void rebuild()}>
              {busy ? <Spinner label="Считаем…" /> : "Построить план"}
            </button>
          </div>
        </div>
      </section>

      {plan ? (
        <>
          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>План {plan.plan_id}</h2>
                <p>
                  Статус: <b>{PLAN_STATE[plan.state] || plan.state}</b>
                  {plan.approved_by ? ` · утвердил ${plan.approved_by}` : ""}
                  {" · "}разведка {plan.scout_count} · обработка {plan.treat_count} · {plan.liters.toFixed(1)} л
                </p>
              </div>
              <div className="k2-link-row">
                {plan.state === "APPROVED" ? (
                  <>
                    <a className="k2-btn is-small" href={agroReportUrl(plan.plan_id)} target="_blank" rel="noreferrer">PDF плана</a>
                    <a className="k2-btn is-ghost is-small" href={agroExportUrl(plan.plan_id, "csv")}>CSV</a>
                    <a className="k2-btn is-ghost is-small" href={agroExportUrl(plan.plan_id, "json")} target="_blank" rel="noreferrer">JSON</a>
                  </>
                ) : (
                  <span className="k2-tag is-warn">Экспорт после утверждения</span>
                )}
              </div>
            </div>
            <div className="k2-table-wrap">
              <table className="k2-table">
                <thead>
                  <tr>
                    <th>Сектор</th>
                    <th>Операция</th>
                    <th>Исполнитель</th>
                    <th className="is-num">Риск</th>
                    <th className="is-num">Объём, л</th>
                    <th>Основание</th>
                  </tr>
                </thead>
                <tbody>
                  {plan.tasks.slice(0, 16).map((task) => (
                    <tr key={task.task_id}>
                      <td className="k2-mono">{task.sector_id}</td>
                      <td>{task.kind === "treat" ? "Обработка" : "Разведка"}</td>
                      <td className="k2-mono">{task.drone_id}</td>
                      <td className="is-num">{Math.round(task.risk * 100)}%</td>
                      <td className="is-num">{task.volume_l.toFixed(1)}</td>
                      <td>{task.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {plan.tasks.length === 0 ? <p className="k2-empty-inline">В плане нет задач для выбранных условий.</p> : null}
            {skipped.length ? (
              <Disclosure summary={`Пропущенные секторы: ${skipped.reduce((sum, [, count]) => sum + count, 0)}`}>
                <ul className="k2-limits">
                  {skipped.map(([reason, count]) => <li key={reason}>{reason}: {count}</li>)}
                </ul>
              </Disclosure>
            ) : null}
          </section>

          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>Утверждение и роль</h2>
                <p>Утверждает человек. Роль наблюдателя не позволяет утверждать план.</p>
              </div>
            </div>
            <div className="k2-form-grid is-three">
              <label className="k2-field">
                <span>Роль</span>
                <select value={role} onChange={(event) => void changeRole(event.target.value as AgroRole)}>
                  {(Object.keys(ROLE_LABEL) as AgroRole[]).map((value) => <option key={value} value={value}>{ROLE_LABEL[value]}</option>)}
                </select>
              </label>
              <label className="k2-field">
                <span>Кто утверждает</span>
                <input value={operator} onChange={(event) => setOperator(event.target.value)} placeholder="Фамилия или роль" />
              </label>
              <div className="k2-field">
                <span>Статус</span>
                {plan.state === "APPROVED" ? (
                  <span className="k2-tag is-ok">План утверждён</span>
                ) : (
                  <button type="button" className="k2-btn is-primary" disabled={busy || role === "viewer"} onClick={() => void approve()}>
                    Утвердить план
                  </button>
                )}
              </div>
            </div>
            <p className="k2-fine">{ROLE_HINT[role]}</p>
          </section>
        </>
      ) : (
        <EmptyState
          icon="map"
          title="Плана пока нет"
          text="Нажмите «Построить план», чтобы получить распределение задач по демонстрационному полю."
        />
      )}

      {comparison.length ? (
        <section className="k2-block">
          <div className="k2-block-head">
            <div>
              <h2>Сравнение стратегий</h2>
              <p>Одинаковый бак и ветер; ожидаемый эффект — оценка модели, а не гарантия.</p>
            </div>
          </div>
          <div className="k2-table-wrap">
            <table className="k2-table">
              <thead>
                <tr>
                  <th>Стратегия</th>
                  <th className="is-num">Выбрано</th>
                  <th className="is-num">Покрытие проблем</th>
                  <th className="is-num">Раствор, л</th>
                  <th className="is-num">Оценка эффекта</th>
                </tr>
              </thead>
              <tbody>
                {comparison.map((row) => (
                  <tr key={row.name}>
                    <td><b>{row.name}</b></td>
                    <td className="is-num">{row.selected}</td>
                    <td className="is-num">{row.positive}</td>
                    <td className="is-num">{row.liters.toFixed(1)}</td>
                    <td className="is-num">{row.expected.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Сохранённые планы</h2>
            <p>История планов в локальной базе KARDON.</p>
          </div>
          <div className="k2-link-row">
            <a className="k2-btn is-ghost is-small" href={agroSummaryUrl()} target="_blank" rel="noreferrer">Сводка хозяйства PDF</a>
            <button type="button" className="k2-link" onClick={() => go("fields")}>К полям</button>
          </div>
        </div>
        {plans.length === 0 ? (
          <p className="k2-empty-inline">Планы появятся после первого построения.</p>
        ) : (
          <div className="k2-table-wrap">
            <table className="k2-table">
              <thead>
                <tr>
                  <th>План</th>
                  <th>Создан</th>
                  <th>Статус</th>
                  <th>Утвердил</th>
                  <th className="is-num">Обработка</th>
                  <th className="is-num">Раствор, л</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {plans.map((item) => (
                  <tr key={item.plan_id}>
                    <td className="k2-mono">{item.plan_id}</td>
                    <td>{formatDate(item.created_at, true)}</td>
                    <td>{PLAN_STATE[item.state] || item.state}</td>
                    <td>{item.approved_by || "—"}</td>
                    <td className="is-num">{item.treat_count}</td>
                    <td className="is-num">{item.liters.toFixed(1)}</td>
                    <td>
                      <button
                        type="button"
                        className="k2-link"
                        onClick={() => void getAgroPlan(item.plan_id).then((data) => setPlan(data.plan)).catch((exc) => setError(friendlyError(exc)))}
                      >
                        Открыть
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function FleetTab() {
  const [items, setItems] = useState<AgroEquipment[] | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [modal, setModal] = useState(false);
  const [form, setForm] = useState({ name: "", kind: "", serial: "", year: "2020", hours: "0", next_service: "" });
  const [busy, setBusy] = useState(false);
  const [serviceFor, setServiceFor] = useState("");
  const [serviceItems, setServiceItems] = useState<AgroServiceEntry[]>([]);
  const [serviceForm, setServiceForm] = useState({ kind: "maintenance" as AgroServiceEntry["kind"], description: "", hours: "0", cost: "0", performed_at: "" });
  const [serviceError, setServiceError] = useState("");

  const load = () => {
    setError("");
    getAgroEquipment().then((data) => setItems(data.items)).catch((exc) => setError(friendlyError(exc)));
  };
  useEffect(load, []);

  const addEquipment = async () => {
    setError("");
    if (!form.name.trim() || !form.kind.trim()) {
      setError("Укажите название и тип техники.");
      return;
    }
    setBusy(true);
    try {
      await createAgroEquipment({
        name: form.name.trim(),
        kind: form.kind.trim(),
        serial: form.serial.trim(),
        year: Number(form.year) || 0,
        hours: Number(form.hours.replace(",", ".")) || 0,
        next_service: form.next_service,
      });
      setModal(false);
      setForm({ name: "", kind: "", serial: "", year: "2020", hours: "0", next_service: "" });
      setNotice("Техника добавлена.");
      load();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const openService = async (equipmentId: string) => {
    if (serviceFor === equipmentId) {
      setServiceFor("");
      return;
    }
    setServiceFor(equipmentId);
    setServiceError("");
    try {
      const data = await getAgroService(equipmentId);
      setServiceItems(data.items);
    } catch (exc) {
      setServiceItems([]);
      setServiceError(friendlyError(exc));
    }
  };

  const addService = async () => {
    if (!serviceFor) return;
    if (!serviceForm.description.trim()) {
      setServiceError("Опишите выполненные работы.");
      return;
    }
    setServiceError("");
    try {
      const data = await addAgroService(serviceFor, {
        kind: serviceForm.kind,
        description: serviceForm.description.trim(),
        hours: Number(serviceForm.hours.replace(",", ".")) || 0,
        cost: Number(serviceForm.cost.replace(",", ".")) || 0,
        performed_at: serviceForm.performed_at,
      });
      setServiceItems(data.items);
      setServiceForm({ kind: "maintenance", description: "", hours: "0", cost: "0", performed_at: "" });
      setNotice("Запись добавлена в журнал ТО.");
    } catch (exc) {
      setServiceError(friendlyError(exc));
    }
  };

  if (!items && !error) return <LoadingBlock label="Загружаем технику…" />;
  return (
    <>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Техника и обслуживание</h2>
            <p>Учёт состояния, наработки и сроков ТО. Данные используются в экономике поля.</p>
          </div>
          <button type="button" className="k2-btn is-primary" onClick={() => setModal(true)}>
            <Icon name="plus" size={16} /> Добавить технику
          </button>
        </div>
        {!items || items.length === 0 ? (
          <EmptyState icon="map" title="Техника не добавлена" text="Добавьте первую единицу, чтобы вести журнал ТО и учитывать затраты." />
        ) : (
          <div className="k2-table-wrap">
            <table className="k2-table">
              <thead>
                <tr>
                  <th>Название</th>
                  <th>Тип</th>
                  <th>Статус</th>
                  <th className="is-num">Наработка, ч</th>
                  <th>Следующее ТО</th>
                  <th className="is-num">Записи</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.equipment_id}>
                    <td><b>{item.name}</b><small className="k2-table-sub">{item.serial || "без серийного номера"}</small></td>
                    <td>{item.kind}</td>
                    <td><span className={`k2-tag${item.status === "OK" ? " is-ok" : " is-warn"}`}>{STATUS_LABEL[item.status] || item.status}</span></td>
                    <td className="is-num">{item.hours.toFixed(1)}</td>
                    <td>
                      {item.next_service || "не задано"}
                      {item.service_days_left != null ? <small className="k2-table-sub">через {item.service_days_left} дн.</small> : null}
                    </td>
                    <td className="is-num">{item.anomalies ?? 0}</td>
                    <td>
                      <div className="k2-link-row">
                        <button type="button" className="k2-btn is-ghost is-small" onClick={() => void openService(item.equipment_id)}>
                          {serviceFor === item.equipment_id ? "Скрыть" : "Журнал ТО"}
                        </button>
                        <a className="k2-btn is-ghost is-small" href={agroServiceReportUrl(item.equipment_id)} target="_blank" rel="noreferrer">PDF</a>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {serviceFor ? (
        <section className="k2-block">
          <div className="k2-block-head">
            <div>
              <h2>Журнал ТО · {items?.find((item) => item.equipment_id === serviceFor)?.name}</h2>
              <p>Записи журнала входят в фактическую стоимость обслуживания.</p>
            </div>
          </div>
          {serviceError ? <Notice tone="error" onClose={() => setServiceError("")}>{serviceError}</Notice> : null}
          {serviceItems.length === 0 ? (
            <p className="k2-empty-inline">Записей пока нет — добавьте первое ТО.</p>
          ) : (
            <ul className="k2-simple-list">
              {serviceItems.map((entry) => (
                <li key={entry.id} className="k2-simple-row">
                  <span>
                    <b>{SERVICE_KIND[entry.kind] || entry.kind} · {entry.description}</b>
                    <small>{formatDate(entry.performed_at || entry.created_at)} · {entry.hours} ч · {entry.cost.toLocaleString("ru-RU")} ₽</small>
                  </span>
                </li>
              ))}
            </ul>
          )}
          <div className="k2-form-grid is-three">
            <label className="k2-field">
              <span>Вид работ</span>
              <select value={serviceForm.kind} onChange={(event) => setServiceForm({ ...serviceForm, kind: event.target.value as AgroServiceEntry["kind"] })}>
                {(Object.keys(SERVICE_KIND) as AgroServiceEntry["kind"][]).map((kind) => <option key={kind} value={kind}>{SERVICE_KIND[kind]}</option>)}
              </select>
            </label>
            <label className="k2-field">
              <span>Описание</span>
              <input value={serviceForm.description} onChange={(event) => setServiceForm({ ...serviceForm, description: event.target.value })} placeholder="Замена фильтра, осмотр…" />
            </label>
            <label className="k2-field">
              <span>Дата</span>
              <input type="date" value={serviceForm.performed_at} onChange={(event) => setServiceForm({ ...serviceForm, performed_at: event.target.value })} />
            </label>
            <label className="k2-field">
              <span>Часы</span>
              <input inputMode="decimal" value={serviceForm.hours} onChange={(event) => setServiceForm({ ...serviceForm, hours: event.target.value })} />
            </label>
            <label className="k2-field">
              <span>Стоимость, ₽</span>
              <input inputMode="decimal" value={serviceForm.cost} onChange={(event) => setServiceForm({ ...serviceForm, cost: event.target.value })} />
            </label>
            <div className="k2-field">
              <span>Действие</span>
              <button type="button" className="k2-btn" onClick={() => void addService()}>Добавить запись</button>
            </div>
          </div>
        </section>
      ) : null}

      <Modal
        open={modal}
        title="Новая единица техники"
        onClose={() => setModal(false)}
        footer={
          <>
            <button type="button" className="k2-btn is-ghost" onClick={() => setModal(false)} disabled={busy}>Отмена</button>
            <button type="button" className="k2-btn is-primary" onClick={() => void addEquipment()} disabled={busy}>
              {busy ? <Spinner label="Сохраняем…" /> : "Добавить"}
            </button>
          </>
        }
      >
        <div className="k2-form-grid is-two">
          <label className="k2-field"><span>Название</span><input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="Опрыскиватель №1" /></label>
          <label className="k2-field"><span>Тип</span><input value={form.kind} onChange={(event) => setForm({ ...form, kind: event.target.value })} placeholder="Опрыскиватель, дрон-разведчик…" /></label>
          <label className="k2-field"><span>Серийный номер</span><input value={form.serial} onChange={(event) => setForm({ ...form, serial: event.target.value })} /></label>
          <label className="k2-field"><span>Год выпуска</span><input inputMode="numeric" value={form.year} onChange={(event) => setForm({ ...form, year: event.target.value })} /></label>
          <label className="k2-field"><span>Наработка, ч</span><input inputMode="decimal" value={form.hours} onChange={(event) => setForm({ ...form, hours: event.target.value })} /></label>
          <label className="k2-field"><span>Следующее ТО</span><input type="date" value={form.next_service} onChange={(event) => setForm({ ...form, next_service: event.target.value })} /></label>
        </div>
      </Modal>
    </>
  );
}

function ExchangeTab() {
  const [status, setStatus] = useState<OneCStatus | null>(null);
  const [plan, setPlan] = useState<AgroPlan | null>(null);
  const [preview, setPreview] = useState<AgroExchangePreview | null>(null);
  const [exchanges, setExchanges] = useState<AgroExchangeRecord[]>([]);
  const [oneC, setOneC] = useState<{ rows: number; liters: number; issues: string[] } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getOneCStatus().then(setStatus).catch((exc) => setError(friendlyError(exc)));
    getAgroExchanges(8).then((data) => setExchanges(data.items)).catch(() => undefined);
    getAgroPlans(1)
      .then((data) => (data.items[0] ? getAgroPlan(data.items[0].plan_id) : null))
      .then((loaded) => loaded && setPlan(loaded.plan))
      .catch(() => undefined);
  }, []);

  const check = async () => {
    if (!plan) return;
    setError("");
    try {
      const data = await previewAgroExchange(plan.plan_id);
      setPreview(data);
      const journal = await getAgroExchanges(8);
      setExchanges(journal.items);
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  const preview1C = async () => {
    if (!plan) return;
    setError("");
    try {
      const data = await previewOneC(plan.plan_id);
      const totals = (data.payload as { totals?: { rows?: number; liters?: number } }).totals;
      setOneC({ rows: totals?.rows ?? 0, liters: totals?.liters ?? 0, issues: data.issues ?? [] });
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  return (
    <>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Файловый обмен и 1С</h2>
            <p>Проверка выгрузки, файловый контур и предпросмотр OData. Реальная конфигурация 1С не подключена и не сертифицирована.</p>
          </div>
        </div>
        {status ? (
          <dl className="k2-facts is-two">
            <div><dt>Статус 1С</dt><dd>{status.configured ? "Настроено локально" : "Не настроено"}</dd></div>
            <div><dt>Схема</dt><dd className="k2-mono">{status.schema_version}</dd></div>
            <div><dt>Организация</dt><dd>{status.organization || "—"}</dd></div>
            <div><dt>Режим по умолчанию</dt><dd>{status.dry_run_default ? "Пробный запуск" : "Отправка"}</dd></div>
          </dl>
        ) : null}
        {!plan ? (
          <p className="k2-empty-inline">Сначала постройте план во вкладке «План и сравнение».</p>
        ) : (
          <>
            <p className="k2-fine">Текущий план: <span className="k2-mono">{plan.plan_id}</span> · {PLAN_STATE[plan.state] || plan.state}</p>
            <div className="k2-form-actions">
              <button type="button" className="k2-btn" onClick={() => void check()}>Проверить файловый обмен</button>
              <button type="button" className="k2-btn is-ghost" onClick={() => void preview1C()}>Предпросмотр OData для 1С</button>
              <a className="k2-btn is-ghost is-small" href={agroExchangeUrl(plan.plan_id, "xml")}>XML</a>
              <a className="k2-btn is-ghost is-small" href={agroExchangeUrl(plan.plan_id, "csv")}>CSV</a>
            </div>
            {preview ? (
              <Notice tone={preview.valid ? "ok" : "warn"}>
                Файловый обмен: {preview.valid ? "проверка пройдена" : "есть замечания"}; строк {preview.rows}, объём {preview.liters} л,
                SHA-256 {preview.sha256.slice(0, 16)}… {preview.issues.length ? `Замечания: ${preview.issues.join("; ")}` : ""}
              </Notice>
            ) : null}
            {oneC ? (
              <Notice tone={oneC.issues.length ? "warn" : "info"}>
                OData-предпросмотр: строк {oneC.rows}, объём {oneC.liters} л. {oneC.issues.length ? oneC.issues.join("; ") : "Структура подготовлена, отправка не выполнялась."}
              </Notice>
            ) : null}
          </>
        )}
      </section>
      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Журнал обменов</h2>
            <p>Последние проверки и выгрузки.</p>
          </div>
        </div>
        {exchanges.length === 0 ? (
          <p className="k2-empty-inline">Обменов пока не было.</p>
        ) : (
          <div className="k2-table-wrap">
            <table className="k2-table">
              <thead>
                <tr>
                  <th>Когда</th>
                  <th>План</th>
                  <th>Формат</th>
                  <th className="is-num">Строк</th>
                  <th>Статус</th>
                  <th>Сообщение</th>
                </tr>
              </thead>
              <tbody>
                {exchanges.map((item) => (
                  <tr key={item.id}>
                    <td>{formatDate(item.created_at, true)}</td>
                    <td className="k2-mono">{item.plan_id}</td>
                    <td>{item.format}</td>
                    <td className="is-num">{item.rows}</td>
                    <td>{item.status}</td>
                    <td>{item.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
