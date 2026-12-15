import { useEffect, useState } from "react";
import { deleteDemo, getDemoStatus, notifyDemoVisibility, resetDemo, setDemoVisibility, type DemoStatus } from "../lib/demoApi";
import { friendlyError, formatDate } from "../lib/format";
import { Notice, Spinner, type GoFn } from "./shared";

export function DemoSettings({ go }: { go?: GoFn }) {
  const [status, setStatus] = useState<DemoStatus | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = async () => {
    try {
      setStatus(await getDemoStatus());
      setError("");
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => {
      if (busy === "reset" || busy === "prepare") void getDemoStatus().then((next) => { setStatus(next); if (next.prepared) setBusy(""); }).catch(() => undefined);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [busy]);

  const toggle = async () => {
    if (!status) return;
    setBusy("visibility");
    setError("");
    try {
      const next = await setDemoVisibility(!status.visible);
      setStatus(next);
      notifyDemoVisibility();
      setNotice(next.visible ? "Раздел «Демонстрации» снова виден в навигации и обзоре." : "Раздел «Демонстрации» скрыт. Данные сохранены; включить можно здесь.");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  const reset = async () => {
    if (!window.confirm("Сбросить демонстрацию и восстановить исходные учебные данные из встроенного пакета? Реальные поля, проекты, исследования, модели, отчёты и настройки не будут затронуты.")) return;
    setBusy("reset");
    setError("");
    setNotice("");
    try {
      const next = await resetDemo();
      setStatus(next);
    } catch (exc) {
      setError(friendlyError(exc));
      setBusy("");
    }
  };

  const remove = async () => {
    if (!window.confirm("Удалить все демонстрационные данные с диска? Реальные данные пользователя не затрагиваются. Демонстрации можно будет подготовить заново.")) return;
    setBusy("delete");
    setError("");
    setNotice("");
    try {
      const next = await deleteDemo();
      setStatus(next);
      setNotice("Демонстрационные данные удалены. Раздел можно подготовить заново кнопкой «Подготовить демонстрации».");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  if (!status) {
    return <div className="k2-block">{error ? <Notice tone="error">{error}</Notice> : <p className="demo-note">Проверяем демонстрационный профиль…</p>}</div>;
  }

  return (
    <div className="k2-settings-stack demo-settings">
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Встроенные демонстрации KARDON</h2>
            <p>
              Демонстрационный профиль хранится отдельно от реальных данных хозяйства: собственный каталог и
              собственная база результатов. Скрытие, сброс и удаление не затрагивают ваши поля, проекты,
              исследования, модели, отчёты и настройки приложения.
            </p>
          </div>
          {status.visible && go ? (
            <button type="button" className="k2-btn is-primary is-small" onClick={() => go("demos")}>
              Открыть демонстрации
            </button>
          ) : null}
        </div>
        <dl className="demo-settings-list">
          <div><dt>Видимость раздела</dt><dd>{status.visible ? "Показан в навигации и обзоре" : "Скрыт (данные сохранены)"}</dd></div>
          <div><dt>Состояние профиля</dt><dd>{status.prepared ? "Готов к работе" : status.phase === "error" ? `Ошибка: ${status.error}` : status.phase === "preparing" ? `Подготовка… ${status.progress}%` : "Не подготовлен"}</dd></div>
          <div><dt>Встроенный пакет</dt><dd>{status.pack.ok ? `версия ${status.pack.version} · ${status.pack.materials} материалов · ${(status.pack.bytes / 1048576).toFixed(1)} МБ` : status.pack.reason}</dd></div>
          <div><dt>Демо-профиль на диске</dt><dd>{status.prepared ? `${(status.profile_bytes / 1048576).toFixed(1)} МБ · подготовлен ${status.summary.prepared_at ? formatDate(String(status.summary.prepared_at)) : "—"}` : status.profile_exists ? "Файлы профиля есть, но подготовка не завершена" : "Нет данных"}</dd></div>
          <div><dt>Сценарии</dt><dd>{status.pack.scenarios || 0} демонстраций · {status.pack.presentations || 0} маршрута презентации</dd></div>
          <div><dt>Изоляция</dt><dd>Отдельный процесс и БД; реальные данные не изменяются</dd></div>
        </dl>
        <div className="demo-settings-actions">
          <button type="button" className="k2-btn is-small" disabled={busy !== ""} onClick={() => void toggle()}>
            {busy === "visibility" ? <Spinner label="…" /> : status.visible ? "Скрыть раздел «Демонстрации»" : "Показать раздел «Демонстрации»"}
          </button>
          {!status.prepared || status.visible ? (
            <button type="button" className="k2-btn is-small" disabled={busy !== ""} onClick={() => void reset()}>
              {busy === "reset" ? <Spinner label="Готовим…" /> : status.prepared ? "Сбросить и восстановить" : "Подготовить демонстрации"}
            </button>
          ) : null}
          <button type="button" className="k2-btn is-ghost is-small" disabled={busy !== "" || !status.profile_exists} onClick={() => void remove()}>
            {busy === "delete" ? <Spinner label="Удаление…" /> : "Удалить демо-данные"}
          </button>
        </div>
        <p className="k2-fine">
          Сброс удаляет изменяемый демо-профиль и заново разворачивает материалы из встроенного пакета. Удаление
          очищает только демонстрационный профиль; после него демонстрации можно подготовить повторно.
        </p>
      </section>
    </div>
  );
}
