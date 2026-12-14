import { useEffect, useMemo, useRef, useState } from "react";
import {
  createAgroField,
  createProject,
  createSeries,
  getProject,
  getProjects,
  uploadSeriesBatch,
  type Project,
  type Series,
} from "../lib/api";
import { friendlyError, formatBytes } from "../lib/format";
import { Icon, Modal, Notice, Spinner, type GoFn } from "./shared";
import { getFieldCards, type FieldCard } from "./workApi";

type Target = {
  projectId: string;
  fieldId: string;
  label: string;
  isDemo?: boolean;
};

const IMAGE_EXT = /\.(jpe?g|png|webp|bmp|tiff?)$/i;

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export function SurveyImport({
  open,
  onClose,
  go,
  initialProjectId,
  initialFieldId,
}: {
  open: boolean;
  onClose: () => void;
  go: GoFn;
  initialProjectId?: string;
  initialFieldId?: string;
}) {
  const [cards, setCards] = useState<FieldCard[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [targetKey, setTargetKey] = useState("");
  const [createNew, setCreateNew] = useState(false);
  const [newField, setNewField] = useState({ name: "", crop: "", season: String(new Date().getFullYear()), area: "" });
  const [mode, setMode] = useState<"vegetation" | "fire" | "objects">("vegetation");
  const [seriesName, setSeriesName] = useState("");
  const [capturedAt, setCapturedAt] = useState(todayIso());
  const [location, setLocation] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [rejected, setRejected] = useState<string[]>([]);
  const [step, setStep] = useState<"target" | "files" | "processing" | "done">("target");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<{ text: string; series?: Series; project?: Project }>({ text: "" });
  const [result, setResult] = useState<{ projectId: string; seriesId: string; accepted: number; ready: number; errors: number; findings: number; pending: number } | null>(null);
  const dropRef = useRef<HTMLDivElement>(null);
  const pollTimer = useRef<number | null>(null);
  const cancelRef = useRef(false);
  const resolvedRef = useRef<{ projectId: string; fieldId?: string; name: string } | null>(null);

  useEffect(() => {
    cancelRef.current = false;
    if (!open) return;
    setStep("target");
    setError("");
    setFiles([]);
    setRejected([]);
    setResult(null);
    setBusy(false);
    resolvedRef.current = null;
    setMode("vegetation");
    setSeriesName(`Съёмка ${new Date().toLocaleDateString("ru-RU")}`);
    setCapturedAt(todayIso());
    setLocation("");
    setNewField({ name: "", crop: "", season: String(new Date().getFullYear()), area: "" });
    Promise.all([getFieldCards().catch(() => ({ items: [] as FieldCard[] })), getProjects().catch(() => ({ items: [] as Project[] }))])
      .then(([cardData, projectData]) => {
        if (cancelRef.current) return;
        setCards(cardData.items);
        setProjects(projectData.items);
        const linked = new Set(cardData.items.filter((c) => c.kind === "field" && c.project_id).map((c) => c.project_id));
        const choices: Target[] = cardData.items
          .filter((c) => c.kind === "field" && c.project_id && !c.is_demo)
          .map((c) => ({ projectId: c.project_id, fieldId: c.field_id, label: `${c.name}${c.crop ? ` · ${c.crop}` : ""}` }));
        for (const project of projectData.items) {
          if (linked.has(project.id) || project.is_demo) continue;
          choices.push({ projectId: project.id, fieldId: "", label: `${project.name} · проект без паспорта`, isDemo: project.is_demo });
        }
        const preferred =
          choices.find((c) => initialFieldId && c.fieldId === initialFieldId) ||
          choices.find((c) => initialProjectId && c.projectId === initialProjectId) ||
          choices[0];
        if (preferred) {
          setTargetKey(preferred.projectId);
          setCreateNew(false);
        } else {
          setCreateNew(true);
          setTargetKey("");
        }
      })
      .catch(() => undefined);
    return () => {
      cancelRef.current = true;
      if (pollTimer.current) {
        window.clearInterval(pollTimer.current);
        pollTimer.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const targets = useMemo<Target[]>(() => {
    const linked = new Set(cards.filter((c) => c.kind === "field" && c.project_id).map((c) => c.project_id));
    const list: Target[] = cards
      .filter((c) => c.kind === "field" && c.project_id && !c.is_demo)
      .map((c) => ({ projectId: c.project_id, fieldId: c.field_id, label: `${c.name}${c.crop ? ` · ${c.crop}` : ""}` }));
    for (const project of projects) {
      if (linked.has(project.id) || project.is_demo) continue;
      list.push({ projectId: project.id, fieldId: "", label: `${project.name} · проект без паспорта` });
    }
    return list;
  }, [cards, projects]);

  const addFiles = (incoming: FileList | File[] | null) => {
    if (!incoming) return;
    const next = Array.from(incoming);
    const good: File[] = [];
    const bad: string[] = [];
    for (const file of next) {
      if (file.type.startsWith("image/") || IMAGE_EXT.test(file.name)) {
        if (file.size > 25 * 1024 * 1024) bad.push(`${file.name} — больше 25 МБ`);
        else good.push(file);
      } else {
        bad.push(`${file.name} — не изображение`);
      }
    }
    setFiles((current) => {
      const seen = new Set(current.map((file) => `${file.name}:${file.size}`));
      return [...current, ...good.filter((file) => !seen.has(`${file.name}:${file.size}`))];
    });
    setRejected(bad);
    setError("");
  };

  const ensureProject = async (): Promise<{ projectId: string; fieldId?: string; name: string }> => {
    if (createNew || !targetKey) {
      const title = newField.name.trim();
      const area = Number(newField.area.replace(",", "."));
      if (!title) throw new Error("Укажите название поля.");
      if (!Number.isFinite(area) || area <= 0) throw new Error("Площадь поля должна быть больше нуля.");
      const description = [newField.crop.trim(), newField.season.trim(), `${area} га`].filter(Boolean).join(" · ");
      const project = await createProject(title, description);
      const field = await createAgroField({
        name: title,
        crop: newField.crop.trim(),
        season: newField.season.trim(),
        area_ha: area,
        project_id: project.id,
      });
      return { projectId: project.id, fieldId: field.field.field_id, name: title };
    }
    const target = targets.find((item) => item.projectId === targetKey);
    if (!target) throw new Error("Выберите поле или проект для съёмки.");
    return { projectId: target.projectId, fieldId: target.fieldId, name: target.label };
  };

  const beginFiles = () => {
    setError("");
    if (createNew || !targetKey) {
      const title = newField.name.trim();
      const area = Number(newField.area.replace(",", "."));
      if (!title) {
        setError("Укажите название поля.");
        return;
      }
      if (!Number.isFinite(area) || area <= 0) {
        setError("Площадь поля должна быть больше нуля.");
        return;
      }
    } else if (!targets.some((item) => item.projectId === targetKey)) {
      setError("Выберите поле или проект для съёмки.");
      return;
    }
    setStep("files");
  };

  const pollProject = (projectId: string, seriesId: string, accepted: number) => {
    const started = Date.now();
    const tick = async () => {
      try {
        const project = await getProject(projectId);
        if (cancelRef.current) return;
        const series = project.series.find((item) => item.id === seriesId);
        const items = series?.items || [];
        const ready = items.filter((item) => item.status === "ready").length;
        const errors = items.filter((item) => item.status === "error").length;
        const waiting = items.filter((item) => item.status === "pending" || item.status === "processing").length;
        setProgress({
          text: waiting > 0 ? `Обработано ${ready + errors} из ${items.length || accepted} кадров…` : "Обработка завершена.",
          series,
          project,
        });
        if (waiting === 0 || Date.now() - started > 10 * 60 * 1000) {
          if (pollTimer.current) {
            window.clearInterval(pollTimer.current);
            pollTimer.current = null;
          }
          const findings = items.reduce((sum, item) => sum + (item.summary?.findings || 0), 0);
          const reviewed = items.reduce((sum, item) => sum + Object.keys(item.reviews || {}).length, 0);
          setResult({
            projectId,
            seriesId,
            accepted,
            ready,
            errors,
            findings,
            pending: Math.max(0, findings - reviewed),
          });
          setStep("done");
        }
      } catch (exc) {
        if (cancelRef.current) return;
        if (pollTimer.current) {
          window.clearInterval(pollTimer.current);
          pollTimer.current = null;
        }
        setError(friendlyError(exc));
        setStep("files");
      }
    };
    void tick();
    pollTimer.current = window.setInterval(() => void tick(), 1300);
  };

  const upload = async () => {
    setError("");
    if (!files.length) {
      setError("Добавьте хотя бы один снимок.");
      return;
    }
    setBusy(true);
    setStep("processing");
    setProgress({ text: `Загружаем ${files.length} файлов…` });
    try {
      const target = resolvedRef.current || (await ensureProject());
      resolvedRef.current = target;
      const created = await createSeries(
        target.projectId,
        seriesName.trim() || `Съёмка ${new Date().toLocaleDateString("ru-RU")}`,
        capturedAt,
        mode,
        location.trim(),
        "local",
      );
      const response = await uploadSeriesBatch(created.id, files);
      if (!response.accepted) throw new Error("Сервер не принял ни одного файла. Проверьте формат и размер снимков.");
      setProgress({ text: `Файлы загружены (${response.accepted}). Начинаем анализ…`, series: response.series });
      setBusy(false);
      pollProject(target.projectId, created.id, response.accepted);
    } catch (exc) {
      setBusy(false);
      setStep("files");
      setError(friendlyError(exc));
    }
  };

  const handleClose = () => {
    if (step === "processing" || busy) {
      setError("Дождитесь завершения анализа или закройте окно после него — обработка уже поставлена в очередь.");
      return;
    }
    if (pollTimer.current) {
      window.clearInterval(pollTimer.current);
      pollTimer.current = null;
    }
    onClose();
  };

  return (
    <Modal open={open} title="Загрузить съёмку" onClose={handleClose} wide>
      <div className="k2-import">
        <ol className="k2-steps" aria-label="Этапы импорта">
          <li className={step === "target" ? "is-active" : step === "files" || step === "processing" || step === "done" ? "is-done" : ""}>1. Поле</li>
          <li className={step === "files" ? "is-active" : step === "processing" || step === "done" ? "is-done" : ""}>2. Файлы</li>
          <li className={step === "processing" ? "is-active" : step === "done" ? "is-done" : ""}>3. Анализ</li>
          <li className={step === "done" ? "is-active" : ""}>4. Результат</li>
        </ol>

        {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}

        {step === "target" ? (
          <div className="k2-import-step">
            <h3>Для какого поля загружаем?</h3>
            {targets.length ? (
              <div className="k2-choice-list">
                {targets.map((target) => (
                  <label key={target.projectId} className={`k2-choice${!createNew && targetKey === target.projectId ? " is-selected" : ""}`}>
                    <input
                      type="radio"
                      name="survey-target"
                      checked={!createNew && targetKey === target.projectId}
                      onChange={() => {
                        setTargetKey(target.projectId);
                        setCreateNew(false);
                      }}
                    />
                    <span><b>{target.label}</b></span>
                  </label>
                ))}
              </div>
            ) : (
              <p className="k2-fine">У вас ещё нет полей. Создайте первое поле прямо здесь — проект съёмок появится автоматически.</p>
            )}
            <label className={`k2-choice${createNew ? " is-selected" : ""}`}>
              <input
                type="radio"
                name="survey-target"
                checked={createNew}
                onChange={() => setCreateNew(true)}
              />
              <span><b>Новое поле</b></span>
            </label>
            {createNew ? (
              <div className="k2-form-grid is-two k2-subform">
                <label className="k2-field">
                  <span>Название поля</span>
                  <input value={newField.name} onChange={(event) => setNewField({ ...newField, name: event.target.value })} placeholder="Северный клин" />
                </label>
                <label className="k2-field">
                  <span>Культура</span>
                  <input value={newField.crop} onChange={(event) => setNewField({ ...newField, crop: event.target.value })} placeholder="Пшеница" />
                </label>
                <label className="k2-field">
                  <span>Сезон</span>
                  <input value={newField.season} onChange={(event) => setNewField({ ...newField, season: event.target.value })} />
                </label>
                <label className="k2-field">
                  <span>Площадь, га</span>
                  <input inputMode="decimal" value={newField.area} onChange={(event) => setNewField({ ...newField, area: event.target.value })} placeholder="42,5" />
                </label>
              </div>
            ) : null}
            <div className="k2-form-grid is-two k2-subform">
              <label className="k2-field">
                <span>Название съёмки</span>
                <input value={seriesName} onChange={(event) => setSeriesName(event.target.value)} placeholder="Осмотр в июне" />
              </label>
              <label className="k2-field">
                <span>Дата съёмки</span>
                <input type="date" value={capturedAt} onChange={(event) => setCapturedAt(event.target.value)} />
              </label>
              <label className="k2-field">
                <span>Место или ориентир (необязательно)</span>
                <input value={location} onChange={(event) => setLocation(event.target.value)} placeholder="Северное поле, участок 2" />
              </label>
              <label className="k2-field">
                <span>Что анализируем</span>
                <select value={mode} onChange={(event) => setMode(event.target.value as typeof mode)}>
                  <option value="vegetation">Растительность и состояние посевов</option>
                  <option value="fire">Дым и огонь</option>
                  <option value="objects">Служебные объекты (расширенный режим)</option>
                </select>
              </label>
            </div>
            <div className="k2-form-actions">
              <button type="button" className="k2-btn is-primary" onClick={beginFiles}>Далее — выбрать файлы</button>
              <button type="button" className="k2-btn is-ghost" onClick={handleClose}>Отмена</button>
            </div>
          </div>
        ) : null}

        {step === "files" ? (
          <div className="k2-import-step">
            <h3>Проверьте файлы перед анализом</h3>
            <div
              className="k2-dropzone"
              ref={dropRef}
              onDragOver={(event) => {
                event.preventDefault();
                dropRef.current?.classList.add("is-over");
              }}
              onDragLeave={() => dropRef.current?.classList.remove("is-over")}
              onDrop={(event) => {
                event.preventDefault();
                dropRef.current?.classList.remove("is-over");
                addFiles(event.dataTransfer.files);
              }}
            >
              <Icon name="upload" size={22} />
              <div>
                <b>Перетащите снимки сюда</b>
                <span>JPG, PNG, WebP, BMP, TIFF · до 25 МБ каждый. Папку можно выбрать кнопкой ниже.</span>
              </div>
              <div className="k2-link-row">
                <label className="k2-btn is-small">
                  Выбрать файлы
                  <input
                    type="file"
                    multiple
                    accept="image/*,.tif,.tiff"
                    hidden
                    onChange={(event) => {
                      addFiles(event.target.files);
                      event.target.value = "";
                    }}
                  />
                </label>
                <label className="k2-btn is-ghost is-small">
                  Выбрать папку
                  <input
                    type="file"
                    multiple
                    accept="image/*,.tif,.tiff"
                    hidden
                    {...({ webkitdirectory: "", directory: "" } as Record<string, string>)}
                    onChange={(event) => {
                      addFiles(event.target.files);
                      event.target.value = "";
                    }}
                  />
                </label>
              </div>
            </div>
            {rejected.length ? (
              <Notice tone="warn">
                Не добавлены: {rejected.slice(0, 4).join("; ")}{rejected.length > 4 ? ` и ещё ${rejected.length - 4}` : ""}.
              </Notice>
            ) : null}
            {files.length ? (
              <ul className="k2-file-list">
                {files.map((file) => (
                  <li key={`${file.name}:${file.size}`}>
                    <Icon name="surveys" size={15} />
                    <span><b>{file.name}</b><small>{formatBytes(file.size)}</small></span>
                    <button type="button" className="k2-icon-btn" aria-label={`Убрать ${file.name}`} onClick={() => setFiles((current) => current.filter((item) => item !== file))}>
                      <Icon name="close" size={14} />
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="k2-fine">Файлы ещё не выбраны. Можно добавить сразу несколько снимков или папку со съёмкой.</p>
            )}
            <div className="k2-form-actions">
              <button type="button" className="k2-btn is-primary" disabled={busy || !files.length} onClick={() => void upload()}>
                {busy ? <Spinner label="Загружаем…" /> : `Загрузить и проанализировать (${files.length})`}
              </button>
              <button
                type="button"
                className="k2-btn is-ghost"
                disabled={busy}
                onClick={() => {
                  resolvedRef.current = null;
                  setStep("target");
                }}
              >
                Назад
              </button>
            </div>
          </div>
        ) : null}

        {step === "processing" ? (
          <div className="k2-import-step k2-import-progress">
            <Spinner label={progress.text || "Обрабатываем съёмку…"} />
            {progress.series ? (
              <div className="k2-progress-list">
                {progress.series.items.slice(0, 8).map((item) => (
                  <div key={item.id} className={`k2-progress-row is-${item.status}`}>
                    <span>{item.source_name}</span>
                    <small>{item.status === "ready" ? "готово" : item.status === "error" ? item.error || "ошибка" : item.status === "processing" ? "обрабатывается" : "в очереди"}</small>
                  </div>
                ))}
                {progress.series.items.length > 8 ? <p className="k2-fine">И ещё {progress.series.items.length - 8} кадров…</p> : null}
              </div>
            ) : null}
            <p className="k2-fine">Обработка идёт локально на этом компьютере. Окно можно закрыть после завершения.</p>
          </div>
        ) : null}

        {step === "done" && result ? (
          <div className="k2-import-step k2-import-done">
            <span className="k2-done-mark"><Icon name="check" size={22} /></span>
            <h3>Съёмка обработана</h3>
            <dl className="k2-facts is-four">
              <div><dt>Принято файлов</dt><dd>{result.accepted}</dd></div>
              <div><dt>Готово</dt><dd>{result.ready}</dd></div>
              <div><dt>Находок</dt><dd>{result.findings}</dd></div>
              <div><dt>Ждут проверки</dt><dd>{result.pending}</dd></div>
            </dl>
            {result.errors ? (
              <Notice tone="warn">Не удалось обработать {result.errors} кадров. Откройте съёмку, чтобы увидеть причину и повторить обработку.</Notice>
            ) : null}
            {result.findings === 0 ? (
              <p className="k2-fine">Модель не выделила находок. Это наблюдение, а не подтверждение отсутствия проблем.</p>
            ) : null}
            <div className="k2-form-actions">
              <button type="button" className="k2-btn is-primary" onClick={() => { onClose(); go("surveys", { project: result.projectId }); }}>
                Открыть съёмку
              </button>
              {result.pending > 0 ? (
                <button type="button" className="k2-btn" onClick={() => { onClose(); go("tasks"); }}>
                  Проверить находки ({result.pending})
                </button>
              ) : null}
              <button type="button" className="k2-btn is-ghost" onClick={() => { onClose(); go("reports", { project: result.projectId }); }}>
                Перейти к отчёту
              </button>
            </div>
          </div>
        ) : null}
      </div>
    </Modal>
  );
}
