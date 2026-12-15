# Статус проекта

Обновлено: 2026-12-15. Предыдущий снимок статуса — `archive/STATUS_2026-12-14.md`.

## Текущая сборка

- **KARDON 2.0.0** — завершённый релиз; официальный GitHub Release v2.0.0 опубликован 2026-12-15:
  https://github.com/siberia-net/siberia-net/releases/tag/v2.0.0.
- Основной установщик: `desktop/src-tauri/target/release/bundle/nsis/KARDON_2.0.0_x64-full-setup.exe`
  (934683158 байт, 891.38 МиБ, SHA-256 `0F4643E801EC98D43F5A00AAF7CA6CF5118720F513E9ADED674CD8FFAF2F5CB7`;
  release notes — `docs/releases/KARDON-Agro-2.0.0.md`). Дополнительно сохранены
  `KARDON_2.0.0_x64-setup.exe` и прежний `KARDON_2.0.0-rc.3_x64-setup.exe`.
- Backend: `kardon/` (`api`, `agro`, `core`, `vision`, `lab`, `reports`); frontend:
  `frontend/` (+ `frontend/src/charts/` KARDON Charts); собранный UI — `static/`;
  нативное ядро — `native/`; ML — `ml/`; модели — `models/` (`release-manifest.json`,
  8 компонентов, 533,8 МБ).

## Что готово к 2.0.0

- **Full Offline Installer:** sidecar со всей Python-средой, WebView2 Offline Installer,
  локальные шрифты/ресурсы и весь комплект моделей (полевая EfficientNet-B0 PlantDoc
  Clean, лабораторная PlantVillage Clean, wildfire RexNet, ViT fire/smoke, RetinaNet,
  YOLOS-tiny, PP-OCRv5 Cyrillic + RapidOCR). Не требуются Python/Node/Git/Ollama/ PyTorch/
  CUDA/VS Build Tools/ручная загрузка весов.
- **Первый запуск:** автопроверка моделей/OnnxRuntime/БД/каталогов/нативного ядра и
  простой экран «KARDON готов к работе»; мастер загрузки остаётся для режима без комплекта.
- **ML:** полевая EfficientNet-B0 clean — accuracy 0.7032 (95% ДИ 0.6618–0.7415),
  macro-F1 0.6834, T=0.9166 (val 0.7079); PlantVillage clean — 0.9921 / 0.9890, T=0.5494;
  history и миграция профилей (`STATE_SCHEMA = 3`).
- **KARDON Charts и визуализация:** SVГ-графики с подсказками/анимацией/экспортом,
  2D/3D-чувствительность экономики, распределения/forest/корреляции/PCA/маски BioLab,
  ML-аналитика (risk–coverage, надёжность, матрица ошибок, worst-class, per-class),
  динамика полей, PDF-графики в светлой теме.
- **Интерфейс/UX:** единый workspace, lazy-разделы, демо-профиль с первоочередной
  карточкой, адаптивность 390 px без overflow, 24/24 Playwright-проверок, 0 ошибок консоли.
- **Проверки:** pytest 213 passed; ruff/vulture(80%)/knip/tsc чисто;
  sidecar smoke (старт 1.65 с, RSS 113.6 МБ);
  чистая установка Full Installer и запуск без окружений в изолированном каталоге;
  обновление rc.3 → 2.0.0 с сохранением данных; удаление; основная установка не тронута.
- **Документация:** ML_EVALUATION, ARCHITECTURE, ALGORITHMS, DEVELOPMENT, PERFORMANCE,
  TEAM_CONTRIBUTION, OSS_DECISIONS, DEMO_SCRIPT, USER_GUIDE, README, CHANGELOG,
  release notes 2.0.0, models/README, THIRD_PARTY.

## Ограничения

- Нет валидации 3–5 агрономами на их полях/снимках и собственной полевой выборки;
  clean-тест PlantDoc уже использовался при разработке (развивающая оценка).
- Authenticode-сертификат и приватный ключ updater отсутствуют; GitHub Release v2.0.0
  опубликован без подписи установщика. Проверка установки — в изолированном каталоге, не на чистой Windows VM;
  сценарий отсутствия WebView2 не воспроизводился (offline-установщик встроен).
- PlantVillage — лабораторный датасет; 1 025 конфликтных групп (9 573 фото) исключены
  консервативным dHash≤8. BioLab наблюдательный, не причинный. Экономика — допущения,
  не гарантия окупаемости; график окупаемости не строится. Реальная 1С не подключена.
