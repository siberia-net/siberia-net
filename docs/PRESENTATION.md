# KARDON V1.1 — кадры для показа

## Пять кадров

1. **Первый экран.** KARDON, одна фраза, кнопка и реальный D-Fire сразу.
   ![Первый экран](assets/v11-after-hero.webp)

2. **Раскрытие слоёв.** Камера наклоняется, оригинал, рамки и растительность
   расходятся по глубине.
   ![Слои](assets/v11-after-transition.webp)

3. **Сборка в сравнение.** Тот же кадр справа, подписи по видимым сторонам,
   слайдер и значения классификатора/детектора.
   ![Пример анализа](assets/v11-after-example.webp)

4. **Мобильный архив.** Выбор записи сразу ведёт к результату, заголовок
   получает фокус.
   ![Мобильный архив](assets/v11-after-mobile-archive.webp)

5. **Результат анализатора.** Снимок и данные важнее служебных надписей;
   переключатель слоёв и PDF/JSON на месте.
   ![Результат](assets/v11-after-app-result.webp)

## До и после

- [Главная до](assets/v11-before-hero.webp) · [после](assets/v11-after-hero.webp)
- [Анализатор до](assets/v11-before-analyzer.webp) · [после](assets/v11-after-app-result.webp)
- [Мобильная до](assets/v11-before-mobile.webp) · [после](assets/v11-after-mobile.webp)

## Видео

[32-секундная демонстрация](assets/living-matter-demo.webm): первый экран,
раскрытие слоёв, пример, переход в `/app`, мобильный архив и результат.

## Запуск

```powershell
START.bat
```

http://127.0.0.1:8000. Проверено: Impeccable 0, axe 0, CLS 0.001,
1280/900/390 без overflow. Lighthouse в одинаковых условиях: baseline
`81cd808` — desktop 98 / mobile 63; текущая сборка — desktop 99 / mobile 77.
Мобильный TBT снизился с 720 до 220 мс.
