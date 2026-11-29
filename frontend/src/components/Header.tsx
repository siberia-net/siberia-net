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

  const goSection = (id: string, openDetails = false) => {
    const scroll = () => {
      const target = document.getElementById(id);
      if (target instanceof HTMLDetailsElement && openDetails) target.open = true;
      target?.scrollIntoView({ behavior: "smooth" });
    };
    if (mode !== "landing") {
      onNavigate("/");
      window.setTimeout(scroll, 420);
    } else {
      scroll();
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
          <span className="brand-word">KARDON</span>
        </button>

        {mode === "landing" ? (
          <>
            <nav className="nav" aria-label="Разделы">
              <button onClick={() => goSection("example")}>Пример анализа</button>
              <button onClick={() => goSection("method")}>Как работает</button>
              <button onClick={() => goSection("technical", true)}>Технические детали</button>
            </nav>
            <div className="header-tools">
              <span className="local-state">Локально</span>
            </div>
          </>
        ) : (
          <div className="app-nav">
            <button onClick={() => onNavigate("/")}>О проекте</button>
          </div>
        )}
      </div>
    </header>
  );
}
