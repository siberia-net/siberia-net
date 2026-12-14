import { useEffect, useMemo, useState } from "react";
import { getProjects, type Project } from "../lib/api";
import { friendlyError, formatDate, pluralRu } from "../lib/format";
import { QueueDetail } from "./QueueDetail";
import {
  EmptyState,
  EvidenceBadge,
  Icon,
  LoadingBlock,
  Modal,
  Notice,
  PageHeader,
  PriorityBadge,
  Spinner,
  Tabs,
  type GoFn,
} from "./shared";
import {
  createTask,
  deleteTask,
  getFieldCards,
  getQueue,
  listTasks,
  updateTask,
  type FieldCard,
  type FieldTask,
  type QueueItem,
} from "./workApi";

const KIND_LABEL: Record<string, string> = {
  review: "Проверка",
  survey: "Обследование",
  treatment: "Обработка",
  other: "Другое",
};

const PRIORITY_LABEL: Record<number, string> = { 1: "Низкий", 2: "Средний", 3: "Высокий" };

export function Tasks({
  go,
  initialItemId,
  projectId,
  initialFieldId,
  initialTab,
}: {
  go: GoFn;
  initialItemId?: string;
  projectId?: string;
  initialFieldId?: string;
  initialTab?: string;
}) {
  const [tab, setTab] = useState(initialTab === "tasks" ? "tasks" : "queue");
  const [queue, setQueue] = useState<QueueItem[] | null>(null);
  const [queueTotal, setQueueTotal] = useState(0);
  const [queueCounts, setQueueCounts] = useState({ high: 0, medium: 0, low: 0 });
  const [fields, setFields] = useState<FieldCard[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<FieldTask[] | null>(null);
  const [selectedId, setSelectedId] = useState<string>(initialItemId || "");
  const [filterField, setFilterField] = useState(initialFieldId || "");
  const [filterKind, setFilterKind] = useState("all");
  const [filterProject, setFilterProject] = useState(projectId || "");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [taskModal, setTaskModal] = useState(false);
  const [taskBusy, setTaskBusy] = useState("");
  const [newTask, setNewTask] = useState({ title: "", description: "", field_id: initialFieldId || "", kind: "review", priority: 2 });
  const [taskError, setTaskError] = useState("");

  const applyQueue = (data: Awaited<ReturnType<typeof getQueue>>, preferred?: string) => {
    let items = data.items;
    if (filterProject) items = items.filter((item) => item.project_id === filterProject);
    setQueue(items);
    setQueueTotal(filterProject ? items.length : data.total);
    setQueueCounts({
      high: items.filter((item) => item.priority.tier === "high").length,
      medium: items.filter((item) => item.priority.tier === "medium").length,
      low: items.filter((item) => item.priority.tier === "low").length,
    });
    setSelectedId((current) => {
      const want = preferred ?? current;
      if (want && items.some((item) => item.id === want)) return want;
      return "";
    });
    return items;
  };

  const loadQueue = async (field: string, preferred?: string) => {
    applyQueue(await getQueue(150, field || undefined), preferred);
  };

  const loadTasks = async () => {
    const data = await listTasks();
    let items = data.items;
    if (filterProject) items = items.filter((task) => task.project_id === filterProject);
    setTasks(items);
  };

  useEffect(() => {
    setError("");
    Promise.all([
      getFieldCards().catch(() => ({ items: [] as FieldCard[] })),
      getProjects().catch(() => ({ items: [] as Project[] })),
    ]).then(([fieldData, projectData]) => {
      setFields(fieldData.items.filter((card) => card.kind === "field" && !card.is_demo));
      setProjects(projectData.items);
    });
  }, []);

  useEffect(() => {
    setNotice("");
    loadQueue(filterField, initialItemId || undefined).catch((exc) => setError(friendlyError(exc)));
    loadTasks().catch((exc) => setError(friendlyError(exc)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filterField, filterProject]);

  useEffect(() => {
    if (initialItemId) {
      setSelectedId(initialItemId);
      setTab("queue");
    }
  }, [initialItemId]);

  useEffect(() => {
    if (initialTab) setTab(initialTab === "tasks" ? "tasks" : "queue");
  }, [initialTab]);

  const visibleQueue = useMemo(
    () => (queue || []).filter((item) => filterKind === "all" || item.kind === filterKind),
    [queue, filterKind],
  );
  const selected = visibleQueue.find((item) => item.id === selectedId) || null;
  const filteredProject = projects.find((project) => project.id === filterProject);
  const openTasks = (tasks || []).filter((task) => task.status === "open");
  const doneTasks = (tasks || []).filter((task) => task.status === "done");

  const refreshQueue = async (preferred?: string) => {
    setNotice("");
    await loadQueue(filterField, preferred);
    await loadTasks();
  };

  const afterAction = async () => {
    const current = selectedId;
    try {
      const items = applyQueue(await getQueue(150, filterField || undefined));
      setNotice("Решение сохранено.");
      if (!items.some((item) => item.id === current)) {
        setSelectedId("");
      }
      await loadTasks();
    } catch (exc) {
      setError(friendlyError(exc));
    }
  };

  const createNewTask = async () => {
    setTaskError("");
    if (!newTask.title.trim()) {
      setTaskError("Укажите название задачи.");
      return;
    }
    setTaskBusy("create");
    try {
      await createTask({
        title: newTask.title.trim(),
        description: newTask.description.trim(),
        kind: newTask.kind as FieldTask["kind"],
        field_id: newTask.field_id,
        project_id: filterProject || undefined,
        priority: Number(newTask.priority),
      });
      setTaskModal(false);
      setNewTask({ title: "", description: "", field_id: filterField || "", kind: "review", priority: 2 });
      setNotice("Задача создана.");
      await loadTasks();
    } catch (exc) {
      setTaskError(friendlyError(exc));
    } finally {
      setTaskBusy("");
    }
  };

  const toggleTask = async (task: FieldTask) => {
    setTaskBusy(task.id);
    try {
      await updateTask(task.id, { status: task.status === "open" ? "done" : "open" });
      await loadTasks();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setTaskBusy("");
    }
  };

  const removeTask = async (taskId: string) => {
    if (!window.confirm("Удалить задачу? Это действие нельзя отменить.")) return;
    setTaskBusy(taskId);
    try {
      await deleteTask(taskId);
      await loadTasks();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setTaskBusy("");
    }
  };

  return (
    <div className="k2-view">
      <PageHeader
        title="Задачи"
        description="Единая очередь наблюдений, требующих решения, и поручения по полям."
        actions={
          <button type="button" className="k2-btn" onClick={() => { setTaskError(""); setTaskModal(true); }}>
            <Icon name="plus" size={16} /> Новая задача
          </button>
        }
      />

      {error ? (
        <Notice tone="error" onClose={() => setError("")} action={<button type="button" className="k2-btn is-small" onClick={() => void refreshQueue(selectedId)}>Повторить</button>}>
          {error}
        </Notice>
      ) : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}

      <Tabs
        ariaLabel="Разделы задач"
        active={tab}
        onChange={setTab}
        tabs={[
          { id: "queue", label: "Очередь проверки", count: queueTotal },
          { id: "tasks", label: "Поручения", count: openTasks.length },
        ]}
      />

      {tab === "queue" ? (
        <div className="k2-tab-body">
          <p className="k2-queue-explainer">
            Приоритет складывается из понятных правил: проверка специалистом, возраст наблюдения, качество исходника, полнота данных, значимость и незавершённые действия.
            Это не вероятность и не «индекс опасности» — все факторы видны в карточке.
          </p>

          <div className="k2-queue-toolbar">
            <label className="k2-compact-field">
              <span>Поле</span>
              <select
                value={filterField}
                onChange={(event) => {
                  const next = event.target.value;
                  setFilterField(next);
                  setSelectedId("");
                }}
              >
                <option value="">Все поля</option>
                {fields.map((field) => <option key={field.field_id} value={field.field_id}>{field.name}</option>)}
              </select>
            </label>
            <label className="k2-compact-field">
              <span>Тип</span>
              <select value={filterKind} onChange={(event) => setFilterKind(event.target.value)}>
                <option value="all">Все типы</option>
                <option value="plant_observation">Наблюдения растений</option>
                <option value="frame_finding">Находки в кадрах</option>
              </select>
            </label>
            {filterProject ? (
              <div className="k2-filter-chip">
                <span>Проект: {filteredProject?.name || filterProject}</span>
                <button type="button" className="k2-link" onClick={() => { setFilterProject(""); setSelectedId(""); }}>
                  Показать все
                </button>
              </div>
            ) : null}
            <div className="k2-queue-counts">
              <span className="is-high">Высокий: {queueCounts.high}</span>
              <span className="is-medium">Средний: {queueCounts.medium}</span>
              <span className="is-low">Низкий: {queueCounts.low}</span>
            </div>
          </div>

          {!queue ? (
            <LoadingBlock label="Загружаем очередь…" />
          ) : visibleQueue.length === 0 ? (
            <EmptyState
              icon="check"
              title="Очередь проверки пуста"
              text="Непроверенные наблюдения и находки появятся здесь после диагностики листа или загрузки съёмки."
              action={
                <div className="k2-form-actions">
                  <button type="button" className="k2-btn is-primary" onClick={() => go("analysis")}>Диагностика листа</button>
                  <button type="button" className="k2-btn is-ghost" onClick={() => go("surveys", { import: "1" })}>Загрузить съёмку</button>
                </div>
              }
            />
          ) : (
            <div className={`k2-queue-layout${selected ? " has-selection" : ""}`}>
              <div className="k2-queue-list" aria-label="Очередь проверки">
                {visibleQueue.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    className={`k2-queue-row${selectedId === item.id ? " is-active" : ""}`}
                    onClick={() => setSelectedId(item.id)}
                  >
                    {item.image_url ? <img src={item.image_url} alt="" loading="lazy" /> : <span className="k2-thumb-fallback"><Icon name="leaf" size={18} /></span>}
                    <span className="k2-queue-copy">
                      <span className="k2-row-top">
                        <PriorityBadge priority={item.priority} />
                        <EvidenceBadge evidence={item.evidence} />
                        {item.is_demo ? <em className="k2-tag is-demo">Демо</em> : null}
                      </span>
                      <b>{item.title}</b>
                      <small>{item.subtitle} · {item.age_days} дн.</small>
                      <em className="k2-queue-why">
                        {item.priority.factors.slice(0, 2).map((factor) => factor.label).join(" · ")}
                      </em>
                    </span>
                    <Icon name="forward" size={15} />
                  </button>
                ))}
              </div>
              <div className="k2-queue-detail">
                {selected ? (
                  <>
                    <button type="button" className="k2-back k2-mobile-back" onClick={() => setSelectedId("")}>
                      <Icon name="back" size={16} /> К списку
                    </button>
                    <QueueDetail
                      item={selected}
                      onChanged={afterAction}
                      onClose={() => setSelectedId("")}
                      onOpenField={(id) => go("fields", { field: id })}
                      onOpenAnalysis={(id) => go("analysis", { analysis: id, project: selected.project_id || "" })}
                    />
                  </>
                ) : (
                  <div className="k2-queue-placeholder">
                    <Icon name="tasks" size={24} />
                    <b>Выберите наблюдение слева</b>
                    <p>Откроются исходный снимок, доказательный статус, факторы приоритета и действия специалиста.</p>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      ) : null}

      {tab === "tasks" ? (
        <div className="k2-tab-body">
          {filterProject ? (
            <div className="k2-filter-chip">
              <span>Проект: {filteredProject?.name || filterProject}</span>
              <button type="button" className="k2-link" onClick={() => setFilterProject("")}>Показать все</button>
            </div>
          ) : null}
          {!tasks ? (
            <LoadingBlock label="Загружаем задачи…" />
          ) : openTasks.length === 0 && doneTasks.length === 0 ? (
            <EmptyState
              icon="tasks"
              title="Задач пока нет"
              text="Создайте поручение вручную или запросите дополнительное обследование из очереди проверки."
              action={<button type="button" className="k2-btn is-primary" onClick={() => setTaskModal(true)}>Новая задача</button>}
            />
          ) : (
            <>
              <section className="k2-block">
                <div className="k2-block-head">
                  <div>
                    <h2>Открытые задачи</h2>
                    <p>{openTasks.length} {pluralRu(openTasks.length, "задача", "задачи", "задач")} {openTasks.length === 1 ? "ждёт" : "ждут"} выполнения.</p>
                  </div>
                </div>
                {openTasks.length === 0 ? (
                  <p className="k2-empty-inline">Открытых задач нет.</p>
                ) : (
                  <ul className="k2-task-list">
                    {openTasks.map((task) => (
                      <li key={task.id}>
                        <button
                          type="button"
                          className="k2-check"
                          aria-label="Отметить выполненной"
                          disabled={taskBusy === task.id}
                          onClick={() => void toggleTask(task)}
                        >
                          <Icon name="check" size={14} />
                        </button>
                        <div className="k2-task-copy">
                          <b>{task.title}</b>
                          {task.description ? <p>{task.description}</p> : null}
                          <small>
                            {KIND_LABEL[task.kind] || task.kind}
                            {task.field_id ? ` · ${fields.find((field) => field.field_id === task.field_id)?.name || task.field_id}` : ""}
                            {` · приоритет: ${PRIORITY_LABEL[task.priority] || task.priority}`}
                            {` · ${formatDate(task.created_at)}`}
                          </small>
                        </div>
                        {task.field_id ? (
                          <button type="button" className="k2-btn is-ghost is-small" onClick={() => go("fields", { field: task.field_id })}>
                            Поле
                          </button>
                        ) : null}
                        <button type="button" className="k2-icon-btn" aria-label="Удалить задачу" disabled={taskBusy === task.id} onClick={() => void removeTask(task.id)}>
                          <Icon name="close" size={15} />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
              {doneTasks.length ? (
                <details className="k2-disclosure">
                  <summary>Выполненные задачи ({doneTasks.length})</summary>
                  <div className="k2-disclosure-body">
                    <ul className="k2-task-list is-done">
                      {doneTasks.map((task) => (
                        <li key={task.id}>
                          <button type="button" className="k2-check is-done" aria-label="Вернуть в работу" disabled={taskBusy === task.id} onClick={() => void toggleTask(task)}>
                            <Icon name="check" size={14} />
                          </button>
                          <div className="k2-task-copy">
                            <b>{task.title}</b>
                            <small>
                              {KIND_LABEL[task.kind] || task.kind} · выполнено {task.completed_at ? formatDate(task.completed_at, true) : "—"}
                              {task.field_id ? ` · ${fields.find((field) => field.field_id === task.field_id)?.name || task.field_id}` : ""}
                            </small>
                          </div>
                          <button type="button" className="k2-icon-btn" aria-label="Удалить задачу" disabled={taskBusy === task.id} onClick={() => void removeTask(task.id)}>
                            <Icon name="close" size={15} />
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                </details>
              ) : null}
            </>
          )}
        </div>
      ) : null}

      <Modal
        open={taskModal}
        title="Новая задача"
        onClose={() => setTaskModal(false)}
        footer={
          <>
            <button type="button" className="k2-btn is-ghost" onClick={() => setTaskModal(false)} disabled={taskBusy === "create"}>Отмена</button>
            <button type="button" className="k2-btn is-primary" onClick={() => void createNewTask()} disabled={taskBusy === "create"}>
              {taskBusy === "create" ? <Spinner label="Сохраняем…" /> : "Создать задачу"}
            </button>
          </>
        }
      >
        {taskError ? <Notice tone="error">{taskError}</Notice> : null}
        <div className="k2-form-grid is-two">
          <label className="k2-field k2-span-2">
            <span>Название</span>
            <input value={newTask.title} onChange={(event) => setNewTask({ ...newTask, title: event.target.value })} placeholder="Например, осмотреть северный участок" />
          </label>
          <label className="k2-field">
            <span>Поле</span>
            <select value={newTask.field_id} onChange={(event) => setNewTask({ ...newTask, field_id: event.target.value })}>
              <option value="">Без привязки к полю</option>
              {fields.map((field) => <option key={field.field_id} value={field.field_id}>{field.name}</option>)}
            </select>
          </label>
          <label className="k2-field">
            <span>Тип</span>
            <select value={newTask.kind} onChange={(event) => setNewTask({ ...newTask, kind: event.target.value })}>
              <option value="review">Проверка</option>
              <option value="survey">Обследование</option>
              <option value="treatment">Обработка</option>
              <option value="other">Другое</option>
            </select>
          </label>
          <label className="k2-field">
            <span>Приоритет</span>
            <select value={newTask.priority} onChange={(event) => setNewTask({ ...newTask, priority: Number(event.target.value) })}>
              <option value={1}>Низкий</option>
              <option value={2}>Средний</option>
              <option value={3}>Высокий</option>
            </select>
          </label>
          <label className="k2-field k2-span-2">
            <span>Описание</span>
            <textarea rows={3} value={newTask.description} onChange={(event) => setNewTask({ ...newTask, description: event.target.value })} placeholder="Что нужно сделать и на что обратить внимание" />
          </label>
        </div>
      </Modal>
    </div>
  );
}
