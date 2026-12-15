import { useEffect, useState } from "react";
import { getDemoStatus } from "../lib/demoApi";
import { friendlyError, formatDate, formatRub, pluralRu } from "../lib/format";
import {
  EmptyState,
  EvidenceBadge,
  Icon,
  LoadingBlock,
  Notice,
  PageHeader,
  PriorityBadge,
  type GoFn,
} from "./shared";
import { HBarChart } from "../charts/core";
import { getFarmEconomics, getOverview, type FarmEconomics, type OverviewData } from "./workApi";

export function Overview({ go }: { go: GoFn }) {
  const [data, setData] = useState<OverviewData | null>(null);
  const [error, setError] = useState("");
  const [demoVisible, setDemoVisible] = useState(true);
  const [farm, setFarm] = useState<FarmEconomics | null>(null);

  const load = () => {
    setError("");
    getOverview()
      .then(setData)
      .catch((exc) => setError(friendlyError(exc)));
  };

  useEffect(() => {
    load();
    getFarmEconomics()
      .then(setFarm)
      .catch(() => undefined);
    const loadDemoVisibility = () => {
      getDemoStatus().then((state) => setDemoVisible(Boolean(state.visible))).catch(() => undefined);
    };
    loadDemoVisibility();
    window.addEventListener("kardon:demo-visibility", loadDemoVisibility);
    return () => window.removeEventListener("kardon:demo-visibility", loadDemoVisibility);
  }, []);

  if (error) {
    return (
      <div className="k2-view">
        <PageHeader title="Обзор" description="Сводка по хозяйству, полям и работе специалистов." />
        <Notice tone="error" action={<button type="button" className="k2-btn is-small" onClick={load}>Повторить</button>}>
          {error}
        </Notice>
      </div>
    );
  }
  if (!data) {
    return (
      <div className="k2-view">
        <PageHeader title="Обзор" description="Сводка по хозяйству, полям и работе специалистов." />
        <LoadingBlock label="Собираем сводку…" />
      </div>
    );
  }

  const { counts, organization, fields, demo, attention, recent_observations: observations, recent_reports: reports, tasks } = data;
  const hasWork = counts.real_fields > 0 || counts.observations > 0 || counts.projects - counts.demo_projects > 0;
  const pendingWord = pluralRu(counts.pending_review, "наблюдение", "наблюдения", "наблюдений");

  return (
    <div className="k2-view">
      <PageHeader
        meta={organization.name || "Рабочее пространство"}
        title={hasWork ? "Обзор хозяйства" : demo.length ? "Демонстрационный профиль KARDON" : "Начните с первого поля"}
        description={
          hasWork
            ? `${counts.real_fields || counts.fields} ${pluralRu(counts.real_fields || counts.fields, "поле", "поля", "полей")} · ${counts.area_ha} га · ${counts.pending_review} ${pendingWord} ${counts.pending_review === 1 ? "ждёт" : "ждут"} решения`
            : demo.length
              ? "Учебные данные уже готовы: поле, наблюдения, съёмки, экономика, BioLab и отчёты. Они явно помечены как демонстрационные и не смешиваются с вашими реальными полями."
              : "KARDON помогает агроному пройти путь от снимка до подтверждённого наблюдения и понятного отчёта — без облака и ручной настройки серверов."
        }
        actions={
          <>
            {demoVisible ? (
              <button type="button" className="k2-btn" onClick={() => go("demos")}>
                <Icon name="demos" size={16} /> Демонстрации
              </button>
            ) : null}
            <button type="button" className="k2-btn is-primary" onClick={() => go("surveys", { import: "1" })}>
              <Icon name="upload" size={16} /> Загрузить съёмку
            </button>
            <button type="button" className="k2-btn" onClick={() => go("fields", { new: "1" })}>
              <Icon name="plus" size={16} /> Новое поле
            </button>
          </>
        }
      />

      {!hasWork ? (
        <>
        {demo.length ? (
          <section className="k2-block k2-demo-hero" aria-labelledby="demo-hero-title">
            <div className="k2-block-head">
              <div>
                <h2 id="demo-hero-title">Демонстрационный профиль готов к просмотру</h2>
                <p>
                  В профиле уже есть демонстрационное поле, наблюдения, съёмки, экономика, BioLab и отчёты. Это учебные данные KARDON, а не
                  результаты хозяйства; они явно помечены и не смешиваются с вашими полями.
                </p>
              </div>
            </div>
            <div className="k2-link-row">
              {demo.slice(0, 3).map((card) => (
                <button
                  key={card.id}
                  type="button"
                  className="k2-btn is-primary is-small"
                  onClick={() => go("fields", card.field_id ? { field: card.field_id } : { project: card.project_id })}
                >
                  Открыть: {card.name}
                </button>
              ))}
              <button type="button" className="k2-btn is-ghost is-small" onClick={() => go("biolab")}>
                Демо-BioLab
              </button>
              <button type="button" className="k2-btn is-ghost is-small" onClick={() => go("reports")}>
                Отчёты
              </button>
            </div>
          </section>
        ) : null}
        <section className="k2-first-steps" aria-labelledby="first-steps-title">
          <h2 id="first-steps-title">Три шага до первого результата</h2>
          <ol>
            <li>
              <span>1</span>
              <div>
                <b>Создайте поле</b>
                <p>Укажите культуру, сезон и площадь — поле станет центром наблюдений, задач и отчётов.</p>
                <button type="button" className="k2-link" onClick={() => go("fields", { new: "1" })}>Создать поле</button>
              </div>
            </li>
            <li>
              <span>2</span>
              <div>
                <b>Загрузите снимки или диагностируйте лист</b>
                <p>KARDON проверит файлы, сохранит SHA-256 и покажет результат модели с пометкой «требует проверки».</p>
                <button type="button" className="k2-link" onClick={() => go("surveys", { import: "1" })}>Загрузить съёмку</button>
                <button type="button" className="k2-link" onClick={() => go("analysis")}>Проверить лист</button>
              </div>
            </li>
            <li>
              <span>3</span>
              <div>
                <b>Подтвердите наблюдение и соберите отчёт</b>
                <p>Подтверждённые результаты отделяются от предположений модели и попадают в PDF/CSV.</p>
                <button type="button" className="k2-link" onClick={() => go("reports")}>К отчётам</button>
              </div>
            </li>
          </ol>
          {demoVisible ? (
            <div className="k2-first-demo">
              <div>
                <b>Хотите сначала посмотреть на примере?</b>
                <p>Готовые демонстрации KARDON: растения, пожарный анализ, 3D, BioLab, экономика, OCR и отчёты — данные изолированы и помечены как учебные.</p>
              </div>
              <button type="button" className="k2-btn is-ghost is-small" onClick={() => go("demos")}>
                Посмотреть возможности KARDON
              </button>
            </div>
          ) : null}
        </section>
        </>
      ) : (
        <>
          {counts.pending_review === 0 && counts.observations === 0 && counts.real_fields > 0 ? (
            <Notice tone="info" action={<button type="button" className="k2-btn is-small" onClick={() => go("analysis")}>Проверить лист</button>}>
              Поля созданы, но наблюдений пока нет. Загрузите снимок листа или съёмку, чтобы получить первые результаты.
            </Notice>
          ) : null}

          <div className="k2-overview-grid">
            <section className="k2-block k2-attention" aria-labelledby="attention-title">
              <div className="k2-block-head">
                <div>
                  <h2 id="attention-title">Требует внимания</h2>
                  <p>
                    {counts.pending_review > 0
                      ? `Высокий приоритет: ${data.queue_counts.high} · средний: ${data.queue_counts.medium} · низкий: ${data.queue_counts.low}`
                      : "Очередь проверки пуста — все сохранённые наблюдения обработаны."}
                  </p>
                </div>
                {counts.pending_review > 0 ? (
                  <button type="button" className="k2-link" onClick={() => go("tasks")}>Вся очередь ({counts.pending_review})</button>
                ) : null}
              </div>
              {attention.length === 0 ? (
                <EmptyState
                  icon="check"
                  title="Сейчас ничего не ждёт решения"
                  text="Когда появятся непроверенные наблюдения или находки, они попадут сюда с объяснением приоритета."
                />
              ) : (
                <ul className="k2-attention-list">
                  {attention.map((item) => (
                    <li key={item.id}>
                      <button type="button" onClick={() => go("tasks", { item: item.id })}>
                        {item.image_url ? <img src={item.image_url} alt="" loading="lazy" /> : <span className="k2-thumb-fallback"><Icon name="leaf" size={18} /></span>}
                        <span className="k2-attention-copy">
                          <span className="k2-row-top">
                            <PriorityBadge priority={item.priority} />
                            <EvidenceBadge evidence={item.evidence} />
                            {item.is_demo ? <em className="k2-tag is-demo">Демо</em> : null}
                          </span>
                          <b>{item.title}</b>
                          <small>{item.subtitle} · {item.age_days} дн.</small>
                        </span>
                        <Icon name="forward" size={16} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="k2-block k2-fields-overview" aria-labelledby="fields-overview-title">
              <div className="k2-block-head">
                <div>
                  <h2 id="fields-overview-title">Поля</h2>
                  <p>Состояние по подтверждённым результатам и ожидающим проверки наблюдениям.</p>
                </div>
                <button type="button" className="k2-link" onClick={() => go("fields")}>Все поля</button>
              </div>
              {fields.length === 0 ? (
                <EmptyState
                  icon="fields"
                  title="Полей с паспортом пока нет"
                  text="Создайте поле или откройте проект съёмки, чтобы начать вести историю."
                  action={<button type="button" className="k2-btn is-small" onClick={() => go("fields", { new: "1" })}>Создать поле</button>}
                />
              ) : (
                <div className="k2-table-wrap">
                  <table className="k2-table">
                    <thead>
                      <tr>
                        <th>Поле</th>
                        <th>Культура</th>
                        <th className="is-num">Площадь</th>
                        <th className="is-num">Ждут проверки</th>
                        <th>Последнее состояние</th>
                      </tr>
                    </thead>
                    <tbody>
                      {fields.slice(0, 8).map((field) => (
                        <tr key={field.id}>
                          <td>
                            <button
                              type="button"
                              className="k2-link is-strong"
                              onClick={() => go("fields", field.field_id ? { field: field.field_id } : { project: field.project_id })}
                            >
                              {field.name}
                            </button>
                            {field.is_demo ? <em className="k2-tag is-demo">Демо</em> : null}
                          </td>
                          <td>{field.crop || "—"} <span className="k2-muted">{field.season}</span></td>
                          <td className="is-num">{field.area_ha != null ? `${field.area_ha} га` : "—"}</td>
                          <td className="is-num">{field.pending_review}</td>
                          <td>
                            {field.latest_observation ? (
                              <span className="k2-inline-evidence">
                                <EvidenceBadge evidence={field.latest_observation.evidence} />
                                <span>{field.latest_observation.disease}</span>
                              </span>
                            ) : (
                              <span className="k2-muted">Наблюдений нет</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>

          <section className="k2-block" aria-labelledby="overview-analytics-title">
            <div className="k2-block-head">
              <div>
                <h2 id="overview-analytics-title">Состояние работы</h2>
                <p>Подтверждённые наблюдения, очередь проверки и экономика при текущих допущениях — без лишних цифр.</p>
              </div>
              <button type="button" className="k2-link" onClick={() => go("tasks")}>Очередь проверки</button>
            </div>
            <div className="kc-chart-grid">
              <HBarChart
                title="Наблюдения растений"
                subtitle="Подтверждено специалистом и ожидает проверки"
                rows={[
                  { id: "confirmed", label: "Подтверждено", value: counts.confirmed, color: "chlorophyll" },
                  { id: "pending", label: "Ждёт проверки", value: counts.pending_review, color: "pollen" },
                ]}
                formatValue={(value) => String(Math.round(value))}
                unit="Записей"
                name="kardon-overview-observations"
                animateKey={`${counts.confirmed}-${counts.pending_review}`}
                footnote="Подтверждённые и исправленные записи отделены от предположений модели; очередь проверки включает кадры и наблюдения."
              />
              {counts.pending_review > 0 ? (
                <HBarChart
                  title="Очередь по приоритету"
                  subtitle="Что требует внимания в первую очередь"
                  rows={[
                    { id: "high", label: "Высокий", value: data.queue_counts.high, color: "clay" },
                    { id: "medium", label: "Средний", value: data.queue_counts.medium, color: "pollen" },
                    { id: "low", label: "Низкий", value: data.queue_counts.low, color: "steel" },
                  ]}
                  formatValue={(value) => String(Math.round(value))}
                  unit="Элементов"
                  name="kardon-overview-queue"
                  animateKey={counts.pending_review}
                  footnote="Приоритет объясняется факторами в очереди проверки: давность, уверенность модели, качество кадра и задачи."
                />
              ) : (
                <div className="k2-empty-inline">Очередь проверки пуста — все сохранённые наблюдения обработаны. Новые непроверенные результаты появятся здесь.</div>
              )}
            </div>
            {farm && farm.fields.length > 0 ? (
              <div className="k2-econ-overview">
                <div className="k2-block-head">
                  <div>
                    <h2>Экономика при текущих допущениях</h2>
                    <p>Расчёт по редактируемым допущениям, не бухгалтерский факт и не гарантия окупаемости.</p>
                  </div>
                  {farm.fields[0] ? (
                    <button
                      type="button"
                      className="k2-link"
                      onClick={() => go("fields", { field: farm.fields[0].field.field_id })}
                    >
                      Открыть экономику поля
                    </button>
                  ) : null}
                </div>
                <dl className="k2-facts is-four">
                  <div><dt>Площадь полей</dt><dd>{farm.totals.area_ha} га</dd></div>
                  <div><dt>Расчётная стоимость обследований</dt><dd>{formatRub(farm.totals.survey_cost_rub)}</dd></div>
                  <div><dt>Стоимость на гектар</dt><dd>{farm.totals.cost_per_ha_rub != null ? formatRub(farm.totals.cost_per_ha_rub) : "—"}</dd></div>
                  <div><dt>Экономия времени</dt><dd>{farm.totals.saved_hours} ч · {formatRub(farm.totals.saved_rub)}</dd></div>
                </dl>
              </div>
            ) : null}
          </section>

          <div className="k2-overview-grid is-even">
            <section className="k2-block" aria-labelledby="recent-obs-title">
              <div className="k2-block-head">
                <div>
                  <h2 id="recent-obs-title">Последние наблюдения</h2>
                  <p>Предположения модели и подтверждённые результаты различимы сразу.</p>
                </div>
              </div>
              {observations.length === 0 ? (
                <EmptyState title="Наблюдений пока нет" text="Загрузите фото листа в разделе «Анализ» или съёмку в «Съёмках»." />
              ) : (
                <ul className="k2-feed">
                  {observations.slice(0, 6).map((item) => (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => go("fields", item.field_id ? { field: item.field_id } : {})}
                      >
                        <span className="k2-feed-main">
                          <b>{item.disease}</b>
                          <small>{item.crop} · {item.field_name} · {formatDate(item.created_at, true)}</small>
                        </span>
                        <EvidenceBadge evidence={item.evidence} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="k2-block" aria-labelledby="recent-work-title">
              <div className="k2-block-head">
                <div>
                  <h2 id="recent-work-title">Последняя работа</h2>
                  <p>Отчёты и открытые поручения.</p>
                </div>
                <button type="button" className="k2-link" onClick={() => go("reports")}>Отчёты</button>
              </div>
              {reports.length === 0 && tasks.length === 0 ? (
                <EmptyState title="Работа только начинается" text="Сформированные отчёты и задачи появятся здесь." />
              ) : (
                <>
                  {reports.length ? (
                    <ul className="k2-feed">
                      {reports.slice(0, 4).map((report) => (
                        <li key={report.report_id}>
                          <a href={report.pdf_url} target="_blank" rel="noreferrer">
                            <span className="k2-feed-main">
                              <b>{report.title}</b>
                              <small>{formatDate(report.generated_at, true)} · {report.frames} кадров · {report.findings} находок</small>
                            </span>
                            <Icon name="download" size={16} />
                          </a>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                  {tasks.length ? (
                    <div className="k2-open-tasks">
                      <span className="k2-label">Открытые задачи · {counts.tasks_open}</span>
                      <ul>
                        {tasks.slice(0, 3).map((task) => (
                          <li key={task.id}>
                            <button type="button" className="k2-link" onClick={() => go("tasks", { tab: "tasks" })}>{task.title}</button>
                            <small>{formatDate(task.created_at)}</small>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                </>
              )}
            </section>
          </div>
        </>
      )}

      {demo.length && hasWork ? (
        <section className="k2-demo-strip" aria-labelledby="demo-title">
          <div>
            <h2 id="demo-title">Демонстрационные материалы</h2>
            <p>Это примеры KARDON, а не данные вашего хозяйства. Они не учитываются в сводке реальных полей.</p>
          </div>
          <div className="k2-demo-links">
            {demo.slice(0, 3).map((card) => (
              <button
                key={card.id}
                type="button"
                className="k2-btn is-ghost is-small"
                onClick={() => go("fields", card.field_id ? { field: card.field_id } : { project: card.project_id })}
              >
                {card.name}
              </button>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
