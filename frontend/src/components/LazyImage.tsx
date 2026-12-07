import { useEffect, useRef, useState } from "react";

type Props = {
  src?: string | null;
  alt?: string;
  className?: string;
  width?: number;
  height?: number;
  eager?: boolean;
};

/**
 * Небольшая обёртка над <img>: декодирует только видимые изображения,
 * не держит тяжёлые кадры в DOM после ухода из окна и показывает мягкий
 * placeholder вместо скачка раскладки.
 */
export function LazyImage({ src, alt = "", className = "", width, height, eager = false }: Props) {
  const frame = useRef<HTMLSpanElement>(null);
  const [visible, setVisible] = useState(eager);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    if (eager || !src) return;
    const node = frame.current;
    if (!node) return;
    if (!("IntersectionObserver" in window)) {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { rootMargin: "420px 0px" },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [eager, src]);

  useEffect(() => {
    setLoaded(false);
  }, [src]);

  return (
    <span
      ref={frame}
      className={`lazy-image${loaded ? " is-loaded" : ""}${className ? ` ${className}` : ""}`}
      style={{ aspectRatio: width && height ? `${width} / ${height}` : undefined }}
    >
      {visible && src ? (
        <img
          src={src}
          alt={alt}
          width={width}
          height={height}
          loading={eager ? "eager" : "lazy"}
          decoding="async"
          draggable={false}
          onLoad={() => setLoaded(true)}
        />
      ) : null}
    </span>
  );
}
