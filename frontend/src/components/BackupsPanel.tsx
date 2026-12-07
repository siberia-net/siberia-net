import { useEffect, useState } from "react";
import {
  createDeltaBackup,
  getDeltaBackups,
  restoreDeltaBackup,
  type DeltaSnapshot,
} from "../lib/api";
import { shortDate } from "../lib/format";
import { useI18n } from "../lib/i18n";

export function BackupsPanel() {
  const { t, lang } = useI18n();
  const [items, setItems] = useState<DeltaSnapshot[]>([]);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = () => {
    getDeltaBackups()
      .then((data) => setItems(data.items))
      .catch((exc) => setError(String(exc)));
  };

  useEffect(load, []);

  const create = async () => {
    setBusy("create");
    setError("");
    try {
      const created = await createDeltaBackup("Ручная резервная копия");
      setNotice(`${t("backups.create")}: ${created.id}`);
      load();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy("");
    }
  };

  const restore = async (snapshot: DeltaSnapshot) => {
    if (!window.confirm(t("backups.confirm"))) return;
    setBusy(snapshot.id);
    setError("");
    try {
      const result = await restoreDeltaBackup(snapshot.id);
      setNotice(`${t("backups.restored")} · ${result.restored_files}`);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy("");
    }
  };

  const last = items[0];

  return (
    <section className="settings-panel" aria-labelledby="backups-title">
      <div className="section-heading">
        <div>
          <h2 id="backups-title">{t("backups.title")}</h2>
          <p>{t("backups.hint")}</p>
        </div>
        <button className="btn" type="button" onClick={() => void create()} disabled={Boolean(busy)}>
          {busy === "create" ? t("backups.creating") : t("backups.create")}
        </button>
      </div>

      <div className="backup-summary">
        <div>
          <span>{t("backups.last")}</span>
          <b>{last ? new Date(last.created_at).toLocaleString(lang) : t("backups.none")}</b>
        </div>
        <div>
          <span>{t("backups.size")}</span>
          <b>{last ? `${last.size_mb} МБ` : "—"}</b>
        </div>
        <div>
          <span>{t("backups.docs")}</span>
          <b>{last?.documents ?? 0}</b>
        </div>
      </div>

      <ul className="backup-list">
        {items.map((item) => (
          <li key={item.id}>
            <div>
              <b>{shortDate(item.created_at)}</b>
              <span className="muted">
                {item.size_mb} МБ · {item.documents} {t("backups.docs")}
                {item.reused ? ` · ${item.reused} ${t("backups.reused")}` : ""}
              </span>
            </div>
            <button className="chip" type="button" disabled={Boolean(busy)} onClick={() => void restore(item)}>
              {busy === item.id ? t("common.loading") : t("backups.restore")}
            </button>
          </li>
        ))}
      </ul>
      {!items.length ? <p className="settings-note">{t("backups.none")}</p> : null}
      {notice ? <p className="settings-ok" role="status">{notice}</p> : null}
      {error ? <p className="settings-error" role="alert">{error}</p> : null}
    </section>
  );
}
