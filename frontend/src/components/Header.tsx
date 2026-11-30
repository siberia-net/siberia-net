import { useEffect, useState } from "react";
import type { QualitySetting } from "../lib/quality";

type Props = {
  mode: "landing" | "analyzer";
  onNavigate: (path: string) => void;
  quality: QualitySetting;
  onQuality: (value: QualitySetting) => void;
};

const marks = ["auto", "high", "medium", "low"] as const;
const qualityLabels: Record<QualitySetting, string> = {
  auto: "Авто",
  high: "Высокая",
  medium: "Средняя",
  low: "Низкая",
};

export function Header({ mode, onNavigate, quality, onQuality }: Props) {
  const [solid, setSolid] = useState(mode === "analyzer");

  useEffect(() => {
    if (mode === "analyzer") {
      setSolid(true);
      return;
    }
    const onScroll = () => setSolid(window.scrollY > 42);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [mode]);

  const goSection = (id: string) => {
    if (mode !== "landing") {
      onNavigate("/");
      window.setTimeout(() => {
        document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
      }, 420);
    } else {
      document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
    }
  };

  return (
    <header
      className={`header ${mode === "analyzer" ? "app-header" : ""} ${solid ? "is-solid" : ""}`}
    >
      <div className="shell header-inner">
        <button className="brand" onClick={() => onNavigate("/")} aria-label="KARDON, на главную">
          <svg viewBox="0 0 32 32" aria-hidden="true">
            <path d="M8 24V8h2.6v16H8Zm4.6 0V8l9.4 16h-3.4L9.2 8h3.2l9.2 16h-3.4Z" fill="currentColor" />
          </svg>
          <span>
            <span className="brand-word">KARDON</span>
            <span className="brand-sub">Image intelligence / local</span>
          </span>
        </button>

        {mode === "landing" ? (
          <>
            <nav className="nav" aria-label="Разделы">
              <button onClick={() => goSection("matter")}>Материя</button>
              <button onClick={() => goSection("method")}>Метод</button>
              <button onClick={() => goSection("evidence")}>Кадр</button>
              <button onClick={() => onNavigate("/console")}>Пульт</button>
              <button onClick={() => onNavigate("/app")}>Анализатор</button>
            </nav>
            <div className="header-tools">
              <span className="local-state">Локально · v1.1</span>
              <label className="quality" aria-label="Качество графики">
                <select
                  value={quality}
                  onChange={(event) => onQuality(event.target.value as QualitySetting)}
                >
                  {marks.map((value) => (
                    <option key={value} value={value}>
                      Графика · {qualityLabels[value]}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </>
        ) : (
          <div className="app-nav">
            <button onClick={() => onNavigate("/")}>← О проекте</button>
            <span className="local-state">Локально · CPU</span>
            <button onClick={() => onNavigate("/")}>На главную</button>
          </div>
        )}
      </div>
    </header>
  );
}
