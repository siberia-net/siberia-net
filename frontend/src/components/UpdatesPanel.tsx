import { useEffect, useState } from "react";
import { useI18n } from "../lib/i18n";
import {
  checkForUpdates,
  currentVersion,
  installUpdate,
  lastCheck,
  remindLater,
  restartApplication,
  updaterSupported,
  type InstallProgress,
  type UpdateInfo,
} from "../lib/updater";

const IDLE: InstallProgress = { phase: "idle", downloaded: 0, total: 0, percent: 0, message: "" };

export function UpdatesPanel() {
  const { t, lang } = useI18n();
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<InstallProgress>(IDLE);
  const [error, setError] = useState("");
  const [checked, setChecked] = useState(lastCheck());

  useEffect(() => {
    void currentVersion().then((version) => setInfo({ available: false, current: version || "1.3.0" }));
  }, []);

  const check = async () => {
    setBusy(true);
    setError("");
    try {
      const next = await checkForUpdates();
      setInfo(next);
      setChecked(lastCheck());
    } catch (exc) {
      setError(`${t("updates.error")} ${String(exc)}`);
    } finally {
      setBusy(false);
    }
  };

  const install = async () => {
    setBusy(true);
    setError("");
    try {
      await installUpdate(setProgress);
    } catch (exc) {
      setProgress({ ...IDLE, phase: "error", message: String(exc) });
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  };

  const supported = updaterSupported();
  const current = info?.current || "1.3.0";
  const date = info?.date ? new Date(info.date).toLocaleDateString(lang) : "";

  return (
    <section className="settings-panel" aria-labelledby="updates-title">
      <div className="section-heading">
        <div>
          <h2 id="updates-title">{t("updates.title")}</h2>
          <p>{t("updates.signature")}</p>
        </div>
        <span className={`version-pill${info?.available ? " is-new" : ""}`}>
          {info?.available ? `${t("updates.available")} ${info.version}` : `${t("common.version")} ${current}`}
        </span>
      </div>

      <div className="update-card">
        <div className="update-version">
          <span className="update-mark" aria-hidden="true" />
          <div>
            <b>KARDON {current}</b>
            <span>
              {info?.available
                ? `${t("updates.available")}: ${info.version}${date ? ` · ${date}` : ""}`
                : t("updates.upToDate")}
            </span>
          </div>
        </div>
        <div className="update-actions">
          <button className="btn ghost" type="button" onClick={() => void check()} disabled={busy || !supported}>
            {busy && !info?.available ? t("updates.checking") : t("updates.check")}
          </button>
          {info?.available && progress.phase === "idle" ? (
            <button className="btn" type="button" onClick={() => void install()} disabled={busy}>
              {t("updates.install")}
            </button>
          ) : null}
          {progress.phase === "ready" ? (
            <button className="btn" type="button" onClick={() => void restartApplication()}>
              {t("updates.restart")}
            </button>
          ) : null}
        </div>
      </div>

      {progress.phase !== "idle" ? (
        <div className={`update-progress is-${progress.phase}`} role="status">
          <p>{progress.message}</p>
          <div className="progress-track" aria-hidden="true">
            <span style={{ transform: `scaleX(${Math.max(0.02, progress.percent / 100)})` }} />
          </div>
          {progress.total > 0 ? (
            <span className="muted">
              {(progress.downloaded / 1024 / 1024).toFixed(1)} / {(progress.total / 1024 / 1024).toFixed(1)} МБ
            </span>
          ) : null}
        </div>
      ) : null}

      {info?.notes ? (
        <div className="update-notes">
          <h3>{t("updates.notes")}</h3>
          <p>{info.notes}</p>
        </div>
      ) : null}

      <dl className="settings-facts">
        <div>
          <dt>{t("updates.last")}</dt>
          <dd>{checked ? new Date(checked).toLocaleString(lang) : "—"}</dd>
        </div>
        <div>
          <dt>{t("updates.backup")}</dt>
          <dd>{t("backups.title")}</dd>
        </div>
        <div>
          <dt>{t("updates.offline")}</dt>
          <dd>GitHub Releases</dd>
        </div>
      </dl>

      {!supported ? <p className="settings-note">{t("updates.desktopOnly")}</p> : null}
      {info?.available ? (
        <button className="link" type="button" onClick={() => { remindLater(); setInfo({ ...info, available: false }); }}>
          {t("updates.later")}
        </button>
      ) : null}
      {error ? <p className="settings-error" role="alert">{error}</p> : null}
    </section>
  );
}
