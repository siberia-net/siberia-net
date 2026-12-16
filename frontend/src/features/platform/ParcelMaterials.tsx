import { useEffect, useRef, useState } from "react";
import { TerrainViewer } from "../../components/TerrainViewer";
import { formatDate } from "../../lib/format";
import { pl } from "../../lib/platformApi";
import type { TerrainModel } from "../../lib/api";
import type { PlatformDocument } from "../../lib/platformApi";
import { Notice } from "../shared";

const ACCEPT = ".las,.laz,.ply,.obj,.glb,.gltf";
const DOC_ACCEPT = ".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff,.bmp,.txt,.csv";

export function ParcelMaterials({ parcelId, enterpriseId, version, onChanged }: { parcelId: string; enterpriseId: string; version: number; onChanged?: () => void }) {
  const [items, setItems] = useState<TerrainModel[]>([]);
  const [docs, setDocs] = useState<PlatformDocument[]>([]);
  const [selected, setSelected] = useState<TerrainModel | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const docInputRef = useRef<HTMLInputElement>(null);

  const load = async (preferId?: string) => {
    try {
      const data = await pl.parcelMaterials(parcelId);
      setItems(data.items);
      setDocs(data.documents || []);
      setSelected((current) => {
        if (preferId) return data.items.find((item) => item.id === preferId) || null;
        return data.items.find((item) => item.id === current?.id) || data.items[0] || null;
      });
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Не удалось загрузить материалы участка.");
    }
  };

  useEffect(() => { setSelected(null); void load(); }, [parcelId, version]);

  const upload = async (file?: File) => {
    if (!file) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const model = await pl.uploadParcelMaterial(parcelId, file, { name: file.name.replace(/\.[^.]+$/, ""), source: "загружено пользователем" });
      await load(model.id);
      onChanged?.();
      setNotice(`Материал «${model.name}» импортирован и привязан к участку.`);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Не удалось импортировать материал.");
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const uploadDoc = async (file?: File) => {
    if (!file) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const doc = await pl.uploadDocument(enterpriseId, file, { title: file.name, source: "загружено пользователем", entity_type: "parcel", entity_id: parcelId });
      await load();
      onChanged?.();
      setNotice(`Документ «${doc.title}» сохранён и привязан к участку${doc.ocr_text ? " (текст распознан)" : ""}.`);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Не удалось загрузить документ участка.");
    } finally {
      setBusy(false);
      if (docInputRef.current) docInputRef.current.value = "";
    }
  };

  const unlink = async (model: TerrainModel) => {
    setBusy(true); setError(""); setNotice("");
    try {
      await pl.unlinkParcelMaterial(parcelId, model.id);
      if (selected?.id === model.id) setSelected(null);
      await load();
      onChanged?.();
      setNotice(`Материал «${model.name}» отвязан от участка. Исходный файл остался в библиотеке материалов.`);
      if (inputRef.current) inputRef.current.value = "";
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Не удалось отвязать материал.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="pf-panel" id="parcel-materials">
      <div className="pf-panel-head">
        <div>
          <span className="pf-eyebrow mono">материалы участка</span>
          <h3>Реальные модели, облака точек и документы</h3>
          <p className="pf-muted">LAS/LAZ, PLY, OBJ, GLB/GLTF и документы PDF/изображения/CSV/TXT. В просмотр попадают только фактически загруженные файлы; без файла 3D-модель не подставляется.</p>
        </div>
        <div className="pf-actions">
          <input ref={inputRef} type="file" accept={ACCEPT} hidden onChange={(event) => void upload(event.target.files?.[0])} />
          <input ref={docInputRef} type="file" accept={DOC_ACCEPT} hidden onChange={(event) => void uploadDoc(event.target.files?.[0])} />
          <button type="button" className="pf-btn is-primary is-small" disabled={busy} onClick={() => inputRef.current?.click()}>{busy ? "Импортируем…" : "Загрузить материал"}</button>
          <button type="button" className="pf-btn is-small" disabled={busy} onClick={() => docInputRef.current?.click()}>Загрузить документ</button>
        </div>
      </div>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      {items.length ? (
        <div className="pf-materials-layout">
          <div className="pf-materials-list" aria-label="Материалы участка">
            {items.map((model) => (
              <div key={model.id} className={`pf-material-row ${selected?.id === model.id ? "is-active" : ""}`}>
                <button type="button" className="pf-material-pick" onClick={() => setSelected(model)}>
                  <b>{model.name}</b>
                  <small>{model.filename} · {model.format.toUpperCase()} · {model.points ? `${model.points.toLocaleString("ru-RU")} точек` : model.kind === "lidar" ? "лидар" : "полигональная модель"}</small>
                  <small>{model.source || "источник не указан"} · {formatDate(model.imported_at)} · SHA-256 {model.sha256.slice(0, 12)}…</small>
                </button>
                <button type="button" className="pf-btn is-ghost is-small" disabled={busy} onClick={() => void unlink(model)}>Отвязать</button>
              </div>
            ))}
          </div>
          {selected ? (
            <div className="pf-materials-viewer">
              <TerrainViewer model={selected} />
              <dl className="pf-material-meta">
                <div><dt>Файл</dt><dd>{selected.filename}</dd></div>
                <div><dt>Формат</dt><dd>{selected.format.toUpperCase()}</dd></div>
                <div><dt>Размер</dt><dd>{Math.max(1, Math.round(selected.size / 1024)).toLocaleString("ru-RU")} КБ</dd></div>
                <div><dt>Точек</dt><dd>{selected.points ? selected.points.toLocaleString("ru-RU") : "—"}</dd></div>
                <div><dt>Источник</dt><dd>{selected.source || "не указан"}</dd></div>
                <div><dt>Импорт</dt><dd>{formatDate(selected.imported_at)}</dd></div>
                <div><dt>SHA-256</dt><dd className="mono">{selected.sha256}</dd></div>
              </dl>
            </div>
          ) : null}
        </div>
      ) : (
        <p className="pf-muted">Материалов пока нет. Загрузите собственный файл — он сохранится в библиотеке и будет привязан к этому участку.</p>
      )}
      <div className="pf-docs-list">
        <h3>Документы участка</h3>
        {docs.length ? docs.map((doc) => (
          <div key={doc.id} className="pf-doc-row">
            <b>{doc.title}</b>
            <small>{doc.doc_date} · {doc.source} · {doc.ocr_text ? "текст распознан" : "без распознанного текста"} · <a href={`/api/platform/documents/${doc.id}/file`} target="_blank" rel="noreferrer">оригинал</a></small>
          </div>
        )) : <p className="pf-muted">Документы участка не привязаны. PDF, изображение или CSV можно загрузить кнопкой выше — оригинал и распознанный текст сохранятся в памяти предприятия.</p>}
      </div>
    </section>
  );
}
