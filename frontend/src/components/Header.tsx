import { useEffect, useRef, useState } from "react";

type Props = {
  onNavigate: (path: string) => void;
};

export function Header({ onNavigate }: Props) {
  const [solid, setSolid] = useState(false);
  const menu = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    const onScroll = () => setSolid(window.scrollY > 42);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const goSection = (id: string) => {
    if (menu.current) menu.current.open = false;
    const behavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
    document.getElementById(id)?.scrollIntoView({ behavior });
  };

  const openWorkspace = (path: string) => {
    if (menu.current) menu.current.open = false;
    onNavigate(path);
  };

  return (
    <header className={`header landing-header ${solid ? "is-solid" : ""}`}>
      <div className="shell header-inner">
        <button className="brand" onClick={() => onNavigate("/")} aria-label="KARDON, на главную">
          <span className="brand-word">KARDON</span>
        </button>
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
              <button onClick={() => openWorkspace("/workspace?section=analysis")}>Анализ листа</button>
              <button onClick={() => openWorkspace("/workspace?section=analysis&tab=frame")}>Анализ кадра</button>
              <button onClick={() => openWorkspace("/workspace?section=reports&tab=documents")}>Документы и OCR</button>
              <button onClick={() => openWorkspace("/workspace?section=plan")}>План работ</button>
            </div>
          </details>
        </nav>
      </div>
    </header>
  );
}
