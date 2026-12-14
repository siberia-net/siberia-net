import { useEffect, useRef, type ReactNode } from "react";
import type { Evidence, Priority } from "./workApi";

export type GoFn = (section: string, params?: Record<string, string | undefined>) => void;

export type IconName =
  | "overview"
  | "fields"
  | "surveys"
  | "analysis"
  | "tasks"
  | "biolab"
  | "reports"
  | "settings"
  | "search"
  | "menu"
  | "close"
  | "plus"
  | "upload"
  | "back"
  | "forward"
  | "check"
  | "clock"
  | "alert"
  | "leaf"
  | "download"
  | "map"
  | "info";

const ICONS: Record<IconName, ReactNode> = {
  overview: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></>,
  fields: <><path d="M4 19V7l8-4 8 4v12" /><path d="M4 11h16M4 15h16M9 3v16M15 3v16" /></>,
  surveys: <><rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="8" cy="10" r="1.6" /><path d="m21 15-4.5-4.5L9 18" /></>,
  analysis: <><path d="M4 20V6a2 2 0 0 1 2-2h9l5 5v11a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2Z" /><path d="M14 4v5h5M8 14l2.2 2.2L15 11" /></>,
  tasks: <><path d="M9 6h11M9 12h11M9 18h11" /><path d="m3 6 1.4 1.4L7 4.8M3 12l1.4 1.4L7 10.8M3 18l1.4 1.4L7 16.8" /></>,
  biolab: <><path d="M12 21c4 0 7-2.6 7-6.5C19 10 15 7 12 3 9 7 5 10 5 14.5 5 18.4 8 21 12 21Z" /><path d="M12 8v13M12 13l3.5-3M12 16l-3.5-3" /></>,
  reports: <><path d="M6 3h9l4 4v14H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z" /><path d="M15 3v4h4M9 12h7M9 16h7M9 8h2" /></>,
  settings: <><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0v-.09a1.7 1.7 0 0 0-1.1-1.55 1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.55-1H3a2 2 0 1 1 0-4h.09a1.7 1.7 0 0 0 1.55-1.1 1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.7 1.7 0 0 0 1.87.34h.05A1.7 1.7 0 0 0 10 3.09V3a2 2 0 1 1 4 0v.09a1.7 1.7 0 0 0 1 1.55 1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.7 1.7 0 0 0-.34 1.87v.05a1.7 1.7 0 0 0 1.55 1H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.51 1Z" /></>,
  search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></>,
  menu: <><path d="M4 7h16M4 12h16M4 17h16" /></>,
  close: <><path d="m6 6 12 12M18 6 6 18" /></>,
  plus: <><path d="M12 5v14M5 12h14" /></>,
  upload: <><path d="M12 16V4M7 9l5-5 5 5" /><path d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" /></>,
  back: <><path d="M19 12H5M11 6l-6 6 6 6" /></>,
  forward: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
  check: <><path d="m4 12.5 5 5L20 6.5" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3.5 2" /></>,
  alert: <><path d="M12 3 2.5 20h19L12 3Z" /><path d="M12 9v5M12 17.5v.2" /></>,
  leaf: <><path d="M20 4C11 4 5 8 5 15c0 2.2.8 4 2 5 1.8-5 5-8 10-10-4 2.6-7 5.8-8.5 10.5C15 21 20 15 20 4Z" /></>,
  download: <><path d="M12 4v12M7 11l5 5 5-5" /><path d="M4 20h16" /></>,
  map: <><path d="m3 6 6-2 6 2 6-2v14l-6 2-6-2-6 2V6Z" /><path d="M9 4v14M15 6v14" /></>,
  info: <><circle cx="12" cy="12" r="9" /><path d="M12 11v6M12 7.5v.2" /></>,
};

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg
      className="k2-icon"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {ICONS[name]}
    </svg>
  );
}

const EVIDENCE_SHORT: Record<string, string> = {
  confirmed: "Подтверждено",
  model_assumption: "Предположение модели",
  insufficient_data: "Мало данных",
  stale: "Устарело",
  open: "В работе",
  rejected: "Отклонено",
  observation: "Наблюдение",
};

export function EvidenceBadge({ evidence, short = true }: { evidence: Evidence; short?: boolean }) {
  const label = short ? EVIDENCE_SHORT[evidence.state] || evidence.label : evidence.label;
  return (
    <span className={`k2-evidence is-${evidence.state}`} title={evidence.reasons.join(" ")}>
      <i aria-hidden="true" />
      {label}
    </span>
  );
}

const PRIORITY_LABEL: Record<string, string> = {
  high: "Высокий",
  medium: "Средний",
  low: "Низкий",
};

export function PriorityBadge({ priority }: { priority: Priority }) {
  return (
    <span
      className={`k2-priority is-${priority.tier}`}
      title={`${priority.explanation} Факторы: ${priority.factors.map((f) => `${f.label} (+${f.weight})`).join("; ")}`}
    >
      {PRIORITY_LABEL[priority.tier]}
    </span>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  meta,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  meta?: ReactNode;
}) {
  return (
    <header className="k2-page-head">
      <div className="k2-page-title">
        {meta ? <div className="k2-page-meta">{meta}</div> : null}
        <h1>{title}</h1>
        {description ? <p>{description}</p> : null}
      </div>
      {actions ? <div className="k2-page-actions">{actions}</div> : null}
    </header>
  );
}

export function Notice({
  tone = "info",
  children,
  onClose,
  action,
}: {
  tone?: "info" | "ok" | "warn" | "error";
  children: ReactNode;
  onClose?: () => void;
  action?: ReactNode;
}) {
  return (
    <div className={`k2-notice is-${tone}`} role={tone === "error" ? "alert" : "status"}>
      <div>{children}</div>
      {action}
      {onClose ? (
        <button type="button" className="k2-icon-btn k2-notice-close" aria-label="Закрыть" onClick={onClose}>
          <Icon name="close" size={16} />
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  text,
  action,
}: {
  icon?: IconName;
  title: string;
  text?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="k2-empty">
      {icon ? <span className="k2-empty-icon"><Icon name={icon} size={22} /></span> : null}
      <b>{title}</b>
      {text ? <p>{text}</p> : null}
      {action ? <div className="k2-empty-action">{action}</div> : null}
    </div>
  );
}

export function LoadingBlock({ label = "Загружаем данные…" }: { label?: string }) {
  return (
    <div className="k2-loading" role="status" aria-live="polite">
      <span className="k2-loading-line" />
      <span className="k2-loading-line is-short" />
      <span className="k2-loading-line" />
      <span className="k2-sr">{label}</span>
    </div>
  );
}

export function Modal({
  open,
  title,
  onClose,
  children,
  wide = false,
  footer,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
  footer?: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      className={`k2-modal${wide ? " is-wide" : ""}`}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onMouseDown={(event) => {
        if (event.target === ref.current) onClose();
      }}
      aria-label={title}
    >
      {open ? (
        <div className="k2-modal-inner">
          <header className="k2-modal-head">
            <h2>{title}</h2>
            <button type="button" className="k2-icon-btn" onClick={onClose} aria-label="Закрыть">
              <Icon name="close" size={18} />
            </button>
          </header>
          <div className="k2-modal-body">{children}</div>
          {footer ? <footer className="k2-modal-foot">{footer}</footer> : null}
        </div>
      ) : null}
    </dialog>
  );
}

export function Tabs({
  tabs,
  active,
  onChange,
  ariaLabel,
}: {
  tabs: Array<{ id: string; label: string; count?: number }>;
  active: string;
  onChange: (id: string) => void;
  ariaLabel?: string;
}) {
  return (
    <div className="k2-tabs" role="tablist" aria-label={ariaLabel}>
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={active === tab.id}
          className={active === tab.id ? "is-active" : ""}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
          {tab.count !== undefined ? <span>{tab.count}</span> : null}
        </button>
      ))}
    </div>
  );
}

export function Disclosure({
  summary,
  children,
  open = false,
}: {
  summary: string;
  children: ReactNode;
  open?: boolean;
}) {
  return (
    <details className="k2-disclosure" open={open}>
      <summary>{summary}</summary>
      <div className="k2-disclosure-body">{children}</div>
    </details>
  );
}

export function Spinner({ label = "Сохраняем…" }: { label?: string }) {
  return (
    <span className="k2-spinner" role="status">
      <i aria-hidden="true" />
      {label}
    </span>
  );
}

