import { useState } from "react";
import {
  compareReportsVisual,
  type ReportHistoryItem,
  type VisualDiff,
} from "../lib/api";
import { shortDate } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { CompareSlider } from "./CompareSlider";

type Props = { reports: ReportHistoryItem[] };

export function ReportsVisualDiff({ reports }: Props) {
  const { t, lang } = useI18n();
  const [left, setLeft] = useState("");
  const [right, setRight] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [diff, setDiff] = useState<VisualDiff | null>(null);
  const [page, setPage] = useState(1);
  const [overlay, setOverlay] = useState(false);

  const run = async () => {
    if (!left || !right || left === right) return;
    setBusy(true);
    setError("");
    try {
      const result = await compareReportsVisual(left, right);
      setDiff(result);
      const first = result.pages.find((item) => item.changed) || result.pages[0];
      setPage(first?.page || 1);
    } catch (exc) {
      setError(String(exc));
    } finally {
      setBusy(false);
    }
  };

  const current = diff?.pages.find((item) => item.page === page);

  return (
    <div className="visual-diff">
      <div className="visual-diff-pick">
        <label>
          Версия A
          <select value={left} onChange={(event) => setLeft(event.target.value)}>
            <option value="">Выберите отчёт</option>
            {reports.map((item) => (
              <option key={item.report_id} value={item.report_id}>
                {shortDate(item.generated_at, lang)} · {item.title}
              </option>
            ))}
          </select>
        </label>
        <label>
          Версия B
          <select value={right} onChange={(event) => setRight(event.target.value)}>
            <option value="">Выберите отчёт</option>
            {reports.map((item) => (
              <option key={item.report_id} value={item.report_id}>
                {shortDate(item.generated_at, lang)} · {item.title}
              </option>
            ))}
          </select>
        </label>
        <button
          className="btn"
          type="button"
          disabled={!left || !right || left === right || busy}
          onClick={() => void run()}
        >
          {busy ? t("common.loading") : t("reports.visual")}
        </button>
      </div>

      {error ? <p className="settings-error" role="alert">{error}</p> : null}

      {diff ? (
        <div className="visual-diff-body">
          <aside className="visual-diff-pages" aria-label="Страницы">
            <p className="muted">
              {diff.changed_pages} из {diff.pages.length} изменены
            </p>
            <ol>
              {diff.pages.map((item) => (
                <li key={item.page}>
                  <button
                    className={item.page === page ? "is-active" : ""}
                    type="button"
                    onClick={() => setPage(item.page)}
                  >
                    <span>{item.page}</span>
                    <b>{item.changed ? `${Math.round(item.changed_ratio * 1000) / 10}%` : "—"}</b>
                    {item.added_page ? <em>добавлена</em> : null}
                    {item.removed_page ? <em>удалена</em> : null}
                  </button>
                </li>
              ))}
            </ol>
          </aside>
          <div className="visual-diff-stage">
            {current ? (
              <>
                <div className="visual-diff-tools">
                  <span className="muted">Страница {current.page}</span>
                  <button className="chip" type="button" onClick={() => setOverlay(false)} aria-pressed={!overlay}>
                    Рядом
                  </button>
                  <button className="chip" type="button" onClick={() => setOverlay(true)} aria-pressed={overlay}>
                    Различия
                  </button>
                  <a className="chip" href={current.left_url} target="_blank" rel="noreferrer">A</a>
                  <a className="chip" href={current.right_url} target="_blank" rel="noreferrer">B</a>
                </div>
                {overlay ? (
                  <img className="visual-diff-image" src={current.diff_url} alt={`Различия на странице ${current.page}`} loading="lazy" decoding="async" />
                ) : (
                  <CompareSlider
                    before={current.left_url}
                    after={current.right_url}
                    altBefore="Отчёт A"
                    altAfter="Отчёт B"
                    beforeLabel="A"
                    afterLabel="B"
                  />
                )}
                {current.text_added || current.text_removed ? (
                  <div className="visual-diff-text">
                    {current.text_removed ? <p><b>Удалено:</b> {current.text_removed}</p> : null}
                    {current.text_added ? <p><b>Добавлено:</b> {current.text_added}</p> : null}
                  </div>
                ) : null}
              </>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
