import { useEffect, useRef, useState } from "react";
import {
  apiUrl,
  createSupportBundle,
  getAgroModel,
  getAudit,
  getDiagnostics,
  getModels,
  getOrganization,
  getProjects,
  saveOrganization,
  selectAgroModel,
  selectModel,
  type AgroModelInfo,
  type Diagnostics,
  type ModelEntry,
  type OrganizationProfile,
  type Project,
} from "../lib/api";
import { friendlyError, formatDate } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { BackupsPanel } from "../components/BackupsPanel";
import { DiagnosticsPanel } from "../components/DiagnosticsPanel";
import { HealthCenter } from "../components/HealthCenter";
import { ModelsPanel } from "../components/ModelsPanel";
import { PluginsPanel } from "../components/PluginsPanel";
import { DemoSettings } from "./DemoSettings";
import { UpdatesPanel } from "../components/UpdatesPanel";
import {
  Disclosure,
  Icon,
  LoadingBlock,
  Notice,
  PageHeader,
  Spinner,
  Tabs,
} from "./shared";
import { agroModelLabel, getLearningSummary, importProjectArchive, type LearningSummary } from "./workApi";

type ModelsState = { selected: string; selected_vegetation?: string; items: ModelEntry[] } | null;

function agroModelHint(id: string): string {
  if (id.includes("plantdoc") && id.includes("clean")) {
    return "Рекомендуемая полевая модель. Обучена на очищенном PlantDoc: 27 классов, сплиты без пересечения групп дубликатов и без конфликтных меток. Точность на независимом тесте около 58%, похожие болезни может путать — результат проверяет специалист.";
  }
  if (id.includes("plantdoc") && id.includes("v2")) {
    return "Историческая полевая версия. Официальный тест содержал дубликаты test↔train, поэтому метрики несопоставимы с очищенным протоколом; оставлена для сравнения.";
  }
  if (id.includes("plantdoc")) {
    return "Первая полевая версия. Уступает современным моделям; оставлена для истории.";
  }
  if (id.includes("plantvillage")) {
    return "Для снимков листьев на однородном фоне (лаборатория, теплица). На полевых фотографиях ошибается заметно чаще.";
  }
  return "Локальная модель диагностики растений.";
}

export function Settings({
  onOpenSetup,
  openPath,
  initialTab,
  go,
}: {
  onOpenSetup: () => void;
  openPath?: (path: string) => void;
  initialTab?: string;
  go?: (section: string, params?: Record<string, string | undefined>) => void;
}) {
  const [tab, setTab] = useState(initialTab || "organization");
  const { lang, setLang } = useI18n();
  const [org, setOrg] = useState<OrganizationProfile | null>(null);
  const [orgDraft, setOrgDraft] = useState({ name: "", unit: "", footer: "" });
  const [orgBusy, setOrgBusy] = useState(false);
  const [orgNotice, setOrgNotice] = useState("");
  const [orgError, setOrgError] = useState("");
  const [logoPreview, setLogoPreview] = useState<string | null>(null);
  const [logoChanged, setLogoChanged] = useState(false);
  const logoRef = useRef<HTMLInputElement>(null);

  const [models, setModels] = useState<ModelsState>(null);
  const [modelNotice, setModelNotice] = useState("");
  const [modelError, setModelError] = useState("");
  const [agroModel, setAgroModel] = useState<AgroModelInfo | null>(null);
  const [agroModelError, setAgroModelError] = useState("");
  const [agroModelNotice, setAgroModelNotice] = useState("");
  const [agroModelBusy, setAgroModelBusy] = useState("");
  const [learning, setLearning] = useState<LearningSummary | null>(null);
  const [learningError, setLearningError] = useState("");
  const [projects, setProjects] = useState<Project[]>([]);
  const [exportProjectId, setExportProjectId] = useState("");
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importBusy, setImportBusy] = useState(false);
  const [importNotice, setImportNotice] = useState("");
  const [importError, setImportError] = useState("");
  const importInputRef = useRef<HTMLInputElement>(null);

  const [diagnostics, setDiagnostics] = useState<Diagnostics | null>(null);
  const [audit, setAudit] = useState<Awaited<ReturnType<typeof getAudit>> | null>(null);
  const [diagError, setDiagError] = useState("");
  const [healthOpen, setHealthOpen] = useState(false);
  const [supportBusy, setSupportBusy] = useState(false);
  const [supportNotice, setSupportNotice] = useState("");

  useEffect(() => {
    if (initialTab) setTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    getOrganization()
      .then((data) => {
        setOrg(data);
        setOrgDraft({ name: data.name || "", unit: data.unit || "", footer: data.footer || "" });
      })
      .catch((exc) => setOrgError(friendlyError(exc)));
    getModels()
      .then(setModels)
      .catch((exc) => setModelError(friendlyError(exc)));
    getAgroModel()
      .then(setAgroModel)
      .catch((exc) => setAgroModelError(friendlyError(exc)));
    getLearningSummary()
      .then(setLearning)
      .catch((exc) => setLearningError(friendlyError(exc)));
    getProjects()
      .then((data) => setProjects(data.items))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (tab !== "advanced" || diagnostics) return;
    Promise.all([getDiagnostics(), getAudit().catch(() => null)])
      .then(([diag, auditData]) => {
        setDiagnostics(diag);
        setAudit(auditData);
      })
      .catch((exc) => setDiagError(friendlyError(exc)));
  }, [tab, diagnostics]);

  const saveOrg = async (logoValue?: string | null) => {
    setOrgBusy(true);
    setOrgError("");
    setOrgNotice("");
    try {
      const payload: { name: string; unit: string; footer: string; logo_data_url?: string | null } = {
        name: orgDraft.name,
        unit: orgDraft.unit,
        footer: orgDraft.footer,
      };
      if (logoChanged) payload.logo_data_url = logoValue !== undefined ? logoValue : logoPreview || "";
      const updated = await saveOrganization(payload);
      setOrg(updated);
      setLogoChanged(false);
      setLogoPreview(null);
      setOrgNotice("Профиль организации сохранён. Новые отчёты используют эти данные.");
    } catch (exc) {
      setOrgError(friendlyError(exc));
    } finally {
      setOrgBusy(false);
    }
  };

  const pickLogo = (file: File | undefined) => {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setOrgError("Логотип должен быть изображением PNG, JPG или WebP.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setOrgError("Логотип больше 2 МБ. Выберите файл меньше.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setLogoPreview(reader.result);
        setLogoChanged(true);
        setOrgError("");
      }
    };
    reader.readAsDataURL(file);
  };

  const chooseModel = async (key: string) => {
    setModelError("");
    setModelNotice("");
    try {
      await selectModel(key);
      setModels(await getModels());
      setModelNotice("Активная модель переключена. Прошлые результаты сохраняют паспорт своей модели.");
    } catch (exc) {
      setModelError(friendlyError(exc));
    }
  };

  const chooseAgroModel = async (modelId: string) => {
    setAgroModelError("");
    setAgroModelNotice("");
    setAgroModelBusy(modelId);
    try {
      await selectAgroModel(modelId);
      setAgroModel(await getAgroModel());
      setAgroModelNotice("Модель диагностики растений переключена. Прошлые наблюдения сохраняют запись о своей модели.");
    } catch (exc) {
      setAgroModelError(friendlyError(exc));
    } finally {
      setAgroModelBusy("");
    }
  };

  const runImport = async () => {
    if (!importFile) return;
    setImportError("");
    setImportNotice("");
    setImportBusy(true);
    try {
      const result = await importProjectArchive(importFile);
      const inserted = Object.values(result.inserted || {}).reduce((sum, value) => sum + value, 0);
      const skipped = Object.values(result.skipped || {}).reduce((sum, value) => sum + value, 0);
      setImportNotice(
        `Архив обработан: «${result.project_name}». Добавлено записей: ${inserted}, пропущено существующих: ${skipped}, файлов восстановлено: ${result.files_restored}. ${result.note}`,
      );
      setImportFile(null);
      getProjects().then((data) => setProjects(data.items)).catch(() => undefined);
      getLearningSummary().then(setLearning).catch(() => undefined);
    } catch (exc) {
      setImportError(friendlyError(exc));
    } finally {
      setImportBusy(false);
    }
  };

  const support = async () => {
    setSupportBusy(true);
    setSupportNotice("");
    try {
      const result = await createSupportBundle();
      window.open(result.download_url, "_blank", "noopener");
      setSupportNotice(`Пакет диагностики готов: ${result.name} (${result.size_mb} МБ)`);
    } catch (exc) {
      setDiagError(friendlyError(exc));
    } finally {
      setSupportBusy(false);
    }
  };

  const logoSrc = logoPreview || org?.logo_url || "";

  return (
    <div className="k2-view">
      <PageHeader
        title="Настройки"
        description="Организация, локальные модели, данные, обучение и расширенные инструменты."
      />

      <Tabs
        ariaLabel="Разделы настроек"
        active={tab}
        onChange={setTab}
        tabs={[
          { id: "organization", label: "Организация" },
          { id: "demos", label: "Демонстрации" },
          { id: "models", label: "Модели" },
          { id: "data", label: "Данные и обучение" },
          { id: "interface", label: "Интерфейс" },
          { id: "updates", label: "Обновления" },
          { id: "advanced", label: "Расширенные" },
        ]}
      />

      <div className="k2-tab-body">
        {tab === "organization" ? (
          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>Профиль организации</h2>
                <p>Название, подразделение и логотип попадают на титул отчётов и PDF-документов.</p>
              </div>
            </div>
            {orgError ? <Notice tone="error" onClose={() => setOrgError("")}>{orgError}</Notice> : null}
            {orgNotice ? <Notice tone="ok" onClose={() => setOrgNotice("")}>{orgNotice}</Notice> : null}
            {!org && !orgError ? (
              <LoadingBlock label="Загружаем профиль…" />
            ) : (
              <>
                <div className="k2-form-grid is-two">
                  <label className="k2-field">
                    <span>Название хозяйства или организации</span>
                    <input value={orgDraft.name} onChange={(event) => setOrgDraft({ ...orgDraft, name: event.target.value })} placeholder="Например, КФХ «Северное»" />
                  </label>
                  <label className="k2-field">
                    <span>Подразделение или должность</span>
                    <input value={orgDraft.unit} onChange={(event) => setOrgDraft({ ...orgDraft, unit: event.target.value })} placeholder="Агрономическая служба" />
                  </label>
                  <label className="k2-field k2-span-2">
                    <span>Подпись в отчёте</span>
                    <input value={orgDraft.footer} onChange={(event) => setOrgDraft({ ...orgDraft, footer: event.target.value })} placeholder="Материалы подготовлены для внутреннего использования" />
                  </label>
                </div>
                <div className="k2-logo-row">
                  {logoSrc ? <img src={logoSrc} alt="Логотип организации" /> : <span className="k2-logo-empty"><Icon name="leaf" size={20} /></span>}
                  <div>
                    <b>Логотип для отчётов</b>
                    <span>PNG, JPG или WebP до 2 МБ. Необязательно.</span>
                    <div className="k2-link-row">
                      <button type="button" className="k2-btn is-small" onClick={() => logoRef.current?.click()}>Выбрать логотип</button>
                      {logoSrc ? (
                        <button
                          type="button"
                          className="k2-btn is-ghost is-small"
                          onClick={() => {
                            setLogoPreview("");
                            setLogoChanged(true);
                          }}
                        >
                          Убрать
                        </button>
                      ) : null}
                    </div>
                  </div>
                  <input ref={logoRef} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(event) => { pickLogo(event.target.files?.[0]); event.target.value = ""; }} />
                </div>
                <div className="k2-form-actions">
                  <button type="button" className="k2-btn is-primary" disabled={orgBusy} onClick={() => void saveOrg()}>
                    {orgBusy ? <Spinner label="Сохраняем…" /> : "Сохранить профиль"}
                  </button>
                  <span className="k2-fine">Данные хранятся локально и не отправляются в облако.</span>
                </div>
              </>
            )}
          </section>
        ) : null}

        {tab === "demos" ? <DemoSettings go={go} /> : null}

        {tab === "models" ? (
          <div className="k2-settings-stack">
            <section className="k2-block">
              <div className="k2-block-head">
                <div>
                  <h2>Диагностика растений по фото</h2>
                  <p>Какая модель используется для листьев в разделе «Анализ». Всё работает локально, без облака.</p>
                </div>
              </div>
              {agroModelError ? <Notice tone="error" onClose={() => setAgroModelError("")}>{agroModelError}</Notice> : null}
              {agroModelNotice ? <Notice tone="ok" onClose={() => setAgroModelNotice("")}>{agroModelNotice}</Notice> : null}
              {!agroModel && !agroModelError ? <LoadingBlock label="Проверяем модели диагностики…" /> : null}
              {agroModel ? (
                <>
                  {!agroModel.available ? (
                    <Notice tone="warn">Модель диагностики не найдена. Установите комплект или проверьте папку моделей.</Notice>
                  ) : null}
                  <ul className="k2-simple-list">
                    {(agroModel.items || []).map((item) => {
                      const active = agroModel.model === item.id;
                      const accuracy = item.calibration?.test?.accuracy ?? item.metrics?.test_accuracy;
                      const dataset = item.metrics?.dataset || "датасет не указан";
                      return (
                        <li key={item.id} className="k2-agro-model-row">
                          <div>
                            <b>{agroModelLabel(item.id)}</b>
                            <span className="k2-fine">{agroModelHint(item.id)}</span>
                            <small>
                              {item.classes} классов · {item.size_mb} МБ · тест accuracy{" "}
                              {accuracy != null ? `${Math.round(Number(accuracy) * 100)}%` : "—"} · {dataset}
                            </small>
                          </div>
                          {active ? (
                            <span className="k2-tag is-ok">Активна</span>
                          ) : (
                            <button
                              type="button"
                              className="k2-btn is-small"
                              disabled={agroModelBusy === item.id}
                              onClick={() => void chooseAgroModel(item.id)}
                            >
                              {agroModelBusy === item.id ? <Spinner label="Переключаем…" /> : "Выбрать"}
                            </button>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                  <p className="k2-fine">{agroModel.note}</p>
                  {agroModel.metrics ? (
                    <Disclosure summary="Технические сведения о выбранной модели">
                      <dl className="k2-facts is-two">
                        <div><dt>Идентификатор</dt><dd className="k2-mono">{agroModel.model}</dd></div>
                        <div><dt>Архитектура</dt><dd>{String(agroModel.metrics.architecture || "—")}</dd></div>
                        <div><dt>Датасет</dt><dd>{String(agroModel.metrics.dataset || "—")}</dd></div>
                        <div><dt>Лицензия</dt><dd>{String(agroModel.metrics.license || "—")}</dd></div>
                        <div><dt>Тест accuracy</dt><dd>{agroModel.metrics.test_accuracy != null ? `${Math.round(agroModel.metrics.test_accuracy * 100)}%` : "—"}</dd></div>
                        <div><dt>Тест macro-F1</dt><dd>{agroModel.metrics.test_macro_f1 != null ? agroModel.metrics.test_macro_f1.toFixed(3) : "—"}</dd></div>
                        {agroModel.calibration?.temperature ? (
                          <div><dt>Калибровка температуры</dt><dd>{agroModel.calibration.temperature}</dd></div>
                        ) : null}
                        {agroModel.calibration?.test?.ece_after != null ? (
                          <div>
                            <dt>ECE на тесте</dt>
                            <dd>
                              {Math.round(Number(agroModel.calibration.test.ece_before || 0) * 100)}% → {Math.round(Number(agroModel.calibration.test.ece_after) * 100)}%
                            </dd>
                          </div>
                        ) : null}
                      </dl>
                      {agroModel.calibration?.note ? <p className="k2-fine">{agroModel.calibration.note}</p> : null}
                    </Disclosure>
                  ) : null}
                </>
              ) : null}
            </section>
            <section className="k2-block">
              <div className="k2-block-head">
                <div>
                  <h2>Комплекты моделей для кадров и анализа</h2>
                  <p>Скачивание с проверкой SHA-256, импорт файла, удаление и выбор активной модели. Первый запуск можно повторить мастером.</p>
                </div>
              </div>
              {modelError ? <Notice tone="error" onClose={() => setModelError("")}>{modelError}</Notice> : null}
              {modelNotice ? <Notice tone="ok" onClose={() => setModelNotice("")}>{modelNotice}</Notice> : null}
              <Disclosure summary="Комплекты, реестр и проверка файлов моделей">
                <ModelsPanel
                  models={models}
                  selected={(entry) => Boolean(models && (models.selected === entry.key || models.selected === entry.model_id))}
                  onChoose={chooseModel}
                  onOpenSetup={onOpenSetup}
                />
              </Disclosure>
            </section>
          </div>
        ) : null}

        {tab === "data" ? (
          <div className="k2-settings-stack">
            <section className="k2-block">
              <div className="k2-block-head">
                <div>
                  <h2>Данные и контролируемое обучение</h2>
                  <p>Подтверждённые и исправленные результаты хранятся отдельно от исходных прогнозов. Автоматическое дообучение не запускается.</p>
                </div>
              </div>
              {learningError ? <Notice tone="error">{learningError}</Notice> : null}
              {!learning && !learningError ? <LoadingBlock label="Считаем сводку по данным…" /> : null}
              {learning ? (
                <>
                  <dl className="k2-facts is-four">
                    <div><dt>Всего наблюдений</dt><dd>{learning.counts.total}</dd></div>
                    <div><dt>Подтверждено</dt><dd>{learning.counts.confirmed}</dd></div>
                    <div><dt>Исправлено</dt><dd>{learning.counts.corrected}</dd></div>
                    <div><dt>Ждут проверки</dt><dd>{learning.counts.pending}</dd></div>
                    <div><dt>Низкая уверенность</dt><dd>{learning.counts.low_confidence_pending}</dd></div>
                    <div><dt>Групп дублей SHA-256</dt><dd>{learning.counts.duplicate_groups}</dd></div>
                    <div><dt>Готово к экспорту</dt><dd>{learning.counts.exportable}</dd></div>
                    <div><dt>Отклонено</dt><dd>{learning.counts.rejected}</dd></div>
                  </dl>
                  <div className="k2-link-row">
                    <a className="k2-btn is-primary" href={learning.exports.csv}>Экспорт исправленных меток · CSV</a>
                    <a className="k2-btn is-ghost" href={learning.exports.jsonl}>JSONL</a>
                  </div>
                  <p className="k2-fine">{learning.split_policy}</p>
                  <p className="k2-fine">{learning.reference}</p>
                  {learning.duplicates.length ? (
                    <Disclosure summary={`Возможные дубли снимков (${learning.duplicates.length})`}>
                      <ul className="k2-limits">
                        {learning.duplicates.slice(0, 8).map((dup) => (
                          <li key={dup.sha256}><span className="k2-mono">{dup.sha256.slice(0, 20)}…</span> — наблюдений: {dup.observations.length}</li>
                        ))}
                      </ul>
                    </Disclosure>
                  ) : null}
                  {learning.recent_corrected.length ? (
                    <Disclosure summary={`Последние исправления (${learning.recent_corrected.length})`}>
                      <ul className="k2-limits">
                        {learning.recent_corrected.map((row) => (
                          <li key={String(row.id)}>
                            {formatDate(String(row.reviewed_at || row.created_at || ""), true)} · модель: {String(row.crop || "")} · {String(row.disease || "")} → исправлено: {String(row.corrected_crop || "—")} · {String(row.corrected_disease || "—")} ({String(row.reviewer || "специалист")})
                          </li>
                        ))}
                      </ul>
                    </Disclosure>
                  ) : null}
                </>
              ) : null}
            </section>
            <section className="k2-block">
              <div className="k2-block-head">
                <div>
                  <h2>Перенос проекта между компьютерами</h2>
                  <p>
                    ZIP-архив содержит проект, съёмки, поля, наблюдения, задачи, исследования BioLab, допущения экономики и связанные файлы с контрольными суммами SHA-256.
                    Импорт только добавляет отсутствующие записи и никогда не перезаписывает существующие.
                  </p>
                </div>
              </div>
              {importError ? <Notice tone="error" onClose={() => setImportError("")}>{importError}</Notice> : null}
              {importNotice ? <Notice tone="ok" onClose={() => setImportNotice("")}>{importNotice}</Notice> : null}
              <div className="k2-form-grid is-two">
                <label className="k2-field">
                  <span>Проект для экспорта</span>
                  <select value={exportProjectId} onChange={(event) => setExportProjectId(event.target.value)}>
                    <option value="">Выберите проект</option>
                    {projects.map((project) => (
                      <option key={project.id} value={project.id}>{project.name}</option>
                    ))}
                  </select>
                </label>
                <div className="k2-field">
                  <span>Скачать архив</span>
                  {exportProjectId ? (
                    <a className="k2-btn" href={apiUrl(`/api/intelligence/projects/${encodeURIComponent(exportProjectId)}/export.zip`)}>
                      Скачать ZIP проекта
                    </a>
                  ) : (
                    <span className="k2-fine">Сначала выберите проект из списка.</span>
                  )}
                </div>
              </div>
              <div className="k2-upload-row">
                <input
                  ref={importInputRef}
                  type="file"
                  accept=".zip,application/zip"
                  hidden
                  onChange={(event) => {
                    setImportFile(event.target.files?.[0] || null);
                    setImportError("");
                    setImportNotice("");
                    event.target.value = "";
                  }}
                />
                <button type="button" className="k2-btn" onClick={() => importInputRef.current?.click()}>
                  Выбрать ZIP для импорта
                </button>
                <span className="k2-fine">{importFile ? importFile.name : "Архив KARDON, созданный на другом компьютере."}</span>
                <button type="button" className="k2-btn is-primary" disabled={!importFile || importBusy} onClick={() => void runImport()}>
                  {importBusy ? <Spinner label="Импортируем…" /> : "Импортировать"}
                </button>
              </div>
              <p className="k2-fine">
                Если запись с таким же идентификатором уже есть, она пропускается и попадает в счётчик «пропущено». Перед импортом полезно сделать резервную копию базы в разделе «Расширенные».
              </p>
            </section>
            <BackupsPanel />
          </div>
        ) : null}

        {tab === "interface" ? (
          <section className="k2-block">
            <div className="k2-block-head">
              <div>
                <h2>Интерфейс</h2>
                <p>Язык рабочих экранов. Остальные настройки применяются автоматически.</p>
              </div>
            </div>
            <div className="k2-settings-row">
              <div>
                <b>Язык интерфейса</b>
                <span>Основной язык — русский; английский доступен для совместимости.</span>
              </div>
              <div className="k2-segmented" role="group" aria-label="Язык интерфейса">
                <button type="button" className={lang === "ru" ? "is-active" : ""} onClick={() => setLang("ru")}>Русский</button>
                <button type="button" className={lang === "en" ? "is-active" : ""} onClick={() => setLang("en")}>English</button>
              </div>
            </div>
            <div className="k2-settings-row">
              <div>
                <b>Анимации</b>
                <span>KARDON уважает системную настройку «Уменьшить движение» и отключает переходы автоматически.</span>
              </div>
              <span className="k2-tag">{window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "уменьшено" : "обычные"}</span>
            </div>
          </section>
        ) : null}

        {tab === "updates" ? <UpdatesPanel /> : null}

        {tab === "advanced" ? (
          <div className="k2-settings-stack">
            <Notice tone="info">
              Расширенный режим для диагностики и технических специалистов. Обычная работа с полями, съёмками и отчётами в этих разделах не нуждается.
            </Notice>
            {diagError ? <Notice tone="error" onClose={() => setDiagError("")}>{diagError}</Notice> : null}
            {supportNotice ? <Notice tone="ok" onClose={() => setSupportNotice("")}>{supportNotice}</Notice> : null}
            {diagnostics ? (
              <DiagnosticsPanel
                diagnostics={diagnostics}
                audit={audit ? { items: audit.items || [], verify: audit.verify } : null}
                onOpenHealth={() => setHealthOpen(true)}
                onSupport={() => void support()}
                supportBusy={supportBusy}
                notice={supportNotice}
              />
            ) : !diagError ? (
              <LoadingBlock label="Собираем диагностику…" />
            ) : null}
            <section className="k2-block">
              <h2>Рабочие разделы без старых страниц</h2>
              <p className="k2-fine">
                Прежние маршруты /agro, /app, /documents и /console открывают те же разделы рабочего пространства:
                план работ, пакетный анализ и анализ кадра, документы и OCR.
              </p>
              <div className="k2-link-row">
                <button type="button" className="k2-btn is-ghost is-small" onClick={() => go ? go("plan") : openPath?.("/agro")}>План работ и техника</button>
                <button type="button" className="k2-btn is-ghost is-small" onClick={() => go ? go("analysis", { tab: "batch" }) : openPath?.("/app")}>Пакетный анализ листьев</button>
                <button type="button" className="k2-btn is-ghost is-small" onClick={() => go ? go("analysis", { tab: "frame" }) : openPath?.("/app")}>Анализ кадра</button>
                <button type="button" className="k2-btn is-ghost is-small" onClick={() => go ? go("reports", { tab: "documents" }) : openPath?.("/documents")}>Документы и OCR</button>
              </div>
            </section>
            <PluginsPanel />
          </div>
        ) : null}
      </div>

      <HealthCenter open={healthOpen} onClose={() => setHealthOpen(false)} />
    </div>
  );
}
