import { useEffect, useMemo, useState } from "react";
import { friendlyError, formatDate, pluralRu } from "../lib/format";
import {
  Disclosure,
  Icon,
  LoadingBlock,
  Modal,
  Notice,
  PageHeader,
  Spinner,
  type GoFn,
} from "./shared";
import {
  createBiolabGroup,
  createBiolabStudy,
  deleteBiolabObservation,
  getBiolabStudies,
  getBiolabStudy,
  reanalyzeBiolabStudy,
  updateBiolabStudy,
  uploadBiolabObservation,
  type BiolabObservation,
  type BiolabStudy,
  type BiolabStudySummary,
} from "./workApi";

const GROUP_COLORS = ["#a9c790", "#e3b25a", "#8fb1c5", "#d98a75", "#c7a6d9", "#9cc7b5"];

const COMPARE_TRAITS = [
  "damage_pct",
  "chlorosis_pct",
  "necrosis_pct",
  "green_pct",
  "green_index",
  "visible_plant_area_pct",
  "leaf_area_cm2",
  "compactness",
];

const DYNAMIC_TRAITS = [
  "damage_pct",
  "green_pct",
  "chlorosis_pct",
  "necrosis_pct",
  "visible_plant_area_pct",
  "leaf_area_cm2",
  "green_index",
];

function metric(obs: BiolabObservation, key: string): number | null {
  const value = obs.metrics?.[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function fmt(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return value.toLocaleString("ru-RU", { maximumFractionDigits: digits });
}

function pValue(value: number | undefined): string {
  if (value === undefined) return "—";
  if (value < 0.001) return "< 0,001";
  return value.toLocaleString("ru-RU", { maximumFractionDigits: 3 });
}

function DynamicsChart({
  dynamics,
  trait,
  label,
}: {
  dynamics: BiolabStudy["dynamics"];
  trait: string;
  label: string;
}) {
  const width = 760;
  const height = 250;
  const pad = { left: 52, right: 18, top: 18, bottom: 38 };
  const days = Array.from(new Set(dynamics.flatMap((series) => series.points.map((point) => point.day_index)))).sort((a, b) => a - b);
  const values = dynamics.flatMap((series) =>
    series.points
      .map((point) => point.means?.[trait])
      .filter((value): value is number => typeof value === "number" && Number.isFinite(value)),
  );
  if (!days.length || !values.length) {
    return <p className="k2-empty-inline">Нет временных точек для графика. Укажите номер дня при загрузке снимков.</p>;
  }
  const maxValue = Math.max(...values, 0.0001);
  const minValue = Math.min(...values, 0);
  const span = maxValue - minValue || 1;
  const yMax = maxValue + span * 0.12;
  const pointMeta = new Map<string, { plants: number | undefined; photos: number }>();
  dynamics.forEach((series) => series.points.forEach((point) => pointMeta.set(`${series.group_id}:${point.day_index}`, { plants: point.n_plants, photos: point.n })));
  const x = (day: number) => {
    if (days.length === 1) return pad.left + (width - pad.left - pad.right) / 2;
    const idx = days.indexOf(day);
    return pad.left + (idx / (days.length - 1)) * (width - pad.left - pad.right);
  };
  const y = (value: number) => pad.top + (1 - (value - minValue) / (yMax - minValue || 1)) * (height - pad.top - pad.bottom);
  const gridValues = [0, 0.25, 0.5, 0.75, 1].map((t) => minValue + (yMax - minValue) * t);
  const activeSeries = dynamics.filter((series) => series.points.some((point) => typeof point.means?.[trait] === "number"));
  return (
    <div className="k2-chart">
      <div className="k2-chart-legend">
        {activeSeries.map((series, index) => (
          <span key={series.group_id}>
            <i style={{ background: GROUP_COLORS[index % GROUP_COLORS.length] }} />
            {series.group_name}
          </span>
        ))}
      </div>
      <svg key={trait} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Динамика: ${label}`}>
        {gridValues.map((value) => (
          <g key={value}>
            <line x1={pad.left} x2={width - pad.right} y1={y(value)} y2={y(value)} className="k2-chart-grid" />
            <text x={pad.left - 8} y={y(value) + 4} textAnchor="end" className="k2-chart-axis">{value.toFixed(value < 10 ? 1 : 0)}</text>
          </g>
        ))}
        {days.map((day) => (
          <text key={day} x={x(day)} y={height - 14} textAnchor="middle" className="k2-chart-axis">день {day}</text>
        ))}
        {activeSeries.map((series, index) => {
          const color = GROUP_COLORS[dynamics.findIndex((d) => d.group_id === series.group_id) % GROUP_COLORS.length] || GROUP_COLORS[index % GROUP_COLORS.length];
          const points = series.points
            .filter((point) => typeof point.means?.[trait] === "number")
            .map((point) => ({ day: point.day_index, value: point.means[trait] as number, n: point.n }));
          const path = points.map((point, i) => `${i === 0 ? "M" : "L"}${x(point.day)},${y(point.value)}`).join(" ");
          return (
            <g key={series.group_id}>
              <path d={path} fill="none" stroke={color} strokeWidth="2.2" pathLength={1} className="k2-chart-line" />
              {points.map((point) => (
                <g key={point.day}>
                  <circle cx={x(point.day)} cy={y(point.value)} r="4" fill="#141815" stroke={color} strokeWidth="2.2">
                    <title>{`${series.group_name}, день ${point.day}: ${label} ${fmt(point.value, 2)} (растений: ${pointMeta.get(`${series.group_id}:${point.day}`)?.plants ?? "—"}, снимков: ${point.n})`}</title>
                  </circle>
                </g>
              ))}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export function BioLab({ go, studyId }: { go: GoFn; studyId?: string }) {
  const [studies, setStudies] = useState<BiolabStudySummary[] | null>(null);
  const [detail, setDetail] = useState<BiolabStudy | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [studyModal, setStudyModal] = useState(false);
  const [editingStudy, setEditingStudy] = useState(false);
  const [newStudy, setNewStudy] = useState({ name: "", crop: "", hypothesis: "", conditions: "", notes: "" });
  const [design, setDesign] = useState({ replicate_scheme: "", lighting: "", camera: "", calibration_method: "" });
  const [reanalyzeBusy, setReanalyzeBusy] = useState(false);
  const [studyBusy, setStudyBusy] = useState(false);
  const [studyError, setStudyError] = useState("");
  const [groupName, setGroupName] = useState("");
  const [groupTreatment, setGroupTreatment] = useState("");
  const [groupBusy, setGroupBusy] = useState(false);
  const [uploadGroup, setUploadGroup] = useState("");
  const [plantLabel, setPlantLabel] = useState("");
  const [dayIndex, setDayIndex] = useState("1");
  const [capturedAt, setCapturedAt] = useState(() => new Date().toISOString().slice(0, 10));
  const [calibration, setCalibration] = useState("");
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [uploadMultiMode, setUploadMultiMode] = useState<"separate" | "same">("separate");
  const [uploadBusy, setUploadBusy] = useState(false);
  const [uploadProgress, setUploadProgress] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [chartTrait, setChartTrait] = useState("damage_pct");
  const [compareTrait, setCompareTrait] = useState("damage_pct");
  const [obsBusy, setObsBusy] = useState("");

  const loadStudies = () => {
    getBiolabStudies()
      .then((data) => setStudies(data.items))
      .catch((exc) => setError(friendlyError(exc)));
  };

  const loadDetail = async (id: string) => {
    try {
      const data = await getBiolabStudy(id);
      setDetail(data);
      setUploadGroup((current) => current || data.groups[0]?.id || "");
      setError("");
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  useEffect(() => {
    loadStudies();
  }, []);

  useEffect(() => {
    setDetail(null);
    setNotice("");
    setUploadError("");
    setUploadProgress("");
    setUploadFiles([]);
    if (studyId) void loadDetail(studyId);
  }, [studyId]);

  const createStudy = async () => {
    setStudyError("");
    if (!newStudy.name.trim()) {
      setStudyError("Укажите название исследования.");
      return;
    }
    setStudyBusy(true);
    const payload = {
      name: newStudy.name.trim(),
      crop: newStudy.crop.trim(),
      hypothesis: newStudy.hypothesis.trim(),
      conditions: newStudy.conditions.trim(),
      notes: newStudy.notes.trim(),
      design: Object.fromEntries(Object.entries(design).map(([key, value]) => [key, value.trim()])),
    };
    try {
      if (editingStudy && detail) {
        await updateBiolabStudy(detail.study.id, payload);
        setStudyModal(false);
        setEditingStudy(false);
        await loadDetail(detail.study.id);
        setNotice("Условия и дизайн исследования обновлены. PDF и протокол используют новые данные.");
      } else {
        const response = await createBiolabStudy(payload);
        setStudyModal(false);
        setNewStudy({ name: "", crop: "", hypothesis: "", conditions: "", notes: "" });
        setDesign({ replicate_scheme: "", lighting: "", camera: "", calibration_method: "" });
        loadStudies();
        go("biolab", { study: response.study.id });
      }
    } catch (exc) {
      setStudyError(friendlyError(exc));
    } finally {
      setStudyBusy(false);
    }
  };

  const openEditStudy = () => {
    if (!detail) return;
    setEditingStudy(true);
    setStudyError("");
    setNewStudy({
      name: detail.study.name,
      crop: detail.study.crop || "",
      hypothesis: detail.study.hypothesis || "",
      conditions: detail.study.conditions || "",
      notes: detail.study.notes || "",
    });
    const stored = detail.study.design || {};
    setDesign({
      replicate_scheme: stored.replicate_scheme || "",
      lighting: stored.lighting || "",
      camera: stored.camera || "",
      calibration_method: stored.calibration_method || "",
    });
    setStudyModal(true);
  };

  const addGroup = async () => {
    if (!detail || !groupName.trim()) return;
    setGroupBusy(true);
    setError("");
    try {
      await createBiolabGroup(detail.study.id, { name: groupName.trim(), treatment: groupTreatment.trim() });
      setGroupName("");
      setGroupTreatment("");
      await loadDetail(detail.study.id);
      setNotice("Группа добавлена.");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setGroupBusy(false);
    }
  };

  const addFiles = (list: FileList | File[] | null) => {
    if (!list) return;
    const incoming = Array.from(list).filter((file) => file.type.startsWith("image/") || /\.(jpe?g|png|webp|bmp|tiff?)$/i.test(file.name));
    setUploadFiles((current) => {
      const seen = new Set(current.map((file) => `${file.name}:${file.size}`));
      return [...current, ...incoming.filter((file) => !seen.has(`${file.name}:${file.size}`))];
    });
    setUploadError("");
  };

  const uploadImages = async () => {
    if (!detail) return;
    setUploadError("");
    if (!uploadGroup) {
      setUploadError("Сначала добавьте и выберите группу растений.");
      return;
    }
    if (!uploadFiles.length) {
      setUploadError("Выберите хотя бы один снимок растения.");
      return;
    }
    if (!plantLabel.trim()) {
      setUploadError("Укажите ID растения (образца). Без общей метки повторные снимки нельзя отличить от разных растений.");
      return;
    }
    if (dayIndex.trim() && !Number.isFinite(Number(dayIndex))) {
      setUploadError("Номер дня должен быть числом.");
      return;
    }
    setUploadBusy(true);
    let done = 0;
    const failures: string[] = [];
    try {
      const baseLabel = plantLabel.trim();
      for (const [index, file] of uploadFiles.entries()) {
        setUploadProgress(`Обрабатываем снимок ${done + 1} из ${uploadFiles.length}: ${file.name}`);
        const label =
          uploadFiles.length === 1 || uploadMultiMode === "same"
            ? baseLabel
            : `${baseLabel}-${index + 1}`;
        try {
          await uploadBiolabObservation(detail.study.id, {
            file,
            groupId: uploadGroup,
            plantLabel: label,
            capturedAt,
            dayIndex: Number(dayIndex) || 0,
            calibrationPxPerCm: calibration.trim(),
          });
          done += 1;
        } catch (exc) {
          failures.push(`${file.name}: ${friendlyError(exc)}`);
        }
      }
      setUploadFiles([]);
      setPlantLabel("");
      await loadDetail(detail.study.id);
      setNotice(`Добавлено наблюдений: ${done}.`);
      if (failures.length) setUploadError(failures.slice(0, 3).join(" · "));
    } finally {
      setUploadBusy(false);
      setUploadProgress("");
    }
  };

  const removeObservation = async (obsId: string) => {
    if (!detail || !window.confirm("Удалить наблюдение и его измерения?")) return;
    setObsBusy(obsId);
    try {
      await deleteBiolabObservation(obsId);
      await loadDetail(detail.study.id);
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setObsBusy("");
    }
  };

  const reanalyze = async () => {
    if (!detail) return;
    if (!window.confirm("Пересчитать измерения по сохранённым снимкам? Прежние значения сохранятся в истории пересчётов.")) return;
    setReanalyzeBusy(true);
    setError("");
    try {
      const response = await reanalyzeBiolabStudy(detail.study.id);
      await loadDetail(detail.study.id);
      const result = response.result;
      setNotice(
        `Пересчитано снимков: ${result.processed}. Изменилось: ${result.changed}, без изменений: ${result.unchanged}. История пересчёта сохранена.`,
      );
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setReanalyzeBusy(false);
    }
  };

  const traitLabels = detail?.trait_labels || {};
  const compareList = useMemo(
    () => (detail?.comparisons || []).filter((comp) => comp.trait === compareTrait),
    [detail, compareTrait],
  );

  if (!studyId) {
    return (
      <div className="k2-view">
        <PageHeader
          title="BioLab"
          description="Цифровое фенотипирование растений: исследование → группы → снимки → измерения → сравнение → выгрузка."
          actions={
            <button type="button" className="k2-btn is-primary" onClick={() => { setStudyError(""); setStudyModal(true); }}>
              <Icon name="plus" size={16} /> Новое исследование
            </button>
          }
        />
        {error ? <Notice tone="error">{error}</Notice> : null}
        {!studies ? (
          <LoadingBlock label="Загружаем исследования…" />
        ) : studies.length === 0 ? (
          <section className="k2-first-steps">
            <h2>Начните исследование растений</h2>
            <p className="k2-fine">
              Загружайте фотографии растений по группам и дням. KARDON измерит видимую площадь, окраску и повреждения, сравнит группы и покажет динамику.
            </p>
            <ol>
              <li><span>1</span><div><b>Создайте исследование</b><p>Укажите культуру, вопрос и гипотезу.</p></div></li>
              <li><span>2</span><div><b>Добавьте группы и снимки</b><p>Контроль и опыт, несколько растений и дат. Калибровка px/см — по желанию.</p></div></li>
              <li><span>3</span><div><b>Сравните и выгрузите</b><p>Таблицы, p-value, динамика, CSV и PDF с явными ограничениями методов.</p></div></li>
            </ol>
            <div className="k2-form-actions">
              <button type="button" className="k2-btn is-primary" onClick={() => setStudyModal(true)}>Создать исследование</button>
            </div>
          </section>
        ) : (
          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>Исследования</h2>
                <p>Все данные хранятся локально на этом компьютере.</p>
              </div>
            </div>
            <ul className="k2-simple-list">
              {studies.map((study) => (
                <li key={study.id}>
                  <button type="button" className="k2-simple-row" onClick={() => go("biolab", { study: study.id })}>
                    <span>
                      <b>{study.name}</b>
                      <small>
                        {study.crop || "культура не указана"} · групп: {study.groups_count} · растений: {study.units_count ?? "—"} · снимков: {study.observations_count} · {formatDate(study.created_at)}
                      </small>
                    </span>
                    <Icon name="forward" size={16} />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        <Modal
          open={studyModal}
          title="Новое исследование"
          onClose={() => setStudyModal(false)}
          footer={
            <>
              <button type="button" className="k2-btn is-ghost" onClick={() => setStudyModal(false)} disabled={studyBusy}>Отмена</button>
              <button type="button" className="k2-btn is-primary" onClick={() => void createStudy()} disabled={studyBusy}>
                {studyBusy ? <Spinner label="Создаём…" /> : "Создать"}
              </button>
            </>
          }
        >
          {studyError ? <Notice tone="error">{studyError}</Notice> : null}
          <div className="k2-form-grid is-two">
            <label className="k2-field k2-span-2">
              <span>Название исследования</span>
              <input value={newStudy.name} onChange={(event) => setNewStudy({ ...newStudy, name: event.target.value })} placeholder="Например, отзывчивость томата на биофунгицид" />
            </label>
            <label className="k2-field">
              <span>Культура</span>
              <input value={newStudy.crop} onChange={(event) => setNewStudy({ ...newStudy, crop: event.target.value })} placeholder="Томат, пшеница…" />
            </label>
            <label className="k2-field k2-span-2">
              <span>Вопрос или гипотеза</span>
              <textarea rows={2} value={newStudy.hypothesis} onChange={(event) => setNewStudy({ ...newStudy, hypothesis: event.target.value })} placeholder="Что проверяем и какие группы сравниваем" />
            </label>
            <label className="k2-field k2-span-2">
              <span>Условия выращивания и измерения</span>
              <textarea rows={2} value={newStudy.conditions} onChange={(event) => setNewStudy({ ...newStudy, conditions: event.target.value })} placeholder="Температура, субстрат, полив, фон, освещение, схема опыта" />
            </label>
          </div>
          <div className="k2-form-grid is-two">
            <label className="k2-field">
              <span>Схема повторностей</span>
              <input value={design.replicate_scheme} onChange={(event) => setDesign({ ...design, replicate_scheme: event.target.value })} placeholder="3 группы × 5 растений, 2 повторных снимка" />
            </label>
            <label className="k2-field">
              <span>Освещение</span>
              <input value={design.lighting} onChange={(event) => setDesign({ ...design, lighting: event.target.value })} placeholder="Рассеянный свет, лампа 5500K…" />
            </label>
            <label className="k2-field">
              <span>Камера и расстояние</span>
              <input value={design.camera} onChange={(event) => setDesign({ ...design, camera: event.target.value })} placeholder="Смартфон, штатив 30 см…" />
            </label>
            <label className="k2-field">
              <span>Контроль калибровки</span>
              <input value={design.calibration_method} onChange={(event) => setDesign({ ...design, calibration_method: event.target.value })} placeholder="Линейка в кадре / эталон, px/см" />
            </label>
            <label className="k2-field k2-span-2">
              <span>Заметки (необязательно)</span>
              <textarea rows={2} value={newStudy.notes} onChange={(event) => setNewStudy({ ...newStudy, notes: event.target.value })} placeholder="Дополнительные сведения для отчёта" />
            </label>
          </div>
        </Modal>
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="k2-view">
        <button type="button" className="k2-back" onClick={() => go("biolab")}><Icon name="back" size={16} /> Все исследования</button>
        {error ? <Notice tone="error">{error}</Notice> : <LoadingBlock label="Загружаем исследование…" />}
      </div>
    );
  }

  return (
    <div className="k2-view">
      <button type="button" className="k2-back" onClick={() => go("biolab")}><Icon name="back" size={16} /> Все исследования</button>
      <header className="k2-field-head">
        <div className="k2-field-title">
          <div className="k2-field-tags">
            <span className="k2-tag">{detail.study.crop || "Культура не указана"}</span>
            <span className="k2-tag">{detail.groups.length} {pluralRu(detail.groups.length, "группа", "группы", "групп")}</span>
            <span className="k2-tag">
              {detail.groups.reduce((sum, group) => sum + (group.units ?? 0), 0)} растений · {detail.observations.length} снимков
            </span>
            <span className={`k2-tag${detail.calibration_summary?.status === "mixed" ? " is-warn" : detail.calibrated ? "" : " is-muted"}`}>
              {detail.calibration_summary?.status === "mixed"
                ? "Калибровка различается между снимками"
                : detail.calibration_summary?.status === "consistent"
                  ? `Калибровка px/см: ${detail.calibration_summary.values_px_per_cm[0]}`
                  : "Без калибровки px/см"}
            </span>
          </div>
          <h1>{detail.study.name}</h1>
          {detail.study.hypothesis ? <p>{detail.study.hypothesis}</p> : null}
          {detail.study.conditions ? <p className="k2-fine">Условия: {detail.study.conditions}</p> : null}
          {detail.study.notes ? <p className="k2-fine">{detail.study.notes}</p> : null}
        </div>
        <div className="k2-page-actions">
          <button type="button" className="k2-btn is-small" onClick={openEditStudy}>Условия и дизайн</button>
          <a className="k2-btn is-small" href={`/api/biolab/studies/${detail.study.id}/protocol.json`} target="_blank" rel="noreferrer">Протокол JSON</a>
          <a className="k2-btn is-small" href={`/api/biolab/studies/${detail.study.id}/export.csv`}>CSV измерений</a>
          <a className="k2-btn is-primary" href={`/api/biolab/studies/${detail.study.id}/report.pdf`} target="_blank" rel="noreferrer">
            <Icon name="download" size={16} /> PDF-отчёт
          </a>
        </div>
      </header>

      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <p className="k2-fine k2-biolab-note">
        Наблюдательное сравнение видимых признаков. Без калибровки px/см размеры показываются только в относительных единицах; p-value не доказывает причинный эффект.
      </p>

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Группы растений</h2>
            <p>Контроль и опытные варианты. Несколько растений на группу нужны для статистического сравнения.</p>
          </div>
        </div>
        {detail.groups.length === 0 ? (
          <p className="k2-empty-inline">Добавьте первую группу — например, «Контроль» и «Опыт».</p>
        ) : (
          <div className="k2-group-grid">
            {detail.groups.map((group) => {
              const t = group.traits || {};
              const areaKey = detail.calibrated && t.leaf_area_cm2 ? "leaf_area_cm2" : "visible_plant_area_pct";
              return (
                <article className="k2-group-card" key={group.id}>
                  <header>
                    <div>
                      <b>{group.name}</b>
                      <span>{group.treatment || "без описания обработки"}</span>
                    </div>
                    <em>{group.units ?? group.n} раст. · {group.n} снимк.</em>
                  </header>
                  <dl>
                    <div><dt>Повреждения</dt><dd>{t.damage_pct ? `${fmt(t.damage_pct.mean, 1)} ± ${fmt(t.damage_pct.sd, 1)}%` : "—"}</dd></div>
                    <div><dt>Хлороз</dt><dd>{t.chlorosis_pct ? `${fmt(t.chlorosis_pct.mean, 1)} ± ${fmt(t.chlorosis_pct.sd, 1)}%` : "—"}</dd></div>
                    <div><dt>Зелёные</dt><dd>{t.green_pct ? `${fmt(t.green_pct.mean, 1)} ± ${fmt(t.green_pct.sd, 1)}%` : "—"}</dd></div>
                    <div><dt>{areaKey === "leaf_area_cm2" ? "Площадь, см²" : "Площадь, % кадра"}</dt><dd>{t[areaKey] ? fmt(t[areaKey].mean, 2) : "—"}</dd></div>
                  </dl>
                  <p className="k2-fine">
                    Среднее ± СКО по независимым растениям{group.units != null ? ` (n=${group.units})` : ""}. Повторные снимки одного растения сначала усредняются
                    {group.repeated_plants ? `; растений с повторами: ${group.repeated_plants}` : ""}. Доверительный интервал — в разделе сравнения.
                  </p>
                </article>
              );
            })}
          </div>
        )}
        <div className="k2-inline-form">
          <label className="k2-field">
            <span>Новая группа</span>
            <input value={groupName} onChange={(event) => setGroupName(event.target.value)} placeholder="Название группы" />
          </label>
          <label className="k2-field">
            <span>Обработка или вариант</span>
            <input value={groupTreatment} onChange={(event) => setGroupTreatment(event.target.value)} placeholder="Например, препарат 1×" />
          </label>
          <button type="button" className="k2-btn" disabled={groupBusy || !groupName.trim()} onClick={() => void addGroup()}>
            {groupBusy ? <Spinner label="Добавляем…" /> : "Добавить группу"}
          </button>
        </div>
      </section>

      {detail.groups.length > 0 ? (
        <section className="k2-block">
          <div className="k2-block-head">
            <div>
              <h2>Добавить снимки и измерения</h2>
              <p>Каждый снимок автоматически измеряется: видимая площадь, окраска, повреждения, форма и качество кадра.</p>
            </div>
          </div>
          {uploadError ? <Notice tone="error" onClose={() => setUploadError("")}>{uploadError}</Notice> : null}
          {detail.calibration_summary ? (
            <p className={`k2-fine k2-biolab-calibration is-${detail.calibration_summary.status}`}>
              <b>Контроль калибровки:</b> {detail.calibration_summary.note} Калибровано снимков: {detail.calibration_summary.calibrated_photos} из {detail.calibration_summary.total_photos}.
              {detail.calibration_summary.values_px_per_cm.length > 1 ? ` Значения px/см: ${detail.calibration_summary.values_px_per_cm.join(", ")}.` : ""}
            </p>
          ) : null}
          <div className="k2-form-grid is-three">
            <label className="k2-field">
              <span>Группа</span>
              <select value={uploadGroup} onChange={(event) => setUploadGroup(event.target.value)}>
                {detail.groups.map((group) => <option key={group.id} value={group.id}>{group.name}</option>)}
              </select>
            </label>
            <label className="k2-field">
              <span>ID растения / образца (обязательно)</span>
              <input value={plantLabel} onChange={(event) => setPlantLabel(event.target.value)} placeholder="Например, К-1 или Опыт-3; одинаковый ID объединяет повторные снимки" required />
            </label>
            <label className="k2-field">
              <span>День наблюдения</span>
              <input type="number" min={0} step={1} value={dayIndex} onChange={(event) => setDayIndex(event.target.value)} />
            </label>
            <label className="k2-field">
              <span>Дата съёмки</span>
              <input type="date" value={capturedAt} onChange={(event) => setCapturedAt(event.target.value)} />
            </label>
            <label className="k2-field">
              <span>Калибровка, px/см (необязательно)</span>
              <input inputMode="decimal" value={calibration} onChange={(event) => setCalibration(event.target.value)} placeholder="Только если известно" />
            </label>
          </div>
          <div className="k2-upload-row">
            <label className="k2-btn">
              Выбрать снимки
              <input
                type="file"
                multiple
                accept="image/*"
                hidden
                onChange={(event) => {
                  addFiles(event.target.files);
                  event.target.value = "";
                }}
              />
            </label>
            <span className="k2-fine">
              {uploadFiles.length
                ? uploadFiles.length > 1
                  ? `Выбрано файлов: ${uploadFiles.length}. Явно укажите, разные это растения или повторные снимки одного растения — от этого зависит число независимых единиц.`
                  : "Файл выбран. Укажите ID растения: одинаковый ID связывает его снимки за разные даты и не создаёт псевдоповторностей."
                : "JPG, PNG, WebP до 15 МБ. Одинаковый фон и освещение делают сравнение надёжнее. ID растения обязателен."}
            </span>
            <button type="button" className="k2-btn is-primary" disabled={uploadBusy || !uploadFiles.length} onClick={() => void uploadImages()}>
              {uploadBusy ? <Spinner label="Измеряем…" /> : `Загрузить и измерить (${uploadFiles.length})`}
            </button>
          </div>
          {uploadFiles.length > 1 ? (
            <fieldset className="k2-biolab-multimode">
              <legend>Что означают выбранные файлы?</legend>
              <label>
                <input type="radio" name="biolab-multi-mode" checked={uploadMultiMode === "separate"} onChange={() => setUploadMultiMode("separate")} />
                <span><b>Разные растения</b> — каждому файлу будет присвоен ID с номером: {plantLabel.trim() || "метка"}-1, {plantLabel.trim() || "метка"}-2…</span>
              </label>
              <label>
                <input type="radio" name="biolab-multi-mode" checked={uploadMultiMode === "same"} onChange={() => setUploadMultiMode("same")} />
                <span><b>Повторные снимки одного растения</b> — все файлы получат общий ID «{plantLabel.trim() || "метка"}» и будут усреднены как одна биологическая единица.</span>
              </label>
            </fieldset>
          ) : null}
          {uploadProgress ? <p className="k2-fine k2-upload-progress">{uploadProgress}</p> : null}
          {uploadFiles.length ? (
            <ul className="k2-file-list">
              {uploadFiles.map((file) => (
                <li key={`${file.name}:${file.size}`}>
                  <Icon name="leaf" size={15} />
                  <span><b>{file.name}</b><small>{Math.round(file.size / 1024)} КБ</small></span>
                  <button type="button" className="k2-icon-btn" aria-label={`Убрать ${file.name}`} onClick={() => setUploadFiles((current) => current.filter((item) => item !== file))}>
                    <Icon name="close" size={14} />
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Динамика по дням</h2>
            <p>Средние по растениям: повторные снимки одного растения в один день усредняются и не перевешивают группу.</p>
          </div>
          <label className="k2-compact-field">
            <span>Признак</span>
            <select value={chartTrait} onChange={(event) => setChartTrait(event.target.value)}>
              {DYNAMIC_TRAITS.map((trait) => <option key={trait} value={trait}>{traitLabels[trait] || trait}</option>)}
            </select>
          </label>
        </div>
        <DynamicsChart dynamics={detail.dynamics} trait={chartTrait} label={traitLabels[chartTrait] || chartTrait} />
        {detail.observations.some((obs) => obs.quality?.flags?.length) ? (
          <Disclosure summary="Предупреждения по качеству снимков">
            <ul className="k2-limits">
              {detail.observations.flatMap((obs) =>
                (obs.quality?.flags || []).filter((flag) => !flag.startsWith("нет калибровки")).map((flag) => (
                  <li key={`${obs.id}-${flag}`}>{obs.plant_label || obs.filename}: {flag}</li>
                )),
              ).slice(0, 20)}
            </ul>
          </Disclosure>
        ) : null}
      </section>

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Сравнение групп</h2>
            <p>Итог по выбранному признаку. Подробные числа и оба статистических критерия — в раскрывающихся блоках.</p>
          </div>
          <label className="k2-compact-field">
            <span>Признак</span>
            <select value={compareTrait} onChange={(event) => setCompareTrait(event.target.value)}>
              {COMPARE_TRAITS.map((trait) => <option key={trait} value={trait}>{traitLabels[trait] || trait}</option>)}
            </select>
          </label>
        </div>
        {detail.groups.length < 2 ? (
          <p className="k2-empty-inline">Нужны минимум две группы, чтобы сравнить результаты.</p>
        ) : compareList.length === 0 ? (
          <p className="k2-empty-inline">Для выбранного признака пока нет данных. Загрузите снимки в группы.</p>
        ) : (
          <ul className="k2-compare-list">
            {compareList.map((comp) => (
              <li key={`${comp.group_a}-${comp.group_b}-${comp.trait}`}>
                <div>
                  <b>{comp.group_a_name} ↔ {comp.group_b_name}</b>
                  {comp.available ? (
                    <span>
                      {comp.group_a_name}: {fmt(comp.mean_a, 2)} · {comp.group_b_name}: {fmt(comp.mean_b, 2)} · независимых растений: {comp.n_a} и {comp.n_b}
                      {comp.repeated_measures ? " (повторные снимки усреднены)" : ""}
                    </span>
                  ) : null}
                </div>
                <p>
                  {comp.available ? comp.verdict || `p Welch = ${pValue(comp.p_value)}` : `Недостаточно данных: ${comp.reason || "мало наблюдений"}`}
                </p>
              </li>
            ))}
          </ul>
        )}
        {compareList.length > 0 ? (
          <>
            <Disclosure summary="Статистические подробности">
              <div className="k2-table-wrap">
                <table className="k2-table">
                  <thead>
                    <tr>
                      <th>Группы</th>
                      <th className="is-num">n раст.</th>
                      <th className="is-num">Разность [95% ДИ]</th>
                      <th className="is-num">p Welch</th>
                      <th className="is-num">p Холм</th>
                      <th className="is-num">d Коэна</th>
                      <th className="is-num">g Хеджеса</th>
                      <th className="is-num">p Манна–Уитни</th>
                      <th className="is-num">r rb</th>
                    </tr>
                  </thead>
                  <tbody>
                    {compareList.map((comp) => (
                      <tr key={`${comp.group_a}-${comp.group_b}-${comp.trait}-detail`}>
                        <td><b>{comp.group_a_name} ↔ {comp.group_b_name}</b></td>
                        {comp.available ? (
                          <>
                            <td className="is-num">{comp.n_a} / {comp.n_b}</td>
                            <td className="is-num">
                              {fmt(comp.diff, 2)}
                              {comp.diff_ci95_low != null && comp.diff_ci95_high != null
                                ? ` [${fmt(comp.diff_ci95_low, 2)}; ${fmt(comp.diff_ci95_high, 2)}]`
                                : ""}
                            </td>
                            <td className="is-num">{pValue(comp.p_value)}</td>
                            <td className="is-num"><b>{pValue(comp.p_holm ?? undefined)}</b></td>
                            <td className="is-num">{fmt(comp.cohens_d, 2)}</td>
                            <td className="is-num">{fmt(comp.hedges_g, 2)}</td>
                            <td className="is-num">{comp.mann_whitney?.available ? pValue(comp.mann_whitney.p_value) : "—"}</td>
                            <td className="is-num">{comp.mann_whitney?.available ? fmt(comp.mann_whitney.rank_biserial, 2) : "—"}</td>
                          </>
                        ) : (
                          <td colSpan={8} className="k2-muted">{comp.reason || "мало наблюдений"}</td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="k2-fine">
                Welch t-тест сравнивает средние, 95% ДИ разности — по t-критическому Уэлча; g Хеджеса — поправка d Коэна на малую выборку. Манна–Уитни — ранги (нормальная аппроксимация с поправкой на связи, r rb — рангово-бисериальный размер эффекта). p Холм скорректирован внутри признака. При малых выборках p-value неустойчивы.
              </p>
              <div className="k2-table-wrap">
                <table className="k2-table">
                  <thead>
                    <tr>
                      <th>Группа</th>
                      <th className="is-num">Снимков</th>
                      <th className="is-num">Растений</th>
                      <th className="is-num">Среднее</th>
                      <th className="is-num">Медиана</th>
                      <th className="is-num">СКО</th>
                      <th className="is-num">95% ДИ среднего</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.groups.map((group) => {
                      const stat = group.traits?.[compareTrait];
                      return (
                        <tr key={group.id}>
                          <td><b>{group.name}</b></td>
                          <td className="is-num">{group.n}</td>
                          <td className="is-num">{group.units ?? "—"}</td>
                          <td className="is-num">{stat ? fmt(stat.mean, 2) : "—"}</td>
                          <td className="is-num">{stat ? fmt(stat.median, 2) : "—"}</td>
                          <td className="is-num">{stat ? fmt(stat.sd, 2) : "—"}</td>
                          <td className="is-num">
                            {stat && stat.ci95_low != null && stat.ci95_high != null
                              ? `${fmt(stat.ci95_low, 2)} – ${fmt(stat.ci95_high, 2)}`
                              : "—"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Disclosure>
            <p className="k2-fine">Не интерпретируйте p &lt; 0,05 как доказательство причинного эффекта: это наблюдательное сравнение, а не контролируемое испытание.</p>
          </>
        ) : null}
      </section>

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Измерения по снимкам</h2>
            <p>Исходные значения, из которых собраны средние и графики.</p>
          </div>
          <span className="k2-fine">Всего: {detail.observations.length}</span>
        </div>
        {detail.observations.length === 0 ? (
          <p className="k2-empty-inline">Снимков пока нет. Загрузите изображения растений в группу выше.</p>
        ) : (
          <div className="k2-table-wrap">
            <table className="k2-table k2-obs-table">
              <thead>
                <tr>
                  <th>Снимок</th>
                  <th>Группа / растение</th>
                  <th className="is-num">День</th>
                  <th className="is-num">Повреждения, %</th>
                  <th className="is-num">Хлороз, %</th>
                  <th className="is-num">Зелёные, %</th>
                  <th className="is-num">Площадь</th>
                  <th>Качество</th>
                  <th aria-label="Удалить" />
                </tr>
              </thead>
              <tbody>
                {detail.observations.map((obs) => {
                  const group = detail.groups.find((g) => g.id === obs.group_id);
                  const areaCm = metric(obs, "leaf_area_cm2");
                  const areaPct = metric(obs, "visible_plant_area_pct");
                  const flags = (obs.quality?.flags || []).filter((flag) => !flag.startsWith("нет калибровки"));
                  return (
                    <tr key={obs.id}>
                      <td><img className="k2-table-thumb" src={obs.image_url} alt={obs.plant_label || obs.filename} loading="lazy" /></td>
                      <td>
                        <b>{group?.name || "—"} · {obs.plant_label || obs.filename}</b>
                        <small className="k2-table-sub">{formatDate(obs.captured_at)} · {obs.width}×{obs.height}</small>
                      </td>
                      <td className="is-num">{obs.day_index}</td>
                      <td className="is-num">{fmt(metric(obs, "damage_pct"), 1)}</td>
                      <td className="is-num">{fmt(metric(obs, "chlorosis_pct"), 1)}</td>
                      <td className="is-num">{fmt(metric(obs, "green_pct"), 1)}</td>
                      <td className="is-num">{areaCm != null ? `${fmt(areaCm, 2)} см²` : `${fmt(areaPct, 2)}% кадра`}</td>
                      <td>{flags.length ? flags.slice(0, 2).join("; ") : "ок"}</td>
                      <td>
                        <button type="button" className="k2-icon-btn" aria-label="Удалить наблюдение" disabled={obsBusy === obs.id} onClick={() => void removeObservation(obs.id)}>
                          <Icon name="close" size={15} />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Disclosure summary="Метод, воспроизводимость и ограничения BioLab">
        {detail.method ? (
          <dl className="k2-facts is-two">
            <div><dt>Версия измерения</dt><dd className="k2-mono">{detail.method.algorithm_version}</dd></div>
            <div><dt>Версия статистики</dt><dd className="k2-mono">{detail.method.stats_version}</dd></div>
            <div><dt>Единица сравнения</dt><dd>{detail.method.independent_unit}</dd></div>
            <div><dt>Критерии</dt><dd>{detail.method.tests}</dd></div>
            <div><dt>Условия исследования</dt><dd>{detail.study.conditions || "не указаны"}</dd></div>
            <div><dt>Контроль калибровки</dt><dd>{detail.calibration_summary?.note || "не указан"}</dd></div>
            {Object.entries(detail.study.design || {}).map(([key, value]) => (
              <div key={key}><dt>{detail.design_labels?.[key] || key}</dt><dd>{value}</dd></div>
            ))}
            <div><dt>Параметры</dt><dd className="k2-mono">{Object.entries(detail.method.parameters || {}).map(([key, value]) => `${key}=${value}`).join(", ")}</dd></div>
          </dl>
        ) : null}
        <ul className="k2-limits">
          {detail.limitations.map((line) => <li key={line}>{line}</li>)}
          <li>Метод: ExG-маска зелёного, жёлтые и бурые пиксели листовой маски, форма по рамке и периметру; фон оценивается по краям кадра.</li>
        </ul>
        {detail.reanalysis_history?.length ? (
          <div>
            <h3>История пересчётов</h3>
            <ul className="k2-limits">
              {detail.reanalysis_history.slice(-6).reverse().map((entry, index) => (
                <li key={`${entry.observation_id}-${entry.at}-${index}`}>
                  {formatDate(entry.at, true)}: {entry.from_version} → {entry.to_version}, изменено признаков: {entry.changed_count}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <div className="k2-form-actions">
          <button type="button" className="k2-btn is-small" disabled={reanalyzeBusy || detail.observations.length === 0} onClick={() => void reanalyze()}>
            {reanalyzeBusy ? <Spinner label="Пересчитываем…" /> : "Пересчитать по текущим правилам"}
          </button>
          <span className="k2-fine">Прежние результаты не удаляются: пересчёт добавляет запись в историю наблюдения.</span>
        </div>
      </Disclosure>

      <Modal
        open={studyModal && editingStudy}
        title="Условия и дизайн исследования"
        onClose={() => { setStudyModal(false); setEditingStudy(false); }}
        footer={
          <>
            <button type="button" className="k2-btn is-ghost" onClick={() => { setStudyModal(false); setEditingStudy(false); }} disabled={studyBusy}>Отмена</button>
            <button type="button" className="k2-btn is-primary" onClick={() => void createStudy()} disabled={studyBusy}>
              {studyBusy ? <Spinner label="Сохраняем…" /> : "Сохранить"}
            </button>
          </>
        }
      >
        {studyError ? <Notice tone="error">{studyError}</Notice> : null}
        <div className="k2-form-grid is-two">
          <label className="k2-field k2-span-2">
            <span>Название исследования</span>
            <input value={newStudy.name} onChange={(event) => setNewStudy({ ...newStudy, name: event.target.value })} />
          </label>
          <label className="k2-field">
            <span>Культура</span>
            <input value={newStudy.crop} onChange={(event) => setNewStudy({ ...newStudy, crop: event.target.value })} />
          </label>
          <label className="k2-field k2-span-2">
            <span>Вопрос или гипотеза</span>
            <textarea rows={2} value={newStudy.hypothesis} onChange={(event) => setNewStudy({ ...newStudy, hypothesis: event.target.value })} />
          </label>
          <label className="k2-field k2-span-2">
            <span>Условия выращивания и измерения</span>
            <textarea rows={2} value={newStudy.conditions} onChange={(event) => setNewStudy({ ...newStudy, conditions: event.target.value })} />
          </label>
          <label className="k2-field">
            <span>Схема повторностей</span>
            <input value={design.replicate_scheme} onChange={(event) => setDesign({ ...design, replicate_scheme: event.target.value })} />
          </label>
          <label className="k2-field">
            <span>Освещение</span>
            <input value={design.lighting} onChange={(event) => setDesign({ ...design, lighting: event.target.value })} />
          </label>
          <label className="k2-field">
            <span>Камера и расстояние</span>
            <input value={design.camera} onChange={(event) => setDesign({ ...design, camera: event.target.value })} />
          </label>
          <label className="k2-field">
            <span>Контроль калибровки</span>
            <input value={design.calibration_method} onChange={(event) => setDesign({ ...design, calibration_method: event.target.value })} />
          </label>
          <label className="k2-field k2-span-2">
            <span>Заметки</span>
            <textarea rows={2} value={newStudy.notes} onChange={(event) => setNewStudy({ ...newStudy, notes: event.target.value })} />
          </label>
        </div>
      </Modal>
    </div>
  );
}
