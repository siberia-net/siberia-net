import { useEffect, useState } from "react";
import {
  deletePlugin,
  getPlugins,
  installPlugin,
  runPlugin,
  togglePlugin,
  type PluginEntry,
} from "../lib/api";
import { useI18n } from "../lib/i18n";

type Props = { projectId?: string };

function download(name: string, content: string, type: string) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export function PluginsPanel({ projectId = "" }: Props) {
  const { t } = useI18n();
  const [items, setItems] = useState<PluginEntry[]>([]);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [text, setText] = useState("  KARDON   сохраняет\n\n\nисходный текст   без лишних пробелов.  ");
  const [result, setResult] = useState("");

  const load = () => {
    getPlugins()
      .then((data) => setItems(data.items))
      .catch((exc) => setError(String(exc)));
  };

  useEffect(load, []);

  const toggle = async (item: PluginEntry) => {
    setBusy(item.id);
    try {
      await togglePlugin(item.id, !item.enabled);
      load();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy("");
    }
  };

  const remove = async (item: PluginEntry) => {
    if (!window.confirm(`${t("plugins.remove")}: ${item.name}?`)) return;
    setBusy(item.id);
    try {
      await deletePlugin(item.id);
      load();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy("");
    }
  };

  const install = async (file: File | undefined) => {
    if (!file) return;
    setBusy("install");
    setError("");
    try {
      const manifest = JSON.parse(await file.text()) as Record<string, unknown>;
      await installPlugin(manifest);
      setNotice(`Установлено: ${String(manifest.name || manifest.id || "расширение")}`);
      load();
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy("");
    }
  };

  const run = async (item: PluginEntry) => {
    setBusy(item.id);
    setError("");
    setNotice("");
    try {
      const output = await runPlugin(item.id, projectId, item.type === "transform" ? text : "");
      if (item.type === "transform") {
        setResult(output.content);
        setNotice(`${item.name} · ${output.output_bytes ?? output.content.length} байт`);
      } else {
        download(output.filename, output.content, output.content_type);
        setNotice(`${item.name} · ${output.rows ?? 0}`);
      }
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy("");
    }
  };

  return (
    <section className="settings-panel" aria-labelledby="plugins-title">
      <div className="section-heading">
        <div>
          <h2 id="plugins-title">{t("plugins.title")}</h2>
          <p>{t("plugins.hint")}</p>
        </div>
        <label className="btn ghost small install-plugin">
          {busy === "install" ? t("common.loading") : "Установить расширение"}
          <input
            type="file"
            accept="application/json,.json"
            hidden
            onChange={(event) => {
              void install(event.target.files?.[0]);
              event.target.value = "";
            }}
          />
        </label>
      </div>

      <ul className="plugin-list">
        {items.map((item) => (
          <li key={item.id} className={item.enabled ? "" : "is-off"}>
            <div className="plugin-head">
              <div>
                <b>{item.name}</b>
                <span className="muted">
                  {t("plugins.version")} {item.version} · {item.type === "transform" ? t("plugins.wasm") : t("plugins.declarative")}
                  {item.author ? ` · ${item.author}` : ""}
                </span>
              </div>
              <label className="switch">
                <input type="checkbox" checked={item.enabled} onChange={() => void toggle(item)} disabled={busy === item.id} />
                <span>{item.enabled ? t("plugins.enabled") : t("plugins.disabled")}</span>
              </label>
            </div>
            <p>{item.description}</p>
            {item.permissions?.length ? (
              <p className="muted">
                {t("plugins.permissions")}: {item.permissions.join(", ")}
              </p>
            ) : null}
            {item.errors?.length ? <p className="settings-error">{item.errors.join(" ")}</p> : null}
            <div className="plugin-actions">
              <button className="btn ghost small" type="button" disabled={!item.runnable || !item.enabled || busy === item.id} onClick={() => void run(item)}>
                {busy === item.id ? t("common.loading") : t("plugins.run")}
              </button>
              {["findings-csv", "normalize-text"].includes(item.id) ? (
                <span className="muted">{t("plugins.builtin")}</span>
              ) : (
                <button className="link" type="button" onClick={() => void remove(item)} disabled={busy === item.id}>
                  {t("plugins.remove")}
                </button>
              )}
            </div>
            {item.type === "transform" ? (
              <div className="plugin-demo">
                <label>
                  Текст для проверки
                  <textarea value={text} onChange={(event) => setText(event.target.value)} rows={4} />
                </label>
                {result ? <pre className="plugin-output">{result}</pre> : null}
              </div>
            ) : null}
          </li>
        ))}
      </ul>
      {!items.length ? <p className="settings-note">{t("plugins.none")}</p> : null}
      {notice ? <p className="settings-ok" role="status">{notice}</p> : null}
      {error ? <p className="settings-error" role="alert">{error}</p> : null}
    </section>
  );
}
