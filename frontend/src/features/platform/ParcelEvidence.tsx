import { useState } from "react";
import { pl, type Parcel } from "../../lib/platformApi";
import { Notice } from "../shared";
import { FieldLabel } from "./common";

type EvidenceKey = [string, string, string, "number" | "text"];
const SOIL_SPEC: EvidenceKey[] = [
  ["ph_kcl", "pH KCl", "", "number"],
  ["moisture_pct", "Влажность", "%", "number"],
  ["organic_pct", "Органическое вещество", "%", "number"],
  ["n_mg_kg", "Азот N", "мг/кг", "number"],
  ["p_mg_kg", "Фосфор P", "мг/кг", "number"],
  ["k_mg_kg", "Калий K", "мг/кг", "number"],
  ["contamination", "Загрязнение", "", "text"],
];
const CLIMATE_SPEC: EvidenceKey[] = [
  ["avg_temp_c", "Средняя температура", "°C", "number"],
  ["precipitation_mm_year", "Осадки", "мм/год", "number"],
];

type EvidenceState = "confirmed" | "preliminary" | "none";

function evidenceState(data: Record<string, unknown>, spec: EvidenceKey[]): EvidenceState {
  const hasValue = spec.some(([key]) => data[key] !== undefined && data[key] !== null && String(data[key]).trim() !== "");
  if (!hasValue) return "none";
  return data.confirmed === true ? "confirmed" : "preliminary";
}

function StatePill({ state }: { state: EvidenceState }) {
  const label = state === "confirmed" ? "подтверждено" : state === "preliminary" ? "предварительное" : "нет данных";
  const cls = state === "confirmed" ? "is-confirmed_fact" : state === "preliminary" ? "is-assumption" : "is-observation";
  return <span className={`pf-kind ${cls}`}>{label}</span>;
}

function EvidenceBlock({ title, data, spec, onEdit }: { title: string; data: Record<string, unknown>; spec: EvidenceKey[]; onEdit: () => void }) {
  const state = evidenceState(data, spec);
  const hasValue = ([key]: EvidenceKey) => data[key] !== undefined && data[key] !== null && String(data[key]).trim() !== "";
  const rows = spec.filter(hasValue);
  const missing = spec.filter((item) => !hasValue(item));
  const meta = [
    data.source ? `источник: ${String(data.source)}` : "",
    data.method ? `метод: ${String(data.method)}` : "",
    data.measured_at ? `дата: ${String(data.measured_at)}` : "",
  ].filter(Boolean);
  return (
    <div>
      <h3>{title} <StatePill state={state} /></h3>
      {rows.length ? (
        <dl className="pf-dl">
          {rows.map(([key, label, unit]) => <div key={key}><dt>{label}</dt><dd>{String(data[key])}{unit ? ` ${unit}` : ""}</dd></div>)}
        </dl>
      ) : (
        <p className="pf-muted">Нет данных. Приложение хранит сведения, поступившие от специалистов или из документов, и не выводит плодородие из цвета снимка или 3D-рельефа. <button type="button" className="pf-btn is-ghost is-small" onClick={onEdit}>Добавить сведения</button></p>
      )}
      {rows.length && missing.length ? (
        <p className="pf-muted pf-small">Не указано: {missing.map(([, label]) => label).join(", ")}. Отсутствие показателя не заменяется нулём или нормой.</p>
      ) : null}
      {meta.length ? <p className="pf-muted pf-small">{meta.join(" · ")}</p> : null}
      {data.note ? <p className="pf-muted pf-small">{String(data.note)}</p> : null}
    </div>
  );
}

function emptyForm(parcel: Parcel): Record<string, string> {
  const soil = parcel.soil || {};
  const climate = parcel.climate || {};
  const form: Record<string, string> = {};
  for (const [key] of SOIL_SPEC) form[`soil_${key}`] = soil[key] == null ? "" : String(soil[key]);
  for (const [key] of CLIMATE_SPEC) form[`climate_${key}`] = climate[key] == null ? "" : String(climate[key]);
  form.soil_source = String(soil.source || "");
  form.soil_method = String(soil.method || "");
  form.soil_measured_at = String(soil.measured_at || "");
  form.soil_note = String(soil.note || "");
  form.soil_confirmed = soil.confirmed === true ? "1" : "";
  form.climate_source = String(climate.source || "");
  form.climate_measured_at = String(climate.measured_at || "");
  form.climate_note = String(climate.note || "");
  form.climate_confirmed = climate.confirmed === true ? "1" : "";
  return form;
}

function applyEvidence(base: Record<string, unknown>, form: Record<string, string>, prefix: string, spec: EvidenceKey[]): Record<string, unknown> | string {
  const out = { ...base };
  for (const [key, label, , kind] of spec) {
    const raw = (form[`${prefix}_${key}`] || "").trim();
    if (!raw) {
      delete out[key];
      continue;
    }
    if (kind === "number") {
      const value = Number(raw.replace(",", "."));
      if (!Number.isFinite(value)) return `${label}: укажите число.`;
      out[key] = value;
    } else {
      out[key] = raw;
    }
  }
  for (const [field, formKey] of [["source", "source"], ["measured_at", "measured_at"], ["note", "note"], ["method", "method"]] as const) {
    const value = (form[`${prefix}_${formKey}`] || "").trim();
    if (formKey === "method" && prefix === "climate") continue;
    if (value) out[field] = value;
    else delete out[field];
  }
  if (form[`${prefix}_confirmed`]) out.confirmed = true;
  else delete out.confirmed;
  return out;
}

export function ParcelEvidence({ parcel, onSaved }: { parcel: Parcel; onSaved: () => void }) {
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const startEdit = () => {
    setForm(emptyForm(parcel));
    setError("");
    setNotice("");
    setEditing(true);
  };

  const save = async () => {
    const soil = applyEvidence(parcel.soil || {}, form, "soil", SOIL_SPEC);
    if (typeof soil === "string") { setError(soil); return; }
    const climate = applyEvidence(parcel.climate || {}, form, "climate", CLIMATE_SPEC);
    if (typeof climate === "string") { setError(climate); return; }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await pl.updateParcel(parcel.id, { soil, climate });
      setNotice("Сведения участка сохранены. Неподтверждённые значения помечены как предварительные.");
      setEditing(false);
      onSaved();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Не удалось сохранить сведения участка.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="pf-panel" id="parcel-evidence">
      <div className="pf-panel-head">
        <div>
          <span className="pf-eyebrow mono">паспорт участка</span>
          <h2>Почвенные и климатические сведения</h2>
          <p className="pf-muted">Документарные данные специалистов и лабораторных протоколов. Три состояния: подтверждено, предварительное, нет данных. Цвет снимка, LiDAR и 3D-рельеф не превращаются в химические показатели.</p>
        </div>
        <div className="pf-actions">
          <button type="button" className="pf-btn is-small" disabled={busy} onClick={() => (editing ? setEditing(false) : startEdit())}>{editing ? "Скрыть форму" : "Добавить/изменить сведения"}</button>
        </div>
      </div>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <div className="pf-grid-2">
        <EvidenceBlock title="Почвенные сведения" data={parcel.soil || {}} spec={SOIL_SPEC} onEdit={startEdit} />
        <EvidenceBlock title="Климатические ориентиры" data={parcel.climate || {}} spec={CLIMATE_SPEC} onEdit={startEdit} />
      </div>
      {editing ? (
        <div className="pf-evidence-form">
          <h3>Внести сведения специалиста</h3>
          <div className="pf-cost-grid">
            {SOIL_SPEC.map(([key, label, unit, kind]) => (
              <FieldLabel key={key} label={`${label}${unit ? `, ${unit}` : ""}`}>
                <input type={kind === "number" ? "number" : "text"} step="any" value={form[`soil_${key}`] || ""} onChange={(event) => setForm({ ...form, [`soil_${key}`]: event.target.value })} />
              </FieldLabel>
            ))}
          </div>
          <div className="pf-cost-grid">
            <FieldLabel label="Источник почвенных сведений"><input value={form.soil_source || ""} onChange={(event) => setForm({ ...form, soil_source: event.target.value })} placeholder="протокол/лаборатория/специалист" /></FieldLabel>
            <FieldLabel label="Метод"><input value={form.soil_method || ""} onChange={(event) => setForm({ ...form, soil_method: event.target.value })} placeholder="ГОСТ/полевой метод" /></FieldLabel>
            <FieldLabel label="Дата измерения"><input type="date" value={form.soil_measured_at || ""} onChange={(event) => setForm({ ...form, soil_measured_at: event.target.value })} /></FieldLabel>
            <FieldLabel label="Примечание"><input value={form.soil_note || ""} onChange={(event) => setForm({ ...form, soil_note: event.target.value })} /></FieldLabel>
          </div>
          <label className="pf-check"><input type="checkbox" checked={Boolean(form.soil_confirmed)} onChange={(event) => setForm({ ...form, soil_confirmed: event.target.checked ? "1" : "" })} /> Почвенные сведения подтверждены специалистом</label>
          <h3>Климатические ориентиры</h3>
          <div className="pf-cost-grid">
            {CLIMATE_SPEC.map(([key, label, unit]) => (
              <FieldLabel key={key} label={`${label}, ${unit}`}>
                <input type="number" step="any" value={form[`climate_${key}`] || ""} onChange={(event) => setForm({ ...form, [`climate_${key}`]: event.target.value })} />
              </FieldLabel>
            ))}
            <FieldLabel label="Источник климатических данных"><input value={form.climate_source || ""} onChange={(event) => setForm({ ...form, climate_source: event.target.value })} placeholder="станция/архив/специалист" /></FieldLabel>
            <FieldLabel label="Дата/период"><input value={form.climate_measured_at || ""} onChange={(event) => setForm({ ...form, climate_measured_at: event.target.value })} /></FieldLabel>
            <FieldLabel label="Примечание"><input value={form.climate_note || ""} onChange={(event) => setForm({ ...form, climate_note: event.target.value })} /></FieldLabel>
          </div>
          <label className="pf-check"><input type="checkbox" checked={Boolean(form.climate_confirmed)} onChange={(event) => setForm({ ...form, climate_confirmed: event.target.checked ? "1" : "" })} /> Климатические данные подтверждены специалистом</label>
          <div className="pf-actions">
            <button type="button" className="pf-btn is-primary is-small" disabled={busy} onClick={() => void save()}>{busy ? "Сохраняем…" : "Сохранить сведения"}</button>
            <button type="button" className="pf-btn is-small" disabled={busy} onClick={() => setEditing(false)}>Отмена</button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
