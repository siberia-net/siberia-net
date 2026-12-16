import { useEffect, useMemo, useRef, useState } from "react";

export type PaletteAction = {
  id: string;
  label: string;
  group: string;
  hint?: string;
  run: () => void;
};

type Props = {
  open: boolean;
  actions: PaletteAction[];
  onClose: () => void;
  onQuery?: (query: string) => void;
  serverFiltered?: boolean;
  searching?: boolean;
};

export function CommandPalette({ open, actions, onClose, onQuery, serverFiltered = false, searching = false }: Props) {
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle || serverFiltered) return actions.slice(0, 40);
    return actions
      .filter((action) => `${action.label} ${action.group} ${action.hint || ""}`.toLowerCase().includes(needle))
      .slice(0, 40);
  }, [actions, query, serverFiltered]);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActive(0);
    const timer = window.setTimeout(() => input.current?.focus(), 20);
    return () => window.clearTimeout(timer);
  }, [open]);

  useEffect(() => {
    setActive((value) => Math.min(value, Math.max(0, filtered.length - 1)));
  }, [filtered.length]);

  if (!open) return null;

  return (
    <div className="palette-backdrop" onClick={onClose}>
      <div
        className="palette"
        role="dialog"
        aria-modal="true"
        aria-label="Палитра команд"
        onClick={(event) => event.stopPropagation()}
      >
        <input
          ref={input}
          className="palette-input"
          placeholder="Поле, документ, техника, запись памяти…"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            onQuery?.(event.target.value);
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.preventDefault();
              onClose();
            } else if (event.key === "ArrowDown") {
              event.preventDefault();
              setActive((value) => Math.min(value + 1, filtered.length - 1));
            } else if (event.key === "ArrowUp") {
              event.preventDefault();
              setActive((value) => Math.max(value - 1, 0));
            } else if (event.key === "Enter") {
              event.preventDefault();
              const action = filtered[active];
              if (action) {
                onClose();
                action.run();
              }
            }
          }}
        />
        <ul className="palette-list" role="listbox" aria-busy={searching}>
          {filtered.length === 0 && <li className="palette-empty">{searching ? "Ищем по хозяйству…" : "Ничего не найдено"}</li>}
          {filtered.map((action, index) => (
            <li key={action.id}>
              <button
                type="button"
                role="option"
                aria-selected={index === active}
                className={index === active ? "is-active" : ""}
                onMouseEnter={() => setActive(index)}
                onClick={() => {
                  onClose();
                  action.run();
                }}
              >
                <span>{action.label}</span>
                <small>
                  {action.group}
                  {action.hint ? ` · ${action.hint}` : ""}
                </small>
              </button>
            </li>
          ))}
        </ul>
        <footer className="palette-foot">
          <span>↑↓ выбор</span>
          <span>Enter открыть</span>
          <span>Esc закрыть</span>
        </footer>
      </div>
    </div>
  );
}
