import { lazy, Suspense, useEffect, useState } from "react";
import type { Diagnostics, Project, ReportHistoryItem } from "../lib/api";
import { ContourBand } from "./ContourBand";

const LivingField = lazy(() =>
  import("./LivingField").then((module) => ({ default: module.LivingField })),
);
import { shortDate } from "../lib/format";
import { useI18n } from "../lib/i18n";

type Props = {
  projects: Project[];
  recent: string[];
  reports: ReportHistoryItem[];
  diagnostics: Diagnostics | null;
  onOpenProject: (id: string) => void;
  onReviewProject: (id: string) => void;
  onNewProject: () => void;
  onDemo: () => void;
  onReports: () => void;
};

export function HomeDashboard({
  projects,
  recent,
  reports,
  diagnostics,
  onOpenProject,
  onReviewProject,
  onNewProject,
  onDemo,
  onReports,
}: Props) {
  const { t, lang } = useI18n();
  const [live, setLive] = useState(false);
  useEffect(() => {
    setLive(window.matchMedia("(min-width: 960px) and (prefers-reduced-motion: no-preference)").matches);
  }, []);
  const ordered = [...projects].sort((left, right) => {
    const a = recent.indexOf(left.id);
    const b = recent.indexOf(right.id);
    return (a === -1 ? 999 : a) - (b === -1 ? 999 : b);
  });
  const active = ordered.find((item) => (item.stats.pending_review || 0) > 0) || ordered[0];
  const primary = active && (active.stats.pending_review || 0) > 0;

  return (
    <div className="home">
      <header className="home-hero instrument-rise">
        <ContourBand tone="pollen" className="home-hero-band" seed={19} />
        {live && (
          <Suspense fallback={null}>
            <LivingField compact forcedTier="low" />
          </Suspense>
        )}
        <div>
          <p className="eyebrow">KARDON · {t("app.offline")}</p>
          <h1>{t("home.title")}</h1>
          <p className="home-sub">{t("home.subtitle")}</p>
        </div>
        <div className="home-hero-side">
          <div className="home-status">
            <span className="status-dot is-ok" aria-hidden="true" />
            <span>{t("home.status")}</span>
          </div>
          <dl className="home-hero-stats" aria-label="Сводка по пространству">
            <div>
              <dt>Проектов</dt>
              <dd>{projects.length}</dd>
            </div>
            <div>
              <dt>Отчётов</dt>
              <dd>{reports.length}</dd>
            </div>
            <div>
              <dt>Кадров</dt>
              <dd>{projects.reduce((sum, item) => sum + (item.stats.photos || 0), 0)}</dd>
            </div>
            <div>
              <dt>Ждут проверки</dt>
              <dd>{projects.reduce((sum, item) => sum + (item.stats.pending_review || 0), 0)}</dd>
            </div>
          </dl>
        </div>
      </header>

      <section className="home-primary" aria-label={t("home.continue")}>
        {active ? (
          <>
            <div className="home-primary-copy">
              <span className="eyebrow">{primary ? t("home.continue") : t("home.recent")}</span>
              <h2>{active.name}</h2>
              <p>{primary ? t("home.continueHint") : active.description || t("home.startHint")}</p>
              <div className="home-primary-meta">
                <span>{active.stats.photos} фото</span>
                <span>{active.stats.findings} находок</span>
                <span>{active.stats.pending_review} ждут проверки</span>
              </div>
            </div>
            <div className="home-primary-actions">
              {primary ? (
                <button className="btn" onClick={() => onReviewProject(active.id)}>
                  {t("home.review")}
                </button>
              ) : (
                <button className="btn" onClick={() => onOpenProject(active.id)}>
                  {t("common.open")}
                </button>
              )}
              <button className="btn ghost" onClick={() => onOpenProject(active.id)}>
                {t("nav.materials")}
              </button>
            </div>
          </>
        ) : (
          <>
            <div className="home-primary-copy">
              <span className="eyebrow">{t("home.quick")}</span>
              <h2>{t("home.start")}</h2>
              <p>{t("home.startHint")}</p>
            </div>
            <div className="home-primary-actions">
              <button className="btn" onClick={onNewProject}>{t("home.newProject")}</button>
              <button className="btn ghost" onClick={onDemo}>{t("home.demo")}</button>
            </div>
          </>
        )}
      </section>

      <div className="home-grid">
        <section className="home-block" aria-labelledby="home-recent">
          <div className="home-block-head">
            <h2 id="home-recent">{t("home.recent")}</h2>
            <button className="link" onClick={onNewProject}>{t("home.newProject")}</button>
          </div>
          {ordered.length ? (
            <ul className="home-projects">
              {ordered.slice(0, 4).map((project) => {
                const done = project.stats.ready || 0;
                const total = project.stats.photos || 0;
                return (
                  <li key={project.id}>
                    <button onClick={() => onOpenProject(project.id)}>
                      <span className="project-avatar" aria-hidden="true">{project.name.slice(0, 1).toUpperCase()}</span>
                      <span className="project-copy">
                        <b>{project.name}</b>
                        <span>
                          {shortDate(project.created_at, lang)} · {total} фото · {project.stats.findings} находок
                        </span>
                      </span>
                      <span className="project-progress" aria-hidden="true">
                        <span style={{ transform: `scaleX(${total ? Math.min(1, done / total) : 0})` }} />
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="home-empty">{t("home.noProjects")}</p>
          )}
        </section>

        <section className="home-block" aria-labelledby="home-reports">
          <div className="home-block-head">
            <h2 id="home-reports">{t("home.reports")}</h2>
            <button className="link" onClick={onReports}>{t("home.allReports")}</button>
          </div>
          {reports.length ? (
            <ul className="home-reports">
              {reports.slice(0, 4).map((report) => (
                <li key={report.report_id}>
                  <a href={report.pdf_url} target="_blank" rel="noreferrer">
                    <span>
                      <b>{report.title}</b>
                      <span>{shortDate(report.generated_at, lang)} · {report.frames} кадров</span>
                    </span>
                    <span className="report-arrow" aria-hidden="true">↗</span>
                  </a>
                </li>
              ))}
            </ul>
          ) : (
            <p className="home-empty">{t("home.noReports")}</p>
          )}
        </section>
      </div>

      <footer className="home-facts">
        <span>{t("home.queue")}: {diagnostics?.database.items_by_status?.pending ?? 0}</span>
        <span>{t("home.disk")}: {diagnostics?.disk.free_gb ? `${Math.round(diagnostics.disk.free_gb)} ГБ` : "—"}</span>
        <span>{t("home.lastBackup")}: {diagnostics?.backups?.[0] ? shortDate(diagnostics.backups[0].created_at, lang) : t("home.never")}</span>
      </footer>
    </div>
  );
}
