import type { Diagnostics } from "../lib/api";
import { shortDate } from "../lib/format";
import { useI18n } from "../lib/i18n";

type Props = {
  diagnostics: Diagnostics | null;
  audit: {
    items: Array<{ action: string; entity: string; created_at: string; hash: string }>;
    verify: { ok: boolean; entries: number; broken_at?: number };
  } | null;
  onOpenHealth: () => void;
  onSupport: () => void;
  supportBusy: boolean;
  notice?: string;
};

const LABELS: Record<string, string> = {
  backup_create: "Резервная копия",
  backup_restore: "Восстановление",
  support_bundle: "Пакет диагностики",
  report: "Отчёт",
  import: "Импорт",
  annotation_save: "Разметка",
  annotation_restore: "Версия разметки",
  organization_save: "Профиль организации",
  plugin_run: "Расширение",
  dataset_export: "Экспорт набора",
  review: "Проверка находки",
  sign: "Подпись отчёта",
};

export function DiagnosticsPanel({ diagnostics, audit, onOpenHealth, onSupport, supportBusy, notice }: Props) {
  const { t, lang } = useI18n();
  const db = diagnostics?.database;
  const errors = diagnostics?.recent_errors || [];

  return (
    <div className="diagnostics">
      <header className="section-heading">
        <div>
          <h1>{t("diag.title")}</h1>
          <p>{t("diag.technical")}</p>
        </div>
        <div className="section-actions">
          <button className="btn ghost" type="button" onClick={onSupport} disabled={supportBusy}>
            {supportBusy ? t("common.loading") : t("diag.support")}
          </button>
          <button className="btn" type="button" onClick={onOpenHealth}>{t("diag.openHealth")}</button>
        </div>
      </header>

      <div className="diag-grid">
        <article>
          <span>{t("diag.system")}</span>
          <b>{diagnostics?.system.percent != null ? `${diagnostics.system.percent}% CPU` : "—"}</b>
          <p>{diagnostics?.system.memory_percent != null ? `${diagnostics.system.memory_percent}% RAM` : "—"}</p>
        </article>
        <article>
          <span>{t("diag.disk")}</span>
          <b>{diagnostics?.disk.free_gb != null ? `${Math.round(diagnostics.disk.free_gb)} ГБ` : "—"}</b>
          <p>{diagnostics?.disk.used_percent != null ? `${diagnostics.disk.used_percent}% занято` : "—"}</p>
        </article>
        <article>
          <span>{t("diag.database")}</span>
          <b>{!db?.quick_check || db.quick_check === "skipped" ? "не проверялась" : db.quick_check}</b>
          <p>{db?.analyses ?? 0} анализов · {db?.projects ?? 0} проектов</p>
        </article>
        <article>
          <span>{t("diag.models")}</span>
          <b>{diagnostics?.models.present.length ?? 0}</b>
          <p>{diagnostics ? diagnostics.models.present.length + diagnostics.models.missing.length : 0} в реестре</p>
        </article>
      </div>

      <div className="diag-columns">
        <section className="diag-block">
          <h2>{t("diag.errors")}</h2>
          {errors.length ? (
            <ul className="diag-errors">
              {errors.slice(0, 6).map((error, index) => (
                <li key={index}>
                  <code>{error.line}</code>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">{t("diag.noErrors")}</p>
          )}
          <dl className="settings-facts">
            <div>
              <dt>{t("diag.uptime")}</dt>
              <dd>{diagnostics ? `${Math.floor(diagnostics.app.uptime_s / 60)} мин` : "—"}</dd>
            </div>
            <div>
              <dt>{t("diag.support")}</dt>
              <dd>{t("diag.supportHint")}</dd>
            </div>
          </dl>
          {notice ? <p className="settings-ok">{notice}</p> : null}
        </section>

        <section className="diag-block">
          <h2>{t("diag.audit")}</h2>
          {audit ? (
            <>
              <p className={audit.verify.ok ? "settings-ok" : "settings-error"}>
                {audit.verify.ok
                  ? `Целостность подтверждена · ${audit.verify.entries}`
                  : `Цепочка нарушена · ${audit.verify.broken_at ?? "—"}`}
              </p>
              <ul className="activity-list compact">
                {audit.items.slice(0, 40).map((entry, index) => (
                  <li key={`${entry.hash}-${index}`}>
                    <span className="activity-icon" aria-hidden="true" />
                    <div>
                      <b>{LABELS[entry.action] || entry.action.replaceAll("_", " ")}</b>
                      <span className="muted">{entry.entity || "локально"}</span>
                    </div>
                    <time className="muted">{shortDate(entry.created_at, lang)}</time>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p className="muted">{t("common.loading")}</p>
          )}
        </section>
      </div>
    </div>
  );
}
