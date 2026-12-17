import { useEffect, useMemo, useState } from "react";
import { HBarChart } from "../../charts/core";
import { friendlyError } from "../../lib/format";
import { pl } from "../../lib/platformApi";
import { Notice } from "../shared";
import { FieldLabel, useLoad } from "./common";

type EconomicsResult = {
  field: { field_id: string; name: string; crop: string; area_ha: number };
  measured: { area_ha: number; surveys: number; observations_total: number; observations_confirmed: number };
  assumptions: Record<string, number>;
  per_survey?: {
    before_hours: number;
    after_hours: number;
    before_cost_rub: number;
    after_cost_rub: number;
    time_delta_hours: number;
    process_savings_rub: number;
    field_software_cost_rub: number;
  };
  baseline: { total_rub: number; per_ha_rub: number | null };
  survey_cost: { total_rub: number; per_ha_rub: number | null };
  efficiency: { saved_hours: number; saved_rub: number; known_savings: boolean };
  plan_vs_actual: { planned_cost_rub: number; actual_cost_rub: number; delta_rub: number | null; available: boolean };
  limitations: string[];
};

type FormState = {
  labor_rate_rub_h: string;
  travel_cost_rub_per_survey: string;
  field_hours_per_survey: string;
  travel_hours_per_survey: string;
  manual_processing_hours_per_survey: string;
  kardon_processing_hours_per_survey: string;
  kardon_cost_rub_per_field: string;
  planned_cost_rub: string;
};

const FORM_KEYS: Array<keyof FormState> = [
  "labor_rate_rub_h",
  "travel_cost_rub_per_survey",
  "field_hours_per_survey",
  "travel_hours_per_survey",
  "manual_processing_hours_per_survey",
  "kardon_processing_hours_per_survey",
  "kardon_cost_rub_per_field",
  "planned_cost_rub",
];

const EMPTY_FORM: FormState = {
  labor_rate_rub_h: "",
  travel_cost_rub_per_survey: "",
  field_hours_per_survey: "",
  travel_hours_per_survey: "",
  manual_processing_hours_per_survey: "",
  kardon_processing_hours_per_survey: "",
  kardon_cost_rub_per_field: "",
  planned_cost_rub: "",
};

function num(value: string): number {
  const parsed = Number(String(value).replace(",", "."));
  return Number.isFinite(parsed) ? parsed : 0;
}

function rub(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${Math.round(value).toLocaleString("ru-RU")} ₽`;
}

function hours(value: number): string {
  return `${Number(value.toFixed(2)).toLocaleString("ru-RU")} ч`;
}

export function FieldEconomicsCalculator({ fieldId }: { fieldId: string }) {
  const { data, error: loadError, loading, reload, setData } = useLoad<EconomicsResult>(
    () => pl.fieldEconomics(fieldId) as unknown as Promise<EconomicsResult>,
    [fieldId],
  );
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    setNotice("");
    setError("");
    setForm(EMPTY_FORM);
  }, [fieldId]);

  useEffect(() => {
    if (!data?.assumptions) return;
    const next = { ...EMPTY_FORM };
    for (const key of FORM_KEYS) next[key] = String(data.assumptions[key] ?? "");
    setForm(next);
  }, [data?.assumptions]);

  const save = async () => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const values: Record<string, number> = {};
      for (const key of FORM_KEYS) {
        if (String(form[key]).trim() === "") throw new Error("Заполните все числовые поля или нажмите «PDF», чтобы оставить сохранённые допущения.");
        const parsed = num(form[key]);
        if (parsed < 0) throw new Error("Допущения не могут быть отрицательными.");
        values[key] = parsed;
      }
      const saved = (await pl.saveFieldEconomics(fieldId, values)) as unknown as EconomicsResult;
      setData(saved);
      setNotice("Сценарий сохранён. Итог по полю считается по измеренным обследованиям; справочный расчёт — за одно обследование.");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const summary = useMemo(() => {
    if (!data) return null;
    const perSurvey = data.per_survey;
    if (!perSurvey) return null;
    const surveys = Number(data.measured.surveys || 0);
    const countedSurveys = surveys > 0 ? surveys : 1;
    const before = surveys ? data.baseline.total_rub : perSurvey.before_cost_rub;
    const after = surveys ? data.survey_cost.total_rub : perSurvey.after_cost_rub + perSurvey.field_software_cost_rub;
    const beforeHours = perSurvey.before_hours * countedSurveys;
    const afterHours = perSurvey.after_hours * countedSurveys;
    const delta = before - after;
    const area = Number(data.measured.area_ha || data.field.area_ha || 0);
    const perHa = surveys > 0 && area > 0 ? data.survey_cost.per_ha_rub : null;
    return { surveys, countedSurveys, before, after, beforeHours, afterHours, delta, area, perHa, perSurvey };
  }, [data]);

  if (loading && !data) {
    return (
      <section className="pf-panel">
        <p className="pf-muted">Загружаем расчёт стоимости обследования…</p>
      </section>
    );
  }
  if (loadError && !data) {
    return (
      <section className="pf-panel">
        <Notice tone="error" action={<button type="button" className="pf-btn is-small" onClick={reload}>Повторить</button>}>
          {loadError}
        </Notice>
      </section>
    );
  }
  if (!data || !summary) return null;

  const hasSurveys = summary.surveys > 0;
  const periodLabel = hasSurveys ? `за ${summary.surveys} обсл.` : "справочно за 1 обсл.";
  const chartFootnote = hasSurveys
    ? `Измерено обследований: ${summary.surveys}. Стоимость KARDON на поле включена в строку «С KARDON». Сценарный расчёт по допущениям, не гарантия экономии.`
    : "Обследований в журнале пока нет — итог по полю не рассчитан. Показан справочный расчёт за одно обследование.";
  const deltaTone = summary.delta >= 0 ? "pf-positive" : "pf-negative";

  return (
    <section className="pf-panel pf-economics">
      <div className="pf-panel-head">
        <div>
          <span className="pf-eyebrow mono">экономика поля</span>
          <h2>Стоимость обследования и подготовки решения</h2>
        </div>
        <div className="pf-actions">
          <button type="button" className="pf-btn is-primary is-small" disabled={busy} onClick={() => void save()}>
            {busy ? "Сохраняем…" : "Сохранить сценарий"}
          </button>
          <a className="pf-btn is-small" href={pl.fieldEconomicsPdfUrl(fieldId)} target="_blank" rel="noreferrer">PDF</a>
          <a className="pf-btn is-small" href={pl.fieldEconomicsCsvUrl(fieldId)} target="_blank" rel="noreferrer">CSV</a>
        </div>
      </div>
      <p className="pf-muted pf-small">
        Известные данные подставлены автоматически: {Number(data.measured.area_ha || data.field.area_ha || 0).toLocaleString("ru-RU")} га
        {data.field.crop ? ` · ${data.field.crop}` : ""} · обследований в журнале: {data.measured.surveys} ·
        наблюдений: {data.measured.observations_total}. Допущения редактируются и сохраняются для этого поля.
      </p>
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}

      <div className="pf-form-grid is-3">
        <FieldLabel label="Ручной разбор, ч/обсл.">
          <input type="number" min="0" step="0.1" value={form.manual_processing_hours_per_survey} onChange={(event) => setForm({ ...form, manual_processing_hours_per_survey: event.target.value })} />
        </FieldLabel>
        <FieldLabel label="Обработка в KARDON, ч/обсл.">
          <input type="number" min="0" step="0.1" value={form.kardon_processing_hours_per_survey} onChange={(event) => setForm({ ...form, kardon_processing_hours_per_survey: event.target.value })} />
        </FieldLabel>
        <FieldLabel label="Ставка труда, ₽/ч">
          <input type="number" min="0" step="10" value={form.labor_rate_rub_h} onChange={(event) => setForm({ ...form, labor_rate_rub_h: event.target.value })} />
        </FieldLabel>
        <FieldLabel label="Прочие расходы, ₽/обсл.">
          <input type="number" min="0" step="10" value={form.travel_cost_rub_per_survey} onChange={(event) => setForm({ ...form, travel_cost_rub_per_survey: event.target.value })} />
        </FieldLabel>
      </div>
      <details className="pf-calc-details">
        <summary>Детализация допущений</summary>
        <div className="pf-form-grid is-3">
          <FieldLabel label="Полевые часы, ч/обсл.">
            <input type="number" min="0" step="0.1" value={form.field_hours_per_survey} onChange={(event) => setForm({ ...form, field_hours_per_survey: event.target.value })} />
          </FieldLabel>
          <FieldLabel label="Дорога, ч/обсл.">
            <input type="number" min="0" step="0.1" value={form.travel_hours_per_survey} onChange={(event) => setForm({ ...form, travel_hours_per_survey: event.target.value })} />
          </FieldLabel>
          <FieldLabel label="Стоимость KARDON на поле, ₽">
            <input type="number" min="0" step="100" value={form.kardon_cost_rub_per_field} onChange={(event) => setForm({ ...form, kardon_cost_rub_per_field: event.target.value })} />
          </FieldLabel>
          <FieldLabel label="Плановый бюджет на поле, ₽ (необязательно)">
            <input type="number" min="0" step="100" value={form.planned_cost_rub} onChange={(event) => setForm({ ...form, planned_cost_rub: event.target.value })} />
          </FieldLabel>
        </div>
      </details>

      <div className="pf-summary-strip">
        <div><span>Базовый процесс, {periodLabel}</span><b>{rub(summary.before)}</b><small>{hours(summary.beforeHours)} · ручной разбор</small></div>
        <div><span>С KARDON, {periodLabel}</span><b>{rub(summary.after)}</b><small>{hours(summary.afterHours)} · включая стоимость KARDON на поле</small></div>
        <div><span>Разница</span><b className={deltaTone}>{rub(summary.delta)}</b><small>{summary.delta >= 0 ? "сценарная экономия" : "сценарий дороже базового"} · время {hours(summary.perSurvey.time_delta_hours * summary.countedSurveys)}</small></div>
        <div><span>На гектар</span><b>{summary.perHa === null ? "—" : `${Math.round(summary.perHa).toLocaleString("ru-RU")} ₽/га`}</b><small>{hasSurveys ? `площадь ${summary.area.toLocaleString("ru-RU")} га` : "нет обследований для итога по полю"}</small></div>
      </div>

      <HBarChart
        title="Стоимость процесса, ₽"
        subtitle={hasSurveys ? `За ${summary.surveys} обследований по сохранённым допущениям` : "Справочно за одно обследование"}
        footnote={chartFootnote}
        rows={[
          { id: "before", label: "Базовый процесс", value: summary.before, color: "steel", note: hours(summary.beforeHours) },
          { id: "after", label: "С KARDON", value: summary.after, color: "chlorophyll", note: hours(summary.afterHours) },
        ]}
        formatValue={(value) => `${Math.round(value).toLocaleString("ru-RU")} ₽`}
        unit="₽"
      />
      {data.plan_vs_actual.available ? (
        <p className="pf-muted pf-small">
          План: {rub(data.plan_vs_actual.planned_cost_rub)} · расчёт по обследованиям: {rub(data.plan_vs_actual.actual_cost_rub)} · отклонение: {rub(data.plan_vs_actual.delta_rub)}.
        </p>
      ) : null}
      <details className="pf-calc-details">
        <summary>Единицы, источники и ограничения</summary>
        <p className="pf-muted pf-small">
          Деньги — рубли РФ, время — часы, площадь — гектары. Ставка, часы, транспорт и стоимость KARDON — редактируемые допущения;
          площадь, культура и число обследований — данные поля. Формула: время × ставка + прочие расходы; сравнение базового процесса и процесса с KARDON.
        </p>
        <ul className="pf-reasons is-warn">
          {(data.limitations || []).slice(0, 3).map((line, index) => <li key={index}>{line}</li>)}
        </ul>
      </details>
    </section>
  );
}
