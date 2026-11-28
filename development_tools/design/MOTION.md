# KARDON — motion design

Компактный справочник движения. Визуальные правила — `DESIGN.md`.

## Характер

Спокойная инерция, минеральная тяжесть, кинематографическая камера. Движение
поддерживает чтение и переход к анализу, а не демонстрирует эффекты.

## Базовые кривые

| Роль | Easing | Длительность |
|---|---|---|
| Вход героя | `power4.out` | 1.05 s |
| Секции | `power3.out` | 0.9 s |
| Clip / изображение | `power3.inOut` | 1.1 s |
| Hover / кнопки | CSS `cubic-bezier(.22,1,.36,1)` | 0.2–0.25 s |
| Переход маршрута | `power3.in` → `power2.out` | 0.58 s + 0.42 s |
| Marquee | `none` | 26 s, repeat |

## Сцены

1. Hero: буквы KARDON поднимаются на 110 % (`yPercent`), без opacity. Крупный
   LCP-текст не скрывать — иначе LCP уезжает на конец анимации.
2. Scroll 0–0.12: снимок и минеральный объект полностью присутствуют.
3. Scroll 0.12–0.20: камера наклоняется, плоскости «оригинал / рамки /
   растительность» расходятся по Z, сцена гаснет. Содержательные секции уже
   не перекрываются 3D.
4. Секции: `y 26 px` + opacity, clip-reveal для изображений, stagger 0.08 для
   трёх шагов анализа. Не применять один и тот же fade ко всем блокам.
5. Переход на `/app`: круговая завеса из точки последнего pointerdown,
   подмена маршрута, растворение. `prefers-reduced-motion` — мгновенно.

## WebGL

- GSAP ScrollTrigger обновляет `progress.current`; R3F читает ref в `useFrame`.
- Lenis: `duration 1.05`, `smoothWheel`, синхронизация `ScrollTrigger.update`.
- Никакого React state на кадр, отдельного rAF и второго animation loop.
- Uniforms: `uTime`, `uMorph`, `uBloom`, `uFade`, `uPointer`.
- FPS < 38 два окна подряд → auto quality LOW; canvas не рендерится при
  `document.hidden` и на `/app`.

## Доступность

- `prefers-reduced-motion`: без Lenis, ScrollTrigger-анимаций, вращения объекта
  и тяжёлого WebGL. Показывать тот же снимок и рабочий переключатель слоёв.
- Hover не является единственным способом узнать действие.
- Все кнопки и range-контролы работают с клавиатуры; focus-visible виден.

## Проверка

- 1440×900 и 390×844: 60/30+ FPS, без overflow.
- Lighthouse: desktop 90+, mobile — по фактическому бюджету; не подгонять
  дизайн под score.
- Ошибки консоли, WebGL context loss, reduced motion, fallback.
