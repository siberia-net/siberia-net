import { useEffect, useState } from "react";

type Props = {
  mode: "landing" | "analyzer" | "workspace";
  onNavigate: (path: string) => void;
};

export function Header({ mode, onNavigate }: Props) {
  const [solid, setSolid] = useState(mode !== "landing");

  useEffect(() => {
    if (mode !== "landing") {
      setSolid(true);
      return;
    }
    const onScroll = () => setSolid(window.scrollY > 42);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [mode]);

  const goSection = (id: string) => {
    const behavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
    document.getElementById(id)?.scrollIntoView({ behavior });
  };

  return (
    <header
      className={`header ${mode === "landing" ? "landing-header" : "app-header"} ${solid ? "is-solid" : ""}`}
    >
      <div className="shell header-inner">
        <button className="brand" onClick={() => onNavigate("/")} aria-label="KARDON, на главную">
          <span className="brand-word">KARDON</span>
        </button>

        {mode === "landing" ? (
          <nav className="nav" aria-label="Главная">
            <button onClick={() => goSection("capabilities")}>Возможности</button>
            <button onClick={() => goSection("industries")}>Отрасли</button>
            <button onClick={() => goSection("live-demo")}>Живое демо</button>
            <button onClick={() => goSection("deliverables")}>Пример отчёта</button>
            <button className="nav-cta" onClick={() => onNavigate("/workspace")} aria-label="Открыть рабочее пространство">
              <span className="cta-long">Открыть рабочее пространство</span>
              <span className="cta-short">Кабинет</span>
            </button>
            <details className="tools-menu">
              <summary>Инструменты</summary>
              <div className="tools-menu-panel">
                <button onClick={() => onNavigate("/console")}>
                  Пульт<span>демонстрационный раздел</span>
                </button>
              </div>
            </details>
          </nav>
        ) : (
          <div className="app-nav">
            <span className="workspace-header-label mono" aria-hidden="true">
              {mode === "workspace" ? "РАБОЧЕЕ ПРОСТРАНСТВО" : ""}
            </span>
            <button onClick={() => onNavigate("/")}>← На главную</button>
            <button onClick={() => onNavigate("/app")}>Анализатор</button>
          </div>
        )}
      </div>
    </header>
  );
}
