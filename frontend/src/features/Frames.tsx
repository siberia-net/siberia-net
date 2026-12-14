import { formatDate } from "../lib/format";
import type { Project } from "../lib/api";
import { Icon } from "./shared";

const MODE_LABEL: Record<string, string> = {
  vegetation: "Растительность",
  fire: "Дым и огонь",
  objects: "Служебный режим",
};

export function SeriesFrames({
  project,
  compact = false,
  maxPerSeries,
  onOpenAnalysis,
}: {
  project: Project;
  compact?: boolean;
  maxPerSeries?: number;
  onOpenAnalysis: (analysisId: string) => void;
}) {
  if (!project.series.length) {
    return <p className="k2-empty-inline">В проекте пока нет съёмок.</p>;
  }
  return (
    <div className={`k2-series-list${compact ? " is-compact" : ""}`}>
      {project.series.map((series) => {
        const items = series.items || [];
        const visible = maxPerSeries ? items.slice(0, maxPerSeries) : items;
        return (
          <section key={series.id} className="k2-series">
            <header className="k2-series-head">
              <div>
                <b>{series.name}</b>
                <span>
                  {series.captured_at ? formatDate(series.captured_at) : formatDate(series.created_at)}
                  {series.location ? ` · ${series.location}` : ""}
                  {series.mode ? ` · ${MODE_LABEL[series.mode] || series.mode}` : ""}
                </span>
              </div>
              <span className="k2-series-count">
                {series.ready}/{series.photos} готово
                {series.waiting ? ` · ${series.waiting} в работе` : ""}
                {series.errors ? ` · ${series.errors} с ошибкой` : ""}
              </span>
            </header>
            {visible.length === 0 ? (
              <p className="k2-empty-inline">Файлы ещё не добавлены.</p>
            ) : (
              <div className="k2-frame-grid">
                {visible.map((item) => {
                  const summary = item.summary;
                  const findings = summary?.findings ?? 0;
                  const reviewed = Object.keys(item.reviews || {}).length;
                  if (item.status === "ready" && item.analysis_id) {
                    return (
                      <button
                        key={item.id}
                        type="button"
                        className="k2-frame"
                        onClick={() => onOpenAnalysis(item.analysis_id!)}
                        title={`Открыть анализ · ${item.source_name}`}
                      >
                        <span className="k2-frame-media">
                          {summary?.thumb_url || summary?.image_url ? (
                            <img src={summary.thumb_url || summary.image_url} alt="" loading="lazy" />
                          ) : (
                            <span className="k2-frame-placeholder"><Icon name="surveys" size={18} /></span>
                          )}
                        </span>
                        <span className="k2-frame-meta">
                          <b>{item.source_name}</b>
                          <small>
                            {findings > 0 ? `${findings} находок · проверено ${reviewed}` : "Находок нет"}
                          </small>
                        </span>
                      </button>
                    );
                  }
                  return (
                    <div key={item.id} className={`k2-frame is-${item.status}`}>
                      <span className="k2-frame-media">
                        <span className="k2-frame-placeholder">
                          {item.status === "error" ? <Icon name="alert" size={18} /> : <Icon name="clock" size={18} />}
                        </span>
                      </span>
                      <span className="k2-frame-meta">
                        <b>{item.source_name}</b>
                        <small>
                          {item.status === "error"
                            ? item.error || "Ошибка обработки"
                            : item.status === "processing"
                              ? "Обрабатывается…"
                              : "В очереди"}
                        </small>
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
            {maxPerSeries && items.length > maxPerSeries ? (
              <p className="k2-fine">Показаны первые {maxPerSeries} из {items.length} кадров.</p>
            ) : null}
          </section>
        );
      })}
    </div>
  );
}
