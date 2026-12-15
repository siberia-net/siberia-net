import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { apiUrl } from "../lib/api";
import { friendlyError, formatDate, formatRub } from "../lib/format";
import {
  GroupedBarChart,
  HBarChart,
  HeatmapChart,
  WaterfallChart,
} from "../charts/core";
import { Disclosure, LoadingBlock, Notice, Spinner } from "./shared";
import {
  getEconomics,
  getEconomicsSensitivity,
  getFarmEconomics,
  saveEconomicsAssumptions,
  type EconomicsData,
  type EconomicsSensitivity,
  type FarmEconomics,
} from "./workApi";

const Surface3D = lazy(() => import("../charts/plots3d").then((module) => ({ default: module.Surface3D })));

const PRIMARY_KEYS = [
  "labor_rate_rub_h",
  "field_hours_per_survey",
  "travel_hours_per_survey",
  "manual_processing_hours_per_survey",
  "kardon_processing_hours_per_survey",
  "travel_cost_rub_per_survey",
  "market_price_rub_t",
  "expected_yield_t_ha",
];
const SCENARIO_KEYS = [
  "loss_pct_conservative",
  "loss_pct_base",
  "loss_pct_optimistic",
  "response_effectiveness_pct",
  "planned_cost_rub",
  "kardon_cost_rub_per_field",
];

const SENSITIVITY_PRESETS = [
  {
    id: "cost",
    label: "Стоимость обследований",
    hint: "Транспорт на обследование × полевые часы",
    x: "travel_cost_rub_per_survey",
    y: "field_hours_per_survey",
    metric: "survey_cost",
  },
  {
    id: "perha",
    label: "Стоимость на гектар",
    hint: "Транспорт × стоимость KARDON на поле",
    x: "travel_cost_rub_per_survey",
    y: "kardon_cost_rub_per_field",
    metric: "cost_per_ha",
  },
  {
    id: "prevented",
    label: "Предотвратимые потери",
    hint: "Цена продукции × базовые потери",
    x: "market_price_rub_t",
    y: "loss_pct_base",
    metric: "prevented_base",
  },
  {
    id: "net",
    label: "Условная выгода",
    hint: "Доля предотвращаемых потерь × стоимость KARDON",
    x: "response_effectiveness_pct",
    y: "kardon_cost_rub_per_field",
    metric: "net_benefit",
  },
] as const;

type PresetId = (typeof SENSITIVITY_PRESETS)[number]["id"];

function compactNumber(value: number): string {
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `${(value / 1_000_000).toLocaleString("ru-RU", { maximumFractionDigits: 2 })} млн`;
  if (abs >= 10_000) return `${(value / 1_000).toLocaleString("ru-RU", { maximumFractionDigits: 1 })} тыс.`;
  if (abs >= 100) return Math.round(value).toLocaleString("ru-RU");
  return value.toLocaleString("ru-RU", { maximumFractionDigits: 2 });
}

function axisValue(key: string, value: number): string {
  if (key.endsWith("_pct")) return `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })}%`;
  if (key === "field_hours_per_survey" || key === "travel_hours_per_survey" || key === "kardon_processing_hours_per_survey") {
    return `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })} ч`;
  }
  if (key === "expected_yield_t_ha") return `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })} т/га`;
  if (key === "market_price_rub_t") return `${compactNumber(value)} ₽/т`;
  if (key === "labor_rate_rub_h") return `${compactNumber(value)} ₽/ч`;
  return `${compactNumber(value)} ₽`;
}

export function EconomicsPanel({ fieldId }: { fieldId: string }) {
  const [data, setData] = useState<EconomicsData | null>(null);
  const [farm, setFarm] = useState<FarmEconomics | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [presetId, setPresetId] = useState<PresetId>("cost");
  const [sensitivity, setSensitivity] = useState<EconomicsSensitivity | null>(null);
  const [sensitivityError, setSensitivityError] = useState("");
  const [view, setView] = useState<"heat" | "surface">("heat");
  const [reloadNonce, setReloadNonce] = useState(0);

  const apply = (next: EconomicsData) => {
    setData(next);
    setDraft(Object.fromEntries(Object.entries(next.assumptions).map(([k, v]) => [k, String(v)])));
  };

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError("");
    getEconomics(fieldId)
      .then((next) => {
        if (!cancelled) apply(next);
      })
      .catch((exc) => {
        if (!cancelled) setError(friendlyError(exc));
      });
    getFarmEconomics()
      .then((next) => {
        if (!cancelled) setFarm(next);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [fieldId]);

  const preset = SENSITIVITY_PRESETS.find((item) => item.id === presetId) ?? SENSITIVITY_PRESETS[0];

  useEffect(() => {
    let cancelled = false;
    setSensitivity(null);
    setSensitivityError("");
    getEconomicsSensitivity(fieldId, { x: preset.x, y: preset.y, metric: preset.metric, steps: 13 })
      .then((next) => {
        if (!cancelled) setSensitivity(next);
      })
      .catch((exc) => {
        if (!cancelled) setSensitivityError(friendlyError(exc));
      });
    return () => {
      cancelled = true;
    };
  }, [fieldId, preset.x, preset.y, preset.metric, reloadNonce]);

  const save = async () => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const values: Record<string, number> = {};
      for (const [key, raw] of Object.entries(draft)) {
        const num = Number(raw.replace(",", "."));
        if (Number.isFinite(num)) values[key] = num;
      }
      const next = await saveEconomicsAssumptions(fieldId, values);
      apply(next);
      setNotice("Допущения сохранены. Расчёт и графики обновлены.");
      setReloadNonce((value) => value + 1);
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const sensitivityLabels = useMemo(() => {
    if (!sensitivity) return null;
    return {
      xLabels: sensitivity.x.values.map((value) => axisValue(sensitivity.x.key, value)),
      yLabels: sensitivity.y.values.map((value) => axisValue(sensitivity.y.key, value)),
    };
  }, [sensitivity]);

  if (!data) {
    return error ? <Notice tone="error">{error}</Notice> : <LoadingBlock label="Считаем экономику поля…" />;
  }

  const measured = data.measured;
  const cost = data.survey_cost;
  const fieldLabel = (key: string) => data.assumption_labels[key] || key;
  const fieldLabor = cost.field_labor_rub ?? cost.labor_rub;
  const travelLabor = cost.travel_labor_rub ?? 0;
  const costItems = [
    { id: "field", label: "Полевые часы", value: fieldLabor },
    { id: "travel_labor", label: "Дорога (время)", value: travelLabor },
    { id: "travel", label: "Транспорт", value: cost.travel_rub },
    { id: "processing", label: "Обработка в KARDON", value: cost.processing_rub },
    { id: "kardon", label: "Стоимость KARDON", value: cost.kardon_rub },
  ].filter((item) => item.value > 0);
  const waterfallItems = [
    ...costItems.map((item) => ({ ...item, color: undefined })),
    { id: "total", label: "Итого за обследования", value: cost.total_rub, total: true },
  ];
  const waterfall = waterfallItems.length > 1 ? waterfallItems : [{ id: "total", label: "Итого за обследования", value: cost.total_rub, total: true }];

  const maxCostItem = Math.max(1, ...costItems.map((item) => item.value));
  const structureRows = costItems.map((item) => ({
    id: item.id,
    label: item.label,
    value: Math.round((item.value / maxCostItem) * 1000) / 10,
    note: formatRub(item.value),
  }));

  const scenarioCategories = data.loss_scenarios.map((scenario) => scenario.label);
  const comparisonFields = (farm?.fields || []).filter((item) => item.survey_cost.per_ha_rub != null);
  const perHaRows = comparisonFields.map((item) => ({
    id: item.field.field_id,
    label: item.field.name || "Поле",
    value: item.survey_cost.per_ha_rub || 0,
    note: `${formatRub(item.survey_cost.total_rub)} за ${item.measured.surveys} обсл.`,
  }));
  const savedHoursRows = (farm?.fields || []).map((item) => ({
    id: `${item.field.field_id}-hours`,
    label: item.field.name || "Поле",
    value: item.efficiency.saved_hours,
    note: `${formatRub(item.efficiency.saved_rub)} при допущениях`,
  }));

  return (
    <div className="k2-econ">
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Экономика обследований</h2>
            <p>
              Основные показатели и графики — сразу; допущения и точные таблицы раскрываются ниже. Все суммы — оценка при
              указанных допущениях, а не бухгалтерский факт.
            </p>
          </div>
          <div className="k2-link-row">
            <a className="k2-btn is-ghost is-small" href={apiUrl(`/api/intelligence/reports/economics/${fieldId}.pdf`)} target="_blank" rel="noreferrer">
              PDF отчёта
            </a>
            <a className="k2-btn is-ghost is-small" href={apiUrl(`/api/intelligence/reports/economics/${fieldId}.csv`)}>
              CSV
            </a>
          </div>
        </div>
        <div className="k2-cost-grid">
          <div className="k2-cost-main">
            <span className="k2-label">Расчётная стоимость поля</span>
            <b className="k2-big-number">{formatRub(cost.total_rub)}</b>
            <span className="k2-muted">
              {cost.per_ha_rub != null ? `${formatRub(cost.per_ha_rub)} / га` : "площадь не указана"}
              {cost.per_survey_rub != null ? ` · ${formatRub(cost.per_survey_rub)} / обследование` : ""}
            </span>
          </div>
          <div className="k2-split-facts">
            <div>
              <span className="k2-label">Ручной сценарий</span>
              <b>{formatRub(data.baseline.total_rub)}</b>
              <small>{data.baseline.manual_processing_hours_per_survey} ч ручного разбора на обследование</small>
            </div>
            <div>
              <span className="k2-label">Экономия времени в KARDON</span>
              <b>{data.efficiency.saved_hours} ч · {formatRub(data.efficiency.saved_rub)}</b>
              <small>При указанных допущениях; не гарантированный эффект.</small>
            </div>
            <div>
              <span className="k2-label">План и факт</span>
              {data.plan_vs_actual.available ? (
                <>
                  <b>{formatRub(data.plan_vs_actual.actual_cost_rub)}</b>
                  <small>
                    План {formatRub(data.plan_vs_actual.planned_cost_rub)} · отклонение {formatRub(data.plan_vs_actual.delta_rub)}
                  </small>
                </>
              ) : (
                <small>Плановый бюджет не задан — укажите его в допущениях.</small>
              )}
            </div>
          </div>
        </div>
        <div className="kc-chart-grid">
          <WaterfallChart
            title="Из чего складывается стоимость"
            subtitle="Водопад: статьи затрат и итог по полю, ₽"
            items={waterfall}
            name="kardon-economics-waterfall"
            animateKey={`${fieldId}-${cost.total_rub}`}
            footnote="Расчёт по допущениям пользователя; нулевые статьи скрыты."
          />
          <HBarChart
            title="Структура затрат"
            subtitle="Доля статьи относительно наибольшей статьи, %"
            rows={structureRows}
            formatValue={(value) => `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })}%`}
            unit=""
            name="kardon-economics-structure"
            animateKey={`${fieldId}-${cost.total_rub}`}
            footnote="Горизонтальные полосы показывают вклад статей; точные суммы — в подсказке и таблице ниже."
          />
        </div>
        <div className="kc-chart-grid">
          <GroupedBarChart
            title="Ручной разбор и KARDON"
            subtitle="Стоимость обследований поля при текущих допущениях, ₽"
            categories={["Ручной сценарий", "KARDON"]}
            series={[
              {
                id: "cost",
                name: "Стоимость, ₽",
                color: "pollen",
                values: [data.baseline.total_rub, cost.total_rub],
              },
            ]}
            formatY={compactNumber}
            unit="Стоимость, ₽"
            name="kardon-economics-baseline"
            animateKey={`${fieldId}-${cost.total_rub}`}
            footnote="Разница основана на допущении о времени ручного разбора и не является гарантией экономии."
          />
          <GroupedBarChart
            title="План и факт"
            subtitle={data.plan_vs_actual.available ? "Плановый бюджет и расчётная стоимость, ₽" : "Плановый бюджет не задан"}
            categories={["План", "Факт"]}
            series={[
              {
                id: "plan",
                name: "Бюджет, ₽",
                color: "steel",
                values: [data.plan_vs_actual.planned_cost_rub, data.plan_vs_actual.actual_cost_rub],
              },
            ]}
            formatY={compactNumber}
            unit="Бюджет, ₽"
            name="kardon-economics-plan-actual"
            animateKey={`${fieldId}-${cost.total_rub}`}
            footnote="План задаётся в допущениях; факт — расчётная стоимость обследований."
          />
        </div>
        <Disclosure summary="Измеренные данные поля и техники">
          <dl className="k2-facts is-four">
            <div><dt>Площадь</dt><dd>{measured.area_ha} га</dd></div>
            <div><dt>Обследований</dt><dd>{measured.surveys}</dd></div>
            <div><dt>Наблюдений растений</dt><dd>{measured.observations_total}</dd></div>
            <div><dt>Подтверждено</dt><dd>{measured.observations_confirmed}</dd></div>
            <div><dt>Исправлено</dt><dd>{measured.observations_corrected}</dd></div>
            <div><dt>Ждут проверки</dt><dd>{measured.observations_pending}</dd></div>
            <div><dt>Записей ТО</dt><dd>{measured.service_records}</dd></div>
            <div><dt>ТО техники, всего</dt><dd>{formatRub(measured.service_cost_total)}</dd></div>
          </dl>
          <p className="k2-fine">Стоимость обслуживания техники — измеренные записи журнала по всему хозяйству, не привязанные к конкретному полю.</p>
        </Disclosure>
      </section>

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Сценарии потенциальных потерь</h2>
            <p>Порядок величины по площади, урожайности, цене и доле потерь. Не прогноз и не гарантия окупаемости.</p>
          </div>
        </div>
        <GroupedBarChart
          title="Потенциальные и предотвратимые потери"
          subtitle="Три сценария по допущениям, ₽"
          categories={scenarioCategories}
          series={[
            {
              id: "potential",
              name: "Потенциальные потери",
              color: "clay",
              values: data.loss_scenarios.map((scenario) => scenario.potential_loss_rub),
            },
            {
              id: "prevented",
              name: "Предотвратимые при реакции",
              color: "chlorophyll",
              values: data.loss_scenarios.map((scenario) => scenario.prevented_loss_rub),
            },
          ]}
          formatY={compactNumber}
          unit="Сумма, ₽"
          name="kardon-economics-scenarios"
          animateKey={`${fieldId}-${data.loss_scenarios.map((s) => s.potential_loss_rub).join("-")}`}
          footnote="График окупаемости не строится: нет фактической динамики потерь по сезонам. Сценарии показывают только порядок величины при указанных допущениях."
        />
      </section>

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Чувствительность расчёта</h2>
            <p>Как меняется показатель при одновременном изменении двух допущений. Считает то же экономическое ядро, что и основной расчёт.</p>
          </div>
          <div className="kc-split-toggle" role="tablist" aria-label="Вид графика чувствительности">
            <button type="button" className={view === "heat" ? "is-active" : ""} onClick={() => setView("heat")}>2D тепловая карта</button>
            <button type="button" className={view === "surface" ? "is-active" : ""} onClick={() => setView("surface")}>3D поверхность</button>
          </div>
        </div>
        <div className="k2-tabs" role="tablist" aria-label="Сценарий чувствительности">
          {SENSITIVITY_PRESETS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={presetId === item.id}
              className={presetId === item.id ? "is-active" : ""}
              onClick={() => setPresetId(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <p className="k2-fine">{preset.hint}. {sensitivity?.note}</p>
        {sensitivityError ? (
          <Notice tone="error" onClose={() => setSensitivityError("")}>{sensitivityError}</Notice>
        ) : !sensitivity ? (
          <LoadingBlock label="Считаем сетку чувствительности…" />
        ) : sensitivityLabels ? (
          <>
            <div className="k2-analytics-single">
              <div>
                {view === "heat" ? (
                  <HeatmapChart
                    title={sensitivity.metric.label}
                    subtitle={`${sensitivity.x.label} × ${sensitivity.y.label}`}
                    xLabels={sensitivityLabels.xLabels}
                    yLabels={sensitivityLabels.yLabels}
                    matrix={sensitivity.metric.values}
                    xTitle={sensitivity.x.label}
                    yTitle={sensitivity.y.label}
                    formatValue={compactNumber}
                    name="kardon-economics-sensitivity"
                    animateKey={`${fieldId}-${preset.id}-${reloadNonce}`}
                    footnote={`Базовые допущения поля: ${sensitivity.x.label} = ${axisValue(sensitivity.x.key, sensitivity.base.x)}, ${sensitivity.y.label} = ${axisValue(sensitivity.y.key, sensitivity.base.y)}. Диапазоны зависят от базы; значения — сценарный расчёт.`}
                  />
                ) : (
                  <Suspense fallback={<LoadingBlock label="Загружаем 3D-поверхность…" />}>
                    <Surface3D
                      xValues={sensitivity.x.values}
                      yValues={sensitivity.y.values}
                      matrix={sensitivity.metric.values}
                      xLabel={sensitivity.x.label}
                      yLabel={sensitivity.y.label}
                      zLabel={sensitivity.metric.label}
                      formatX={(value) => axisValue(sensitivity.x.key, value)}
                      formatY={(value) => axisValue(sensitivity.y.key, value)}
                      formatZ={compactNumber}
                    />
                    <p className="kc-footnote">
                      Поверхность — та же расчётная сетка; перетаскивайте для поворота, колесо — масштаб. Точные значения — в таблице ниже.
                    </p>
                  </Suspense>
                )}
              </div>
              <Disclosure summary="Таблица значений чувствительности" open={false}>
                <div className="kc-scroll-wrap">
                  <table className="k2-table">
                    <thead>
                      <tr>
                        <th>{sensitivity.y.label}</th>
                        {sensitivity.x.values.map((value) => (
                          <th key={value} className="is-num">{axisValue(sensitivity.x.key, value)}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {sensitivity.metric.values.map((row, rowIndex) => (
                        <tr key={sensitivity.y.values[rowIndex]}>
                          <td>{axisValue(sensitivity.y.key, sensitivity.y.values[rowIndex])}</td>
                          {row.map((value, colIndex) => (
                            <td key={colIndex} className="is-num">{compactNumber(value)}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Disclosure>
            </div>
          </>
        ) : null}
      </section>

      {comparisonFields.length > 1 ? (
        <section className="k2-block">
          <div className="k2-block-head">
            <div>
              <h2>Сравнение полей</h2>
              <p>Сопоставимые расчётные показатели по всем полям при текущих допущениях.</p>
            </div>
          </div>
          <div className="kc-chart-grid">
            <HBarChart
              title="Стоимость обследований на гектар"
              subtitle="Расчёт при допущениях, ₽/га"
              rows={perHaRows}
              formatValue={(value) => `${compactNumber(value)} ₽`}
              unit="₽ / га"
              name="kardon-economics-fields-perha"
              animateKey={reloadNonce}
              footnote="Поля с неуказанной площадью не входят в график."
            />
            <HBarChart
              title="Экономия времени в KARDON"
              subtitle="Сэкономленные часы по полю"
              rows={savedHoursRows}
              formatValue={(value) => `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })} ч`}
              unit="Часы"
              name="kardon-economics-fields-hours"
              animateKey={reloadNonce}
              footnote="Оценка по допущениям; не гарантированный эффект."
            />
          </div>
          <Disclosure summary="Подробная таблица по полям">
            <div className="k2-table-wrap">
              <table className="k2-table">
                <thead>
                  <tr>
                    <th>Поле</th>
                    <th className="is-num">Площадь, га</th>
                    <th className="is-num">Обследований</th>
                    <th className="is-num">Стоимость, ₽</th>
                    <th className="is-num">₽/га</th>
                    <th className="is-num">Ручной сценарий, ₽</th>
                    <th className="is-num">Экономия, ч</th>
                  </tr>
                </thead>
                <tbody>
                  {(farm?.fields || []).map((item) => (
                    <tr key={item.field.field_id}>
                      <td><b>{item.field.name || "Поле"}</b><small className="k2-table-sub">{item.field.crop}</small></td>
                      <td className="is-num">{item.measured.area_ha}</td>
                      <td className="is-num">{item.measured.surveys}</td>
                      <td className="is-num">{formatRub(item.survey_cost.total_rub)}</td>
                      <td className="is-num">{item.survey_cost.per_ha_rub != null ? formatRub(item.survey_cost.per_ha_rub) : "—"}</td>
                      <td className="is-num">{formatRub(item.baseline.total_rub)}</td>
                      <td className="is-num">{item.efficiency.saved_hours}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Disclosure>
        </section>
      ) : null}

      <Disclosure summary="Допущения расчёта — изменить" open={false}>
        <p className="k2-fine k2-disclosure-note">
          Все значения ниже — предположения пользователя. После изменения нажмите «Пересчитать и сохранить» — графики обновятся.
        </p>
        <div className="k2-form-grid is-three">
          {[...PRIMARY_KEYS, ...SCENARIO_KEYS].map((key) => (
            <label key={key} className="k2-field">
              <span>{fieldLabel(key)}</span>
              <input
                type="number"
                min={0}
                step="any"
                value={draft[key] ?? ""}
                onChange={(event) => setDraft((prev) => ({ ...prev, [key]: event.target.value }))}
              />
            </label>
          ))}
        </div>
        <div className="k2-form-actions">
          <button type="button" className="k2-btn" disabled={busy} onClick={() => void save()}>
            {busy ? <Spinner label="Считаем…" /> : "Пересчитать и сохранить"}
          </button>
          <span className="k2-fine">Сохранено: {formatDate(new Date().toISOString(), true)} · локально на этом компьютере</span>
        </div>
      </Disclosure>

      <Disclosure summary="Ограничения расчёта">
        <ul className="k2-limits">
          {data.limitations.map((line) => <li key={line}>{line}</li>)}
        </ul>
      </Disclosure>
    </div>
  );
}
