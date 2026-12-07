import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

type Props<T> = {
  items: T[];
  itemKey: (item: T) => string;
  renderItem: (item: T) => ReactNode;
  minColumnWidth?: number;
  itemHeight?: number;
  gap?: number;
  maxHeight?: string;
  className?: string;
  ariaLabel?: string;
  empty?: ReactNode;
};

/**
 * Лёгкая оконная сетка без внешних зависимостей.
 *
 * В DOM находятся только строки, попавшие в видимую область и небольшой
 * запас. Для 10 000 документов это десятки карточек вместо десятков тысяч.
 */
export function VirtualGrid<T>({
  items,
  itemKey,
  renderItem,
  minColumnWidth = 280,
  itemHeight = 320,
  gap = 12,
  maxHeight = "64vh",
  className = "",
  ariaLabel,
  empty,
}: Props<T>) {
  const viewport = useRef<HTMLDivElement | null>(null);
  const [width, setWidth] = useState(0);
  const [height, setHeight] = useState(0);
  const [scrollTop, setScrollTop] = useState(0);

  useEffect(() => {
    const element = viewport.current;
    if (!element) return;
    const measure = () => {
      setWidth(element.clientWidth);
      setHeight(element.clientHeight);
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const columns = Math.max(1, Math.floor((width + gap) / (minColumnWidth + gap)));
  const rows = Math.ceil(items.length / columns);
  const rowStride = itemHeight + gap;
  const totalHeight = Math.max(0, rows * rowStride - gap);
  const overscan = 2;
  const startRow = Math.max(0, Math.floor(scrollTop / rowStride) - overscan);
  const endRow = Math.min(
    rows,
    Math.ceil((scrollTop + Math.max(height, itemHeight)) / rowStride) + overscan,
  );
  const start = startRow * columns;
  const end = Math.min(items.length, endRow * columns);

  const visible = useMemo(() => items.slice(start, end), [items, start, end]);

  if (!items.length) {
    return <div className={`virtual-grid-empty ${className}`}>{empty}</div>;
  }

  return (
    <div
      ref={viewport}
      className={`virtual-grid ${className}`}
      style={{ maxHeight }}
      onScroll={(event) => setScrollTop(event.currentTarget.scrollTop)}
      role="list"
      aria-label={ariaLabel}
      aria-rowcount={rows}
    >
      <div className="virtual-grid-inner" style={{ height: totalHeight }}>
        <div
          className="virtual-grid-rows"
          style={{
            top: startRow * rowStride,
            gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`,
            gap,
          }}
        >
          {visible.map((item) => (
            <div
              key={itemKey(item)}
              className="virtual-grid-cell"
              style={{ height: itemHeight }}
              role="listitem"
            >
              {renderItem(item)}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
