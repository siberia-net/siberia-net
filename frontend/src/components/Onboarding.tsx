import { useState } from "react";

const KEY = "kardon:onboarding.v1";

export function Onboarding({
  onDemo,
  onNewProject,
}: {
  onDemo: () => void;
  onNewProject: () => void;
}) {
  const [hidden, setHidden] = useState(() => {
    try {
      return window.localStorage.getItem(KEY) === "done";
    } catch {
      return false;
    }
  });
  if (hidden) return null;

  function dismiss() {
    try {
      window.localStorage.setItem(KEY, "done");
    } catch {
      // private mode
    }
    setHidden(true);
  }

  return (
    <section className="onboarding" aria-labelledby="onboarding-title">
      <div>
        <p className="mono">ПЕРВЫЙ ЗАПУСК</p>
        <h2 id="onboarding-title">Четыре шага до первого отчёта</h2>
      </div>
      <ol>
        <li><b>1. Проект</b>Создайте папку осмотра или откройте готовый пример.</li>
        <li><b>2. Материалы</b>Добавьте снимки в серию — обработка идёт локально.</li>
        <li><b>3. Проверка</b>Подтвердите или отложите находки, добавьте комментарии.</li>
        <li><b>4. Отчёт</b>Соберите PDF, CSV и ZIP с подписью целостности.</li>
      </ol>
      <div className="workspace-actions">
        <button className="btn" type="button" onClick={() => { dismiss(); onDemo(); }}>Открыть пример</button>
        <button className="btn ghost" type="button" onClick={() => { dismiss(); onNewProject(); }}>Создать проект</button>
        <button className="link" type="button" onClick={dismiss}>Пропустить</button>
      </div>
    </section>
  );
}
