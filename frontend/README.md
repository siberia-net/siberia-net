# KARDON Living Matter — frontend

React 19 + TypeScript + Vite + Three/R3F + GSAP/ScrollTrigger + Lenis.

## Разработка

```powershell
# из корня, backend
.venv\Scripts\python.exe -m uvicorn web.server:app --host 127.0.0.1 --port 8000

# в другом терминале
cd frontend
npm install
npm run dev
```

Vite: `http://127.0.0.1:5173`, `/api` и `/media` проксируются на `:8000`.

## Сборка

```powershell
npm run build
# dist -> web/static
xcopy /e /i /q dist ..\web\static
```

`web/static` коммитится, чтобы `START.bat` работал без Node.

## Структура

- `src/App.tsx` — маршрут `/` ↔ `/app`, scroll progress, transition veil.
- `src/components/SceneCanvas.tsx` — R3F-сцена, adaptive quality, FPS.
- `src/components/scene-shaders.ts` — GLSL: core, particles, ring.
- `src/components/LandingPage.tsx` — сцены и реальные значения.
- `src/components/AnalyzerPage.tsx` — загрузка, demo, архив.
- `src/components/ResultView.tsx` — результат, вероятности, PDF/JSON.
- `src/styles.css` — базовые токены; `src/styles-v2.css` — Golos Text, слои,
  новый анализ и адаптивность.
- `public/fonts` — субсетные WOFF2 (OFL).

## Правила

Читать `../development_tools/design/DESIGN.md` и `MOTION.md`. Не грузить three
на `/app`; не обновлять React state в `useFrame`; сохранять fallback и
`prefers-reduced-motion`; не добавлять фальшивые метрики.
