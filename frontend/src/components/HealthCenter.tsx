import { useCallback, useEffect, useState } from "react";
import { createBackup, createSupportBundle, getDiagnostics, type Diagnostics } from "../lib/api";

type Props = {
  open: boolean;
  onClose: () => void;
};

function formatUptime(seconds: number): string {
  if (seconds < 60) return `${seconds} с`;
  if (seconds < 3600) return `${Math.round(seconds / 60)} мин`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)} ч`;
  return `${Math.round(seconds / 86400)} д`;
}

export function StatusStrip({
  diagnostics,
  queueCount,
  modelName,
  onOpenHealth,
  onOpenPalette,
}: {
  diagnostics: Diagnostics | null;
  queueCount: number;
  modelName: string;
  onOpenHealth: () => void;
  onOpenPalette: () => void;
}) {
  const degraded = Boolean(
    diagnostics && (diagnostics.models.degraded || diagnostics.disk.low || diagnostics.recovery.interrupted),
  );
  return (
    <div className="workspace-statusbar" role="status" aria-label="Состояние приложения">
      <span className={`status-dot${degraded ? " is-warn" : ""}`} aria-hidden="true" />
      <span>{diagnostics?.app.version ? `KARDON ${diagnostics.app.version}` : "KARDON"}</span>
      <span className="status-sep" aria-hidden="true" />
      <span>{modelName || "модель не выбрана"}</span>
      <span className="status-sep" aria-hidden="true" />
      <span>{queueCount > 0 ? `в очереди ${queueCount}` : "очередь пуста"}</span>
      {diagnostics?.disk.free_gb !== undefined && (
        <>
          <span className="status-sep" aria-hidden="true" />
          <span className={diagnostics.disk.low ? "is-warn" : ""}>диск {diagnostics.disk.free_gb} ГБ</span>
        </>
      )}
      {degraded && <span className="status-warn">ограниченный режим</span>}
      <span className="status-spacer" />
      <button type="button" className="status-link" onClick={onOpenHealth}>
        Диагностика
      </button>
      <button type="button" className="status-link" onClick={onOpenPalette} title="Ctrl+K">
        Поиск
      </button>
    </div>
  );
}

export function HealthCenter({ open, onClose }: Props) {
  const [data, setData] = useState<Diagnostics | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [supportBusy, setSupportBusy] = useState(false);
  const [message, setMessage] = useState("");

  async function support() {
    setSupportBusy(true);
    try {
      const result = await createSupportBundle();
      window.open(result.download_url, "_blank", "noopener");
      setMessage(`Пакет диагностики готов: ${result.name} (${result.size_mb} МБ)`);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setSupportBusy(false);
    }
  }

  const load = useCallback(async () => {
    try {
      setData(await getDiagnostics(true));
      setError("");
    } catch (exc) {
      setError(String(exc));
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    void load();
  }, [open, load]);

  if (!open) return null;

  return (
    <aside className="health-panel" role="dialog" aria-modal="false" aria-label="Health Center">
      <header>
        <div>
          <p className="mono">Health Center</p>
          <h2>Состояние приложения</h2>
        </div>
        <div className="workspace-actions">
          <button type="button" className="btn ghost" disabled={supportBusy} onClick={() => void support()}>
            {supportBusy ? "Собираю…" : "Пакет диагностики"}
          </button>
          <button type="button" className="btn ghost" onClick={() => void load()}>
            Обновить
          </button>
          <button type="button" className="btn ghost" onClick={onClose}>
            Закрыть
          </button>
        </div>
      </header>

      {error && <p className="workspace-alert">{error}</p>}
      {!data && !error && <p className="workspace-note">Собираю диагностику…</p>}

      {data && (
        <div className="health-body">
          <dl className="health-grid">
            <div>
              <dt>Версия</dt>
              <dd>{data.app.version}</dd>
            </div>
            <div>
              <dt>Работает</dt>
              <dd>{formatUptime(data.app.uptime_s)}</dd>
            </div>
            <div>
              <dt>Python</dt>
              <dd>{data.system.python}</dd>
            </div>
            <div>
              <dt>CPU</dt>
              <dd>
                {data.system.count} ядер
                {data.system.percent !== undefined ? ` · ${data.system.percent}%` : ""}
              </dd>
            </div>
            <div>
              <dt>RAM</dt>
              <dd>
                {data.system.memory_available_mb !== undefined
                  ? `${Math.round(data.system.memory_available_mb / 1024)} из ${Math.round(
                      (data.system.memory_total_mb || 0) / 1024,
                    )} ГБ свободно`
                  : "н/д"}
              </dd>
            </div>
            <div>
              <dt>GPU</dt>
              <dd>
                {data.gpu.available
                  ? data.gpu.devices.map((device) => `${device.name} · ${device.memory_used_mb}/${device.memory_total_mb} МБ`).join(", ")
                  : "нет CUDA-устройства"}
              </dd>
            </div>
            <div>
              <dt>Диск</dt>
              <dd className={data.disk.low ? "is-warn" : ""}>
                {data.disk.free_gb} ГБ свободно из {data.disk.total_gb} ГБ
              </dd>
            </div>
            <div>
              <dt>База</dt>
              <dd className={data.database.quick_check && data.database.quick_check !== "ok" ? "is-warn" : ""}>
                {data.database.quick_check || "н/д"} · {data.database.size_mb ?? 0} МБ · {data.database.analyses ?? 0} анализов
              </dd>
            </div>
            <div>
              <dt>Модели</dt>
              <dd className={data.models.degraded ? "is-warn" : ""}>
                {data.models.present.length} из {data.models.present.length + data.models.missing.length}
                {data.models.degraded ? " · ограниченный режим" : ""}
              </dd>
            </div>
            <div>
              <dt>Очередь</dt>
              <dd>
                {data.recovery.jobs.length} задач · {data.recovery.interrupted} зависших кадров
              </dd>
            </div>
          </dl>

          {data.models.missing.length > 0 && (
            <section>
              <h3>Нет весов</h3>
              <p className="mono">{data.models.missing.join(", ")}</p>
              <p className="workspace-note">Положите файлы в {data.models.dir}. Без них доступен анализ огня и дыма.</p>
            </section>
          )}

          {data.recovery.interrupted > 0 && (
            <section>
              <h3>Восстановление</h3>
              <p>
                {data.recovery.interrupted} кадров остались в состоянии обработки. Перезапустите приложение:
                очередь восстановит их и продолжит работу.
              </p>
            </section>
          )}

          <section>
            <div className="workspace-section-head">
              <h3>Резервные копии</h3>
              <button
                type="button"
                className="btn ghost"
                disabled={busy}
                onClick={() => {
                  setBusy(true);
                  createBackup("Health Center")
                    .then((result) => {
                      setMessage(`Создан ${result.name} · ${result.size_mb} МБ`);
                      return load();
                    })
                    .catch((exc) => setError(String(exc)))
                    .finally(() => setBusy(false));
                }}
              >
                {busy ? "Копирую…" : "Создать бэкап"}
              </button>
            </div>
            {message && <p className="workspace-note">{message}</p>}
            {data.backups.length === 0 ? (
              <p className="workspace-note">Копий пока нет.</p>
            ) : (
              <ul className="health-list mono">
                {data.backups.map((item) => (
                  <li key={item.name}>
                    {item.name} · {item.size_mb} МБ · {item.created_at}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section>
            <h3>Последние ошибки</h3>
            {data.recent_errors.length === 0 ? (
              <p className="workspace-note">В журнале нет ошибок.</p>
            ) : (
              <ul className="health-errors mono">
                {data.recent_errors.map((item, index) => (
                  <li key={index}>{item.line}</li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </aside>
  );
}
