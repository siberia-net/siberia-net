import { useEffect, useState } from "react";

type Props = {
  mode: "landing" | "analyzer";
  onNavigate: (path: string) => void;
};

export function Header({ mode, onNavigate }: Props) {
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
    const behavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
    document.getElementById(id)?.scrollIntoView({ behavior });
  };

  return (
    <header
      className={`header ${mode === "analyzer" ? "app-header" : "landing-header"} ${solid ? "is-solid" : ""}`}
    >
      <div className="shell header-inner">
        <button className="brand" onClick={() => onNavigate("/")} aria-label="KARDON, на главную">
          <span className="brand-word">KARDON</span>
        </button>

        {mode === "landing" ? (
          <nav className="nav" aria-label="Главная">
            <button onClick={() => goSection("capabilities")}>Возможности</button>
            <button onClick={() => goSection("industries")}>Отрасли</button>
            <button onClick={() => goSection("live-demo")}>Демо</button>
            <button onClick={() => onNavigate("/app")}>Анализатор</button>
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
            <button onClick={() => onNavigate("/")}>← На главную</button>
          </div>
        )}
      </div>
    </header>
  );
}
