import { useEffect, useState } from "react";
import { friendlyError, formatDate, formatRub } from "../lib/format";
import { Disclosure, LoadingBlock, Notice, Spinner } from "./shared";
import { getEconomics, saveEconomicsAssumptions, type EconomicsData } from "./workApi";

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

export function EconomicsPanel({ fieldId }: { fieldId: string }) {
  const [data, setData] = useState<EconomicsData | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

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
    return () => {
      cancelled = true;
    };
  }, [fieldId]);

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
      setNotice("Допущения сохранены. Расчёт обновлён.");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  if (!data) {
    return error ? <Notice tone="error">{error}</Notice> : <LoadingBlock label="Считаем экономику поля…" />;
  }

  const measured = data.measured;
  const maxScenario = Math.max(1, ...data.loss_scenarios.map((s) => s.potential_loss_rub));
  const fieldLabel = (key: string) => data.assumption_labels[key] || key;

  return (
    <div className="k2-econ">
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Что известно точно</h2>
            <p>Измеренные данные из паспорта поля, журналов наблюдений и обслуживания техники.</p>
          </div>
          <div className="k2-link-row">
            <a className="k2-btn is-ghost is-small" href={`/api/intelligence/reports/economics/${fieldId}.pdf`} target="_blank" rel="noreferrer">
              PDF отчёта
            </a>
            <a className="k2-btn is-ghost is-small" href={`/api/intelligence/reports/economics/${fieldId}.csv`}>
              CSV
            </a>
          </div>
        </div>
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
      </section>

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Стоимость обследования</h2>
            <p>Расчёт из ставок и часовых допущений, указанных ниже. Не является бухгалтерским фактом.</p>
          </div>
        </div>
        <div className="k2-cost-grid">
          <div className="k2-cost-main">
            <span className="k2-label">Расчётная стоимость поля</span>
            <b className="k2-big-number">{formatRub(data.survey_cost.total_rub)}</b>
            <span className="k2-muted">{data.survey_cost.per_ha_rub != null ? `${formatRub(data.survey_cost.per_ha_rub)} / га` : "площадь не указана"}</span>
          </div>
          <dl className="k2-breakdown">
            <div><dt>Полевые часы и дорога</dt><dd>{formatRub(data.survey_cost.labor_rub)}</dd></div>
            <div><dt>Транспорт</dt><dd>{formatRub(data.survey_cost.travel_rub)}</dd></div>
            <div><dt>Обработка данных</dt><dd>{formatRub(data.survey_cost.processing_rub)}</dd></div>
            <div><dt>Стоимость KARDON на поле</dt><dd>{formatRub(data.survey_cost.kardon_rub)}</dd></div>
            <div className="is-total"><dt>Итого</dt><dd>{formatRub(data.survey_cost.total_rub)}</dd></div>
          </dl>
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
              <small>Плановый бюджет не задан. Укажите его в допущениях, чтобы увидеть отклонение.</small>
            )}
          </div>
        </div>
      </section>

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Сценарии потенциальных потерь</h2>
            <p>Оценка порядка величины по площади, урожайности, цене и доле потерь. Не прогноз и не гарантия.</p>
          </div>
        </div>
        <div className="k2-scenario-list">
          {data.loss_scenarios.map((scenario) => (
            <div className="k2-scenario" key={scenario.id}>
              <div className="k2-scenario-head">
                <b>{scenario.label}</b>
                <span>{scenario.loss_pct}% потерь · предотвратимо до {formatRub(scenario.prevented_loss_rub)} при реакции {scenario.response_effectiveness_pct}%</span>
                <strong>{formatRub(scenario.potential_loss_rub)}</strong>
              </div>
              <div className="k2-bar" aria-hidden="true">
                <i style={{ width: `${Math.max(4, (scenario.potential_loss_rub / maxScenario) * 100)}%` }} />
              </div>
            </div>
          ))}
        </div>
      </section>

      <Disclosure summary="Допущения расчёта — изменить" open={false}>
        <p className="k2-fine k2-disclosure-note">
          Все значения ниже — предположения пользователя. После изменения нажмите «Пересчитать и сохранить».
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
