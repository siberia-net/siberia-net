import { useEffect, useRef, useState } from "react";

type Props = {
  mode: "landing" | "analyzer" | "workspace";
  onNavigate: (path: string) => void;
};

export function Header({ mode, onNavigate }: Props) {
  const [solid, setSolid] = useState(mode !== "landing");
  const menu = useRef<HTMLDetailsElement>(null);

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
    if (menu.current) menu.current.open = false;
    const behavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
    document.getElementById(id)?.scrollIntoView({ behavior });
  };

  const current = window.location.pathname.replace(/\/+$/, "") || "/";
  const active = (path: string) => (current === path ? "is-active" : undefined);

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
            <button className="nav-section" onClick={() => goSection("capabilities")}>Возможности</button>
            <button className="nav-section" onClick={() => goSection("industries")}>Отрасли</button>
            <button className="nav-section" onClick={() => goSection("live-demo")}>Живое демо</button>
            <button className="nav-section" onClick={() => goSection("deliverables")}>Пример отчёта</button>
            <button className="nav-cta" onClick={() => onNavigate("/workspace")} aria-label="Открыть рабочее пространство">
              Кабинет
            </button>
            <details className="tools-menu" ref={menu} onKeyDown={(event) => {
              if (event.key !== "Escape" || !event.currentTarget.open) return;
              event.currentTarget.open = false;
              event.currentTarget.querySelector("summary")?.focus();
            }}>
              <summary><span className="nav-tools-wide">Инструменты</span><span className="nav-tools-compact">Меню</span></summary>
              <div className="tools-menu-panel">
                <button className="tools-section" onClick={() => goSection("capabilities")}>Возможности</button>
                <button className="tools-section" onClick={() => goSection("industries")}>Отрасли</button>
                <button className="tools-section" onClick={() => goSection("live-demo")}>Живое демо</button>
                <button className="tools-section" onClick={() => goSection("deliverables")}>Пример отчёта</button>
                <button onClick={() => onNavigate("/app")}>Анализатор</button>
                <button onClick={() => onNavigate("/documents")}>Документы</button>
                <button onClick={() => onNavigate("/console")}>Пульт</button>
              </div>
            </details>
          </nav>
        ) : (
          <div className="app-nav">
            <button className={active("/")} aria-current={current === "/" ? "page" : undefined} onClick={() => onNavigate("/")}>На главную</button>
            <button className={active("/agro")} aria-current={current === "/agro" ? "page" : undefined} onClick={() => onNavigate("/agro")}>АПК</button>
            <button className={active("/documents")} aria-current={current === "/documents" ? "page" : undefined} onClick={() => onNavigate("/documents")}>Документы</button>
            {mode === "workspace"
              ? <button className={active("/app")} aria-current={current === "/app" ? "page" : undefined} onClick={() => onNavigate("/app")}>Анализатор</button>
              : <button className={active("/workspace")} aria-current={current === "/workspace" ? "page" : undefined} onClick={() => onNavigate("/workspace")}>Кабинет</button>}
          </div>
        )}
      </div>
    </header>
  );
}
