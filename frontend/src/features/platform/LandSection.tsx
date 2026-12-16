import { useEffect, useMemo, useState } from "react";
import { LocalImagery } from "../../components/LocalImagery";
import { ParcelMaterials } from "./ParcelMaterials";
import { getParcelImagery, type ImageryItem } from "../../lib/api";
import { friendlyError, formatDate } from "../../lib/format";
import { MEMORY_KIND_LABELS, pl, type ContextEvent, type Field, type MemoryEntry, type Observation, type Parcel, type ProductionRecord, type PlatformDocument } from "../../lib/platformApi";
import { EmptyState, LoadingBlock, Notice, PageHeader } from "../shared";
import { FieldLabel, KindPill, Rub, useLoad, type PlatformCtx } from "./common";
import { ContextTimeline, LandGenesisPanel } from "./GenesisPanels";

type FieldDetail = Field & { observations: Observation[]; memory: MemoryEntry[]; documents: PlatformDocument[]; production: ProductionRecord[]; parcel?: Parcel; timeline?: ContextEvent[] };
type ParcelDetail = Parcel & { documents: PlatformDocument[]; memory: MemoryEntry[]; observations: Observation[]; fields: Field[]; total_cost: number };

const COST_LABELS: Record<string, string> = {
  "Агрохимическое обследование": "Агрохимическое обследование",
  "Расчистка и выравнивание": "Расчистка и выравнивание",
  "Известкование (предварительно)": "Известкование (предварительно)",
  "Дискование и посев": "Дискование и посев",
  "Контрольные наблюдения": "Контрольные наблюдения",
};

export function LandSection({ ctx }: { ctx: PlatformCtx }) {
  const [selection, setSelection] = useState<{ kind: "field" | "parcel"; id: string } | null>(null);
  const [showAdd, setShowAdd] = useState<"field" | "parcel" | "">("");
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [addForm, setAddForm] = useState({ name: "", crop: "", area_ha: "", purpose: "", description: "" });
  const [costs, setCosts] = useState<Record<string, string>>({});
  const [parcelImagery, setParcelImagery] = useState<ImageryItem[]>([]);
  const [visibleImagery, setVisibleImagery] = useState<Record<string, boolean>>({});
  const overviewLoad = useLoad(() => pl.overview(ctx.enterpriseId), [ctx.enterpriseId, ctx.version]);
  const fields = overviewLoad.data?.fields || [];
  const parcels = overviewLoad.data?.parcels || [];
  const departments = overviewLoad.data?.departments || [];
  const candidate = parcels.find((item) => item.status === "candidate");
  const effective = useMemo(() => {
    if (selection) return selection;
    if (ctx.tab === "fields" && fields[0]) return { kind: "field" as const, id: fields[0].id };
    if (ctx.item) {
      const f = fields.find((x) => x.id === ctx.item);
      if (f) return { kind: "field" as const, id: ctx.item };
      const p = parcels.find((x) => x.id === ctx.item);
      if (p) return { kind: "parcel" as const, id: ctx.item };
    }
    if (fields[0]) return { kind: "field" as const, id: fields[0].id };
    if (candidate) return { kind: "parcel" as const, id: candidate.id };
    return parcels[0] ? { kind: "parcel" as const, id: parcels[0].id } : null;
  }, [selection, ctx.item, ctx.tab, fields, parcels, candidate]);

  const fieldLoad = useLoad<FieldDetail | null>(() => effective?.kind === "field" ? pl.fieldDetail(effective.id) : Promise.resolve(null), [effective?.kind, effective?.id, ctx.version]);
  const parcelLoad = useLoad<ParcelDetail | null>(() => effective?.kind === "parcel" ? pl.parcelDetail(effective.id) : Promise.resolve(null), [effective?.kind, effective?.id, ctx.version]);
  const field = fieldLoad.data;
  const parcel = parcelLoad.data;
  const latestPlantObservation = field ? (field.observations.find((item) => item.review_status === "confirmed" || item.review_status === "corrected") || field.observations[0]) : undefined;

  useEffect(() => {
    if (parcel) {
      const base: Record<string, string> = {};
      for (const [key, value] of Object.entries(parcel.cost_assumptions || {})) {
        if (key === "note" || key === "currency") continue;
        base[key] = String(value);
      }
      setCosts(base);
    }
  }, [parcel?.id]);

  useEffect(() => {
    if (ctx.item && ctx.tab !== "fields") {
      if (fields.some((f) => f.id === ctx.item)) setSelection({ kind: "field", id: ctx.item });
      else if (parcels.some((p) => p.id === ctx.item)) setSelection({ kind: "parcel", id: ctx.item });
    }
  }, [ctx.item, ctx.tab, fields, parcels]);

  useEffect(() => {
    let cancelled = false;
    if (!parcel?.id || ctx.enterprise?.is_demo) {
      setParcelImagery([]);
      return;
    }
    getParcelImagery(parcel.id)
      .then((res) => { if (!cancelled) setParcelImagery(res.items); })
      .catch(() => { if (!cancelled) setParcelImagery([]); });
    return () => { cancelled = true; };
  }, [parcel?.id, ctx.enterprise?.is_demo]);

  const reloadImagery = async () => {
    if (!parcel?.id || ctx.enterprise?.is_demo) return;
    try {
      const res = await getParcelImagery(parcel.id);
      setParcelImagery(res.items);
    } catch {
      setParcelImagery([]);
    }
  };

  const reload = () => { overviewLoad.reload(); fieldLoad.reload(); parcelLoad.reload(); ctx.bump(); };

  const add = async () => {
    if (!addForm.name.trim()) { setError("Укажите название."); return; }
    setBusy("add"); setError(""); setMessage("");
    try {
      if (showAdd === "field") {
        const dep = departments.find((d) => d.kind === "crop");
        const created = await pl.createField(ctx.enterpriseId, { name: addForm.name, crop: addForm.crop, area_ha: Number(addForm.area_ha) || 0, department_id: dep?.id || "", notes: addForm.description }) as Field;
        setSelection({ kind: "field", id: created.id });
        setMessage("Поле добавлено.");
      } else {
        const created = await pl.createParcel(ctx.enterpriseId, { name: addForm.name, area_ha: Number(addForm.area_ha) || 0, purpose: addForm.purpose, description: addForm.description, status: "candidate", cost_assumptions: { note: "Учебные/предварительные допущения" } });
        setSelection({ kind: "parcel", id: created.id });
        setMessage("Земельный участок добавлен.");
      }
      setAddForm({ name: "", crop: "", area_ha: "", purpose: "", description: "" });
      setShowAdd(""); reload();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const saveCosts = async () => {
    if (!parcel) return;
    setBusy("costs"); setError(""); setMessage("");
    try {
      const payload: Record<string, unknown> = { note: parcel.cost_assumptions?.note || "Учебные допущения" };
      for (const [key, value] of Object.entries(costs)) payload[key] = Number(String(value).replace(",", ".")) || 0;
      const updated = await pl.updateParcel(parcel.id, { cost_assumptions: payload });
      setMessage(`Смета пересчитана: ${Number(updated.total_cost || 0).toLocaleString("ru-RU")} ₽. Это предварительные учебные допущения.`);
      parcelLoad.reload(); ctx.bump();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  if (overviewLoad.loading && !overviewLoad.data) return <div className="pf-view"><LoadingBlock label="Загружаем земельные данные…" /></div>;
  if (overviewLoad.error) return <div className="pf-view"><Notice tone="error" action={<button type="button" className="pf-btn" onClick={reload}>Повторить</button>}>{overviewLoad.error}</Notice></div>;

  return (
    <div className="pf-view">
      <PageHeader
        meta="Земля"
        title="Земля"
        description="Поля, участки, документы и оценка освоения. Недостающие сведения показываются отдельно от фактов."
        actions={
          <details className="pf-menu">
            <summary className="pf-btn is-primary">+ Добавить</summary>
            <div className="pf-menu-list">
              <button type="button" onClick={() => setShowAdd(showAdd === "field" ? "" : "field")}>Поле</button>
              <button type="button" onClick={() => setShowAdd(showAdd === "parcel" ? "" : "parcel")}>Земельный участок</button>
            </div>
          </details>
        }
      />
      {message ? <Notice tone="ok" onClose={() => setMessage("")}>{message}</Notice> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {showAdd ? (
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>{showAdd === "field" ? "Новое поле" : "Новый земельный участок"}</h2></div>
          <div className="pf-form-grid is-3">
            <FieldLabel label="Название *"><input value={addForm.name} onChange={(e) => setAddForm({ ...addForm, name: e.target.value })} /></FieldLabel>
            {showAdd === "field" ? <FieldLabel label="Культура"><input value={addForm.crop} onChange={(e) => setAddForm({ ...addForm, crop: e.target.value })} /></FieldLabel> : <FieldLabel label="Назначение"><input value={addForm.purpose} onChange={(e) => setAddForm({ ...addForm, purpose: e.target.value })} /></FieldLabel>}
            <FieldLabel label="Площадь, га"><input type="number" value={addForm.area_ha} onChange={(e) => setAddForm({ ...addForm, area_ha: e.target.value })} /></FieldLabel>
          </div>
          <FieldLabel label="Описание / история"><input value={addForm.description} onChange={(e) => setAddForm({ ...addForm, description: e.target.value })} /></FieldLabel>
          <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy === "add"} onClick={() => void add()}>{busy === "add" ? "Сохраняем…" : "Добавить"}</button><button type="button" className="pf-btn is-ghost" onClick={() => setShowAdd("")}>Отмена</button></div>
        </section>
      ) : null}

      <div className="pf-split">
        <aside className="pf-side">
          <div className="pf-side-group-title">Поля с паспортом</div>
          {fields.map((f) => (
            <button key={f.id} type="button" className={`pf-equipment-row${effective?.kind === "field" && effective.id === f.id ? " is-active" : ""}`} onClick={() => setSelection({ kind: "field", id: f.id })}>
              <span className="pf-equipment-row-top"><b>{f.name}</b><span className="pf-muted">{Number(f.area_ha).toFixed(1)} га</span></span>
              <small>{f.crop || "культура не указана"} · {f.department_name || "без подразделения"}</small>
            </button>
          ))}
          <div className="pf-side-group-title">Земельные участки</div>
          {parcels.map((p) => (
            <button key={p.id} type="button" className={`pf-equipment-row${effective?.kind === "parcel" && effective.id === p.id ? " is-active" : ""}`} onClick={() => setSelection({ kind: "parcel", id: p.id })}>
              <span className="pf-equipment-row-top"><b>{p.name}</b>{p.status === "candidate" ? <span className="pf-kind is-assumption">освоение</span> : <span className="pf-muted">{Number(p.area_ha).toFixed(1)} га</span>}</span>
              <small>{p.status === "candidate" ? `предварительная оценка · ${p.area_ha} га` : p.purpose || "используется"}</small>
            </button>
          ))}
          {!fields.length && !parcels.length ? <p className="pf-muted">Полей и участков пока нет. Создайте их или откройте демо-хозяйство.</p> : null}
        </aside>

        <div className="pf-main">
          {effective?.kind === "field" ? (
            fieldLoad.loading && !field ? <LoadingBlock label="Открываем карточку поля…" /> : field ? (
              <>
                <section className="pf-panel">
                  <div className="pf-panel-head">
                    <div><span className="pf-eyebrow mono">паспорт поля</span><h2>{field.name}</h2><p className="pf-muted">{field.crop || "культура не указана"} · {field.area_ha} га · {field.soil || "почва не указана"}</p></div>
                    <div className="pf-actions">
                      <button type="button" className="pf-btn is-primary is-small" onClick={() => ctx.go("production", { item: field.id })}>Добавить фотографии растений</button>
                      <a className="pf-btn is-small" href={pl.reportFieldUrl(field.id)} target="_blank" rel="noreferrer">Паспорт PDF</a>
                      <a className="pf-btn is-small" href={pl.reportFieldCsvUrl(field.id)} target="_blank" rel="noreferrer">Наблюдения CSV</a>
                    </div>
                  </div>
                  <p>{field.notes || "Примечание не заполнено."}</p>
                  {latestPlantObservation ? (
                    <div className="pf-memory-card">
                      <div className="pf-memory-card-top"><KindPill kind="observation" label="Последнее наблюдение растений" /><span className="pf-muted">{formatDate(latestPlantObservation.observed_at)}</span></div>
                      <b>{latestPlantObservation.title}</b>
                      <p>{latestPlantObservation.review_status === "confirmed" ? "Подтверждено специалистом" : latestPlantObservation.review_status === "corrected" ? "Исправлено специалистом" : "Ожидает проверки специалистом"} · уверенность {latestPlantObservation.payload?.confidence ? `${Math.round(Number(latestPlantObservation.payload.confidence) * 100)}%` : "—"} · источник {latestPlantObservation.source || "локальная модель"}</p>
                    </div>
                  ) : null}
                  <div className="pf-grid-2 pf-memory-hero">
                    <div>
                      <h3>Память поля: что знает предприятие</h3>
                      {field.memory.length ? field.memory.map((entry) => (
                        <article key={entry.id} className="pf-memory-card">
                          <div className="pf-memory-card-top"><KindPill kind={entry.kind} label={MEMORY_KIND_LABELS[entry.kind] || entry.kind} /><span className="pf-muted">{formatDate(entry.observed_at)}</span></div>
                          <b>{entry.title}</b>
                          <p>{entry.body}</p>
                          <small>{entry.author}</small>
                        </article>
                      )) : <p className="pf-muted">Записей памяти о поле пока нет. Добавьте опыт специалиста в разделе «Память».</p>}
                    </div>
                    <div>
                      <h3>Связанные документы</h3>
                      {field.documents.length ? field.documents.map((doc) => (
                        <div key={doc.id} className="pf-doc-row"><b>{doc.title}</b><small>{doc.doc_date} · {doc.engine || "без OCR"} · {doc.source}</small><p>{(doc.ocr_text || "").slice(0, 180)}{(doc.ocr_text || "").length > 180 ? "…" : ""}</p></div>
                      )) : <p className="pf-muted">Документы не привязаны. Загрузите их в «Память → Документы».</p>}
                      <h3>Наблюдения и диагностика растений</h3>
                      {field.observations.length ? field.observations.map((obs) => (
                        <div key={obs.id} className="pf-observation-row">
                          {obs.image_url ? <img src={obs.image_url} alt="" loading="lazy" /> : <span className="pf-obs-placeholder" />}
                          <div>
                            <b>{obs.title}</b>
                            <small>{formatDate(obs.observed_at)} · {obs.author} · {obs.review_status === "confirmed" ? "подтверждено" : obs.review_status === "corrected" ? "исправлено" : "ожидает проверки"}</small>
                            <span className="pf-muted">Уверенность: {obs.payload?.confidence ? `${Math.round(Number(obs.payload.confidence) * 100)}%` : "—"} · источник: {obs.source || "локальная модель"} · Evidence: {obs.payload?.evidence || obs.evidence_type}</span>
                            {obs.payload?.review?.corrected ? <span className="pf-muted">Исправлено: {obs.payload.review.corrected.crop} · {obs.payload.review.corrected.disease}</span> : null}
                          </div>
                        </div>
                      )) : <p className="pf-muted">Наблюдений по этому полю пока нет — нажмите «Добавить фотографии растений», чтобы привязать снимки к этому полю.</p>}
                    </div>
                  </div>
                </section>
                <section className="pf-panel">
                  <div className="pf-panel-head"><h2>Производственные записи поля</h2></div>
                  {field.production.length ? <table className="pf-table"><thead><tr><th>Дата</th><th>Запись</th><th>Объём</th><th className="is-num">Стоимость</th></tr></thead><tbody>{field.production.slice(0, 12).map((r) => <tr key={r.id}><td>{formatDate(r.record_date)}</td><td>{r.title}</td><td>{r.quantity ? `${r.quantity} ${r.unit}` : "—"}</td><td className="is-num">{r.value_rub ? `${Number(r.value_rub).toLocaleString("ru-RU")} ₽` : "—"}</td></tr>)}</tbody></table> : <p className="pf-muted">Производственных записей по полю нет.</p>}
                </section>
                <ContextTimeline timeline={field.timeline} ctx={ctx} title="Хронология поля" />
              </>
            ) : null
          ) : parcelLoad.loading && !parcel ? <LoadingBlock label="Открываем участок…" /> : parcel ? (
            <>
              <section className="pf-panel">
                <div className="pf-panel-head">
                  <div><span className="pf-eyebrow mono">земельный участок · {parcel.status === "candidate" ? "предварительная оценка освоения" : "используется"}</span><h2>{parcel.name}</h2><p className="pf-muted">{parcel.area_ha} га · {parcel.purpose || "назначение не указано"}</p></div>
                  <div className="pf-actions"><a className="pf-btn is-primary is-small" href={pl.reportParcelUrl(parcel.id)} target="_blank" rel="noreferrer">Итоговый отчёт PDF</a></div>
                </div>
                <p>{parcel.description}</p>
                <p className="pf-muted">История: {parcel.history_notes || "—"}</p>
              </section>
              <ParcelMaterials parcelId={parcel.id} version={ctx.version} onChanged={() => { parcelLoad.reload(); ctx.bump(); }} />
              <LandGenesisPanel parcel={parcel} ctx={ctx} onChanged={() => { parcelLoad.reload(); ctx.bump(); }} />
              {!ctx.enterprise?.is_demo ? (
                <section className="pf-panel">
                  <div className="pf-panel-head"><h2>Растровые материалы участка</h2><span className="pf-muted">JPG, PNG, WebP · хранятся локально и привязаны к участку</span></div>
                  <LocalImagery
                    parcelId={parcel.id}
                    items={parcelImagery}
                    visible={visibleImagery}
                    onToggle={(id, value) => setVisibleImagery((current) => ({ ...current, [id]: value }))}
                    onChanged={reloadImagery}
                  />
                </section>
              ) : null}

              {parcel.status === "candidate" ? (
                <>
                  <div className="pf-grid-2">
                    <section className="pf-panel">
                      <div className="pf-panel-head"><h2>Что известно об участке</h2><span className="pf-kind is-confirmed_fact">факты и учебные сведения</span></div>
                      <ul className="pf-reasons">{parcel.known?.map((line, index) => <li key={index}>{line}</li>)}</ul>
                      <dl className="pf-dl">
                        <div><dt>Почвенные сведения</dt><dd>{Object.entries(parcel.soil || {}).map(([k, v]) => `${k}: ${String(v)}`).join(" · ") || "нет данных"}</dd></div>
                        <div><dt>Климатические ориентиры</dt><dd>{Object.entries(parcel.climate || {}).map(([k, v]) => `${k}: ${String(v)}`).join(" · ") || "нет данных"}</dd></div>
                      </dl>
                      <h3>Что отсутствует и требует обследования</h3>
                      <ul className="pf-reasons is-warn">{parcel.missing?.map((line, index) => <li key={index}>{line}</li>)}</ul>
                      <p className="pf-muted pf-small">Недостающие сведения не подменяются предположениями и не влияют на итог как измеренные факты.</p>
                    </section>
                    <section className="pf-panel">
                      <div className="pf-panel-head"><h2>Предварительные расходы на освоение</h2><span className="pf-muted">редактируемые учебные допущения</span></div>
                      <div className="pf-cost-grid">
                        {Object.entries(costs).map(([key, value]) => (
                          <FieldLabel key={key} label={COST_LABELS[key] || key}><input type="number" value={value} onChange={(e) => setCosts({ ...costs, [key]: e.target.value })} /></FieldLabel>
                        ))}
                      </div>
                      <div className="pf-actions">
                        <button type="button" className="pf-btn is-primary" disabled={busy === "costs"} onClick={() => void saveCosts()}>{busy === "costs" ? "Пересчитываем…" : "Пересчитать смету"}</button>
                        <a className="pf-btn" href={pl.reportParcelUrl(parcel.id)} target="_blank" rel="noreferrer">Сформировать PDF</a>
                      </div>
                      <p className="pf-total-cost">Предварительный итог: <b><Rub value={parcel.total_cost} /></b></p>
                      <p className="pf-muted pf-small">{String(parcel.cost_assumptions?.note || "Учебные допущения; уточняются после полевого обследования.")}</p>
                    </section>
                  </div>
                  <section className="pf-panel">
                    <div className="pf-panel-head"><h2>Материалы участка</h2><span className="pf-muted">импортированные карты, снимки, LiDAR и документы</span></div>
                    <div className="pf-assets-grid">
                      {(parcel.assets || []).filter((asset) => !String(asset).startsWith("terrain:")).map((asset) => {
                        const isImage = /\.(jpg|jpeg|png|webp)$/i.test(asset);
                        const url = pl.demoAssetUrl(asset);
                        return (
                          <figure key={asset} className="pf-asset">
                            {isImage ? <img src={url} alt={asset.split("/").pop() || asset} loading="lazy" /> : <div className="pf-asset-file"><span className="mono">{asset.split(".").pop()?.toUpperCase() || "ФАЙЛ"}</span><small>Учебный материал из демонстрационного набора</small></div>}
                            <figcaption><a href={url} target="_blank" rel="noreferrer">{asset.split("/").pop()}</a><small>{ctx.enterprise?.is_demo ? "демонстрационный материал" : "материал участка"}</small></figcaption>
                          </figure>
                        );
                      })}
                      {!parcel.assets?.length ? <p className="pf-muted">Материалы не прикреплены.</p> : null}
                    </div>
                    <div className="pf-grid-2 pf-assets-extra">
                      <div>
                        <h3>Документы и наблюдения</h3>
                        {parcel.documents.map((doc) => <div key={doc.id} className="pf-doc-row"><b>{doc.title}</b><small>{doc.doc_date} · {doc.source}</small></div>)}
                        {parcel.observations.map((obs) => <div key={obs.id} className="pf-doc-row"><b>{obs.title}</b><small>{formatDate(obs.observed_at)} · {obs.author}</small></div>)}
                        {!parcel.documents.length && !parcel.observations.length ? <p className="pf-muted">Документы и наблюдения не привязаны.</p> : null}
                      </div>
                      <div>
                        <h3>Память об участке</h3>
                        {parcel.memory.map((entry) => <div key={entry.id} className="pf-memory-card"><div className="pf-memory-card-top"><KindPill kind={entry.kind} label={entry.kind_label} /><span className="pf-muted">{entry.observed_at}</span></div><b>{entry.title}</b><p>{entry.body}</p></div>)}
                        {!parcel.memory.length ? <p className="pf-muted">Записей памяти об участке нет.</p> : null}
                      </div>
                    </div>
                  </section>
                </>
              ) : (
                <section className="pf-panel">
                  <div className="pf-panel-head"><h2>Участок используется</h2></div>
                  {parcel.fields.length ? <p>Связанные поля: {parcel.fields.map((f) => f.name).join(", ")}</p> : null}
                  <div className="pf-grid-2">
                    <div><h3>Документы</h3>{parcel.documents.length ? parcel.documents.map((doc) => <div key={doc.id} className="pf-doc-row"><b>{doc.title}</b><small>{doc.doc_date}</small></div>) : <p className="pf-muted">Документов нет.</p>}</div>
                    <div><h3>Память</h3>{parcel.memory.length ? parcel.memory.map((entry) => <div key={entry.id} className="pf-memory-card"><KindPill kind={entry.kind} label={entry.kind_label} /><b>{entry.title}</b><p>{entry.body}</p></div>) : <p className="pf-muted">Записей памяти нет.</p>}</div>
                  </div>
                </section>
              )}
            </>
          ) : <EmptyState icon="info" title="Выберите поле или участок" text="Слева расположены поля с паспортами и земельные участки, включая участок для предварительной оценки освоения." />}
        </div>
      </div>
    </div>
  );
}
