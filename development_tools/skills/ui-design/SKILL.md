# UI Design Skill — KARDON Living Matter

Загружать только для frontend/дизайн-задач. Визуальные правила —
`development_tools/design/DESIGN.md`; движение — `MOTION.md`.

## Рабочий цикл

1. Прочитать `DESIGN.md`, `MOTION.md`, `progress/STATUS.md`.
2. Посмотреть текущий экран в браузере, а не только исходники.
3. Проверить реальные данные: `FrameAnalysis`, ограничения, ошибки.
4. Менять один осмысленный слой за раз; не переписывать весь UI.
5. Проверить 1920/1440/1280/768/390, reduced motion и WebGL fallback.
6. После этапа — Impeccable, axe, screenshot, короткий вывод в progress.

## Anti-slop

- Не делать одинаковые карточки, KPI, badges, «01 /» над каждым заголовком.
- Не использовать фиолетовые градиенты, glassmorphism, свечения, большие
  скругления, декоративные панели.
- Не скрывать ограничения моделей и не выдумывать проценты.
- Не анимировать каждый элемент; движение — иерархия и переход.
- Не подгонять композицию под формальный score в ущерб смыслу.

## Three.js / R3F

- Один hero-canvas; не грузить three на рабочей странице.
- Геометрия/материалы/текстуры — `useMemo`, освобождать при unmount.
- Никакого React state в `useFrame`; uniforms и refs.
- `frameloop="never"` при скрытой вкладке/уходе со сцены.
- DPR 1–1.8, adaptive quality, частицы 130–760, low-poly geometry.
- Lazy import сцены, fallback без WebGL, обработка context loss.

## GLSL

- Симплекс/FBM, domain warp, Fresnel, процедурные слои, grain — по задаче.
- Один узнаваемый эффект KARDON: минеральная «живая материя».
- Не включать все эффекты сразу; не допускать мерцания и тяжёлых циклов.
- Проверять компиляцию в консоли на desktop и mobile.

## Доступность и проверки

- Функциональный текст ≥ 12 px, контраст AA, alt, focus-visible, aria-live.
- `npx impeccable detect http://127.0.0.1:8000` — 0 anti-patterns.
- axe через Playwright — 0 critical/serious.
- Lighthouse и реальный E2E анализа/PDF; не выдавать эмуляцию за телефон.
- Скриншоты — только реального приложения; отчёты — в
  `development_tools/local/audits/ui/`.
