import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { apiUrl } from "../lib/api";
import { friendlyError, formatDate, pluralRu } from "../lib/format";
import { DistributionChart, ForestPlot, HeatmapChart, LineChart, ScatterChart, type ChartColor } from "../charts/core";
import { CompareSlider } from "../components/CompareSlider";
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

const CHART_COLORS: ChartColor[] = ["chlorophyll", "pollen", "steel", "clay", "violet", "teal"];
const SHORT_TRAIT_LABELS: Record<string, string> = {
  damage_pct: "Повреждения",
  chlorosis_pct: "Хлороз",
  necrosis_pct: "Некроз",
  green_pct: "Зелёные",
  green_index: "Индекс зелёного",
  visible_plant_area_pct: "Площадь, %",
  leaf_area_cm2: "Площадь, см²",
  compactness: "Компактность",
  aspect_ratio: "Вытянутость",
  fill_ratio: "Заполнение рамки",
  brightness: "Яркость",
  contrast: "Контраст",
};
const Scatter3D = lazy(() => import("../charts/plots3d").then((module) => ({ default: module.Scatter3D })));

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
  const [pcaView, setPcaView] = useState<"2d" | "3d">("2d");
  const [morphId, setMorphId] = useState("");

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
    if (!detail?.observations?.length) {
      setMorphId("");
      return;
    }
    if (!detail.observations.some((item) => item.id === morphId)) {
      setMorphId(detail.observations[0].id);
    }
  }, [detail, morphId]);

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

  const dynamicsSeries = detail.dynamics.map((series, index) => ({
    id: series.group_id,
    name: series.group_name,
    color: CHART_COLORS[index % CHART_COLORS.length],
    points: series.points
      .filter((point) => typeof point.means?.[chartTrait] === "number")
      .map((point) => ({
        x: point.day_index,
        y: point.means[chartTrait] as number,
        low: point.ci?.[chartTrait]?.[0] ?? null,
        high: point.ci?.[chartTrait]?.[1] ?? null,
        meta: `растений: ${point.n_plants ?? "—"} · снимков: ${point.n}`,
      })),
  }));
  const distributionGroups = detail.groups.map((group, index) => {
    const stat = group.traits?.[compareTrait];
    const entries = Object.entries(stat?.unit_values || {});
    return {
      id: group.id,
      name: group.name,
      color: CHART_COLORS[index % CHART_COLORS.length],
      values: entries.map(([, value]) => value),
      labels: entries.map(([label]) => label),
      ci: stat?.ci95_low != null && stat?.ci95_high != null ? ([stat.ci95_low, stat.ci95_high] as [number, number]) : null,
    };
  }).filter((group) => group.values.length > 0);
  const forestRows = compareList
    .filter((comp) => comp.available && comp.diff != null && comp.diff_ci95_low != null && comp.diff_ci95_high != null)
    .map((comp) => ({
      id: `${comp.group_a}-${comp.group_b}-${comp.trait}`,
      label: `${comp.group_a_name} ↔ ${comp.group_b_name}`,
      estimate: comp.diff as number,
      low: comp.diff_ci95_low as number,
      high: comp.diff_ci95_high as number,
      available: true,
      note: `p Холм ${pValue(comp.p_holm ?? undefined)}`,
    }));
  const compareUnit = compareTrait === "leaf_area_cm2" ? "см²" : compareTrait.endsWith("_pct") ? "%" : "";
  const timelineDays = Array.from(
    detail.dynamics.reduce((map, series) => {
      series.points.forEach((point) => {
        const current = map.get(point.day_index) || {
          day: point.day_index,
          date: point.captured_at,
          photos: 0,
          plants: 0,
          groups: new Set<string>(),
        };
        current.photos += point.n;
        current.plants += point.n_plants ?? 0;
        current.groups.add(series.group_name);
        if (!current.date && point.captured_at) current.date = point.captured_at;
        map.set(point.day_index, current);
      });
      return map;
    }, new Map<number, { day: number; date: string; photos: number; plants: number; groups: Set<string> }>()),
  )
    .map(([, value]) => value)
    .sort((a, b) => a.day - b.day);
  const selectedObs = detail.observations.find((obs) => obs.id === morphId) || detail.observations[0] || null;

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
          <a className="k2-btn is-small" href={apiUrl(`/api/biolab/studies/${detail.study.id}/protocol.json`)} target="_blank" rel="noreferrer">Протокол JSON</a>
          <a className="k2-btn is-small" href={apiUrl(`/api/biolab/studies/${detail.study.id}/export.csv`)}>CSV измерений</a>
          <a className="k2-btn is-primary" href={apiUrl(`/api/biolab/studies/${detail.study.id}/report.pdf`)} target="_blank" rel="noreferrer">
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
        <LineChart
          series={dynamicsSeries}
          xLabel="День наблюдения"
          yLabel={traitLabels[chartTrait] || chartTrait}
          unit={chartTrait === "leaf_area_cm2" ? "см²" : chartTrait.endsWith("_pct") ? "%" : ""}
          formatX={(value) => `день ${value}`}
          formatY={(value) => fmt(value, 2)}
          name="kardon-biolab-dynamics"
          animateKey={`${detail.study.id}-${chartTrait}`}
          title="Кривые динамики по группам"
          subtitle="Средние по растениям; полоса — 95% ДИ среднего, если он рассчитан"
          footnote="Повторные снимки одного растения в один день усредняются и не перевешивают группу. Наведите на точку, чтобы увидеть число растений и снимков."
        />
        {timelineDays.length ? (
          <div className="k2-timeline-block">
            <h3>Хронология измерений</h3>
            <ol className="k2-timeline-events">
              <li>
                <span>{formatDate(detail.study.created_at)}</span>
                <p>Исследование создано · групп: {detail.groups.length}</p>
              </li>
              {timelineDays.map((entry) => (
                <li key={entry.day}>
                  <span>{entry.date ? formatDate(entry.date) : `день ${entry.day}`}</span>
                  <p>
                    День {entry.day} · снимков: {entry.photos} · растений: {entry.plants} · группы: {Array.from(entry.groups).join(", ")}
                  </p>
                </li>
              ))}
            </ol>
          </div>
        ) : null}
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
        {distributionGroups.length ? (
          <DistributionChart
            groups={distributionGroups}
            title="Распределение по независимым растениям"
            subtitle={`${traitLabels[compareTrait] || compareTrait}: точки, ящик, среднее и 95% ДИ`}
            unit={compareUnit}
            formatY={(value) => fmt(value, 2)}
            name="kardon-biolab-distribution"
            animateKey={`${detail.study.id}-${compareTrait}`}
            footnote="Точки — отдельные растения (среднее их снимков); ящик — квартили, ромб — среднее, вертикальная линия — 95% ДИ среднего; облако плотности показывается при n≥8. При малых выборках выводы предварительны."
          />
        ) : null}
        {forestRows.length ? (
          <ForestPlot
            rows={forestRows}
            title="Разность средних и 95% ДИ"
            subtitle="Оценка эффекта между группами по выбранному признаку"
            formatX={(value) => fmt(value, 2)}
            unit={compareUnit}
            name="kardon-biolab-forest"
            footnote="Ноль — отсутствие разности; если 95% ДИ пересекает ноль, различие не достигает порога 0,05 с учётом поправки Холма. Наблюдательное сравнение, не причинный эффект."
          />
        ) : null}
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

      {detail.correlations ? (
        <section className="k2-block">
          <div className="k2-block-head">
            <div>
              <h2>Взаимосвязи и многомерная картина</h2>
              <p>Корреляции и PCA по средним значениям независимых растений. Это описание выборки, а не доказательство причинности.</p>
            </div>
          </div>
          <div className="kc-chart-grid is-wide">
            <HeatmapChart
              title="Корреляционная матрица признаков"
              subtitle={`Пирсон · независимых растений: ${detail.correlations.n_units} · минимальное n пары: ${detail.correlations.min_pair_n}`}
              xLabels={detail.correlations.traits.map((trait) => SHORT_TRAIT_LABELS[trait.key] || trait.label)}
              yLabels={detail.correlations.traits.map((trait) => SHORT_TRAIT_LABELS[trait.key] || trait.label)}
              matrix={detail.correlations.matrix}
              cellNotes={detail.correlations.counts.map((row) => row.map((count) => `n = ${count} растений`))}
              xTitle="Признаки (столбцы)"
              yTitle="Признаки (строки)"
              domain={[-1, 1]}
              colorMode="diverging"
              formatValue={(value) => value.toLocaleString("ru-RU", { maximumFractionDigits: 2 })}
              name="kardon-biolab-correlations"
              animateKey={detail.study.id}
              footnote={detail.correlations.note}
            />
            <div>
              {detail.pca?.available && detail.pca.coordinates?.length ? (
                <>
                  {(detail.pca.coordinates.some((item) => item.pc.length >= 3)) ? (
                    <div className="k2-link-row" style={{ justifyContent: "flex-end", marginBottom: "0.35rem" }}>
                      <div className="kc-split-toggle" role="tablist" aria-label="Вид PCA">
                        <button type="button" className={pcaView === "2d" ? "is-active" : ""} onClick={() => setPcaView("2d")}>2D</button>
                        <button type="button" className={pcaView === "3d" ? "is-active" : ""} onClick={() => setPcaView("3d")}>3D</button>
                      </div>
                    </div>
                  ) : null}
                  {pcaView === "3d" ? (
                    <Suspense fallback={<LoadingBlock label="Загружаем 3D-проекцию…" />}>
                      <Scatter3D
                        points={detail.pca.coordinates.map((item) => ({
                          x: item.pc[0],
                          y: item.pc[1] ?? 0,
                          z: item.pc[2] ?? 0,
                          group: item.group_id,
                          label: `${item.group_name} · ${item.plant_label}`,
                        }))}
                        groups={detail.groups.map((group, index) => ({ id: group.id, name: group.name, color: CHART_COLORS[index % CHART_COLORS.length] }))}
                        xLabel={`PC1 ${Math.round((detail.pca.explained?.[0] ?? 0) * 100)}%`}
                        yLabel={`PC2 ${Math.round((detail.pca.explained?.[1] ?? 0) * 100)}%`}
                        zLabel={`PC3 ${Math.round((detail.pca.explained?.[2] ?? 0) * 100)}%`}
                      />
                      <p className="kc-footnote">{detail.pca.note}</p>
                    </Suspense>
                  ) : (
                    <ScatterChart
                      points={detail.pca.coordinates.map((item) => ({
                        x: item.pc[0],
                        y: item.pc[1] ?? 0,
                        group: item.group_id,
                        label: `${item.group_name} · ${item.plant_label}`,
                      }))}
                      groups={detail.groups.map((group, index) => ({ id: group.id, name: group.name, color: CHART_COLORS[index % CHART_COLORS.length] }))}
                      xLabel={`PC1 · ${Math.round((detail.pca.explained?.[0] ?? 0) * 100)}%`}
                      yLabel={`PC2 · ${Math.round((detail.pca.explained?.[1] ?? 0) * 100)}%`}
                      title="PCA: проекция растений"
                      subtitle={`Полных наблюдений: ${detail.pca.n_units} · признаков: ${detail.pca.traits.length}`}
                      formatX={(value) => fmt(value, 2)}
                      formatY={(value) => fmt(value, 2)}
                      name="kardon-biolab-pca"
                      footnote={detail.pca.note}
                    />
                  )}
                  {detail.pca.loadings?.length ? (
                    <Disclosure summary="Нагрузки признаков на главные компоненты">
                      <div className="k2-table-wrap">
                        <table className="k2-table">
                          <thead>
                            <tr>
                              <th>Признак</th>
                              <th className="is-num">PC1</th>
                              <th className="is-num">PC2</th>
                              <th className="is-num">PC3</th>
                            </tr>
                          </thead>
                          <tbody>
                            {detail.pca.loadings.map((row) => (
                              <tr key={row.trait}>
                                <td>{row.label}</td>
                                <td className="is-num">{fmt(row.pc[0], 2)}</td>
                                <td className="is-num">{fmt(row.pc[1], 2)}</td>
                                <td className="is-num">{fmt(row.pc[2], 2)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <p className="k2-fine">Доля объяснённой дисперсии: {(detail.pca.explained || []).map((value) => `${Math.round(value * 100)}%`).join(" · ")}. PCA чувствителен к малым выборкам и пропускам.</p>
                    </Disclosure>
                  ) : null}
                </>
              ) : (
                <p className="k2-empty-inline">{detail.pca?.reason || "Недостаточно данных для PCA."}</p>
              )}
            </div>
          </div>
        </section>
      ) : null}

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

      {selectedObs ? (
        <section className="k2-block">
          <div className="k2-block-head">
            <div>
              <h2>Морфометрия снимка</h2>
              <p>Реально вычисленные маски: зелёные ткани, хлороз и некроз, контур листовой маски. Потяните разделитель, чтобы сравнить оригинал и результат.</p>
            </div>
            <label className="k2-compact-field">
              <span>Снимок</span>
              <select value={selectedObs.id} onChange={(event) => setMorphId(event.target.value)}>
                {detail.observations.map((obs) => {
                  const group = detail.groups.find((item) => item.id === obs.group_id);
                  return <option key={obs.id} value={obs.id}>{group?.name || "—"} · {obs.plant_label || obs.filename} · день {obs.day_index}</option>;
                })}
              </select>
            </label>
          </div>
          <div className="k2-morph-grid">
            <CompareSlider
              before={selectedObs.image_url}
              after={apiUrl(`/api/biolab/observations/${selectedObs.id}/overlay`)}
              altBefore={`Оригинал: ${selectedObs.plant_label || selectedObs.filename}`}
              altAfter={`Маски BioLab: ${selectedObs.plant_label || selectedObs.filename}`}
              beforeLabel="Оригинал"
              afterLabel="Маски ExG / хлороз / некроз"
            />
            <div>
              <dl className="k2-facts is-two">
                <div><dt>Повреждения</dt><dd>{fmt(metric(selectedObs, "damage_pct"), 1)}%</dd></div>
                <div><dt>Зелёные ткани</dt><dd>{fmt(metric(selectedObs, "green_pct"), 1)}%</dd></div>
                <div><dt>Хлороз</dt><dd>{fmt(metric(selectedObs, "chlorosis_pct"), 1)}%</dd></div>
                <div><dt>Некроз</dt><dd>{fmt(metric(selectedObs, "necrosis_pct"), 1)}%</dd></div>
                <div><dt>Площадь</dt><dd>{metric(selectedObs, "leaf_area_cm2") != null ? `${fmt(metric(selectedObs, "leaf_area_cm2"), 2)} см²` : `${fmt(metric(selectedObs, "visible_plant_area_pct"), 2)}% кадра`}</dd></div>
                <div><dt>Индекс зелёного</dt><dd>{fmt(metric(selectedObs, "green_index"), 3)}</dd></div>
                <div><dt>Компактность</dt><dd>{fmt(metric(selectedObs, "compactness"), 3)}</dd></div>
                <div><dt>Калибровка</dt><dd>{selectedObs.calibration_px_per_cm ? `${selectedObs.calibration_px_per_cm} px/см` : "не задана"}</dd></div>
              </dl>
              <p className="k2-fine">
                Светлые линии — границы листовой маски; зелёный, жёлтый и бурый оттенки — классифицированные пиксели. Маски зависят от освещения, фона и камеры; это видимое изображение, а не физиология растения.
              </p>
            </div>
          </div>
        </section>
      ) : null}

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
