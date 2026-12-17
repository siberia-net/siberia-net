# Checkpoint — KARDON 4.0.0 candidate (17.12.2026)

## 4.0.0-rc.2 · 2026-12-17T10:47+03:00

Проверен локальный кандидат f2e1fef. Pytest 233 passed, 5 skipped, Ruff и сборки frontend, sidecar и Tauri NSIS прошли. На сервере из распакованного установщика прошли 8 HTTP-проверок и аудит 8 разделов × 13 размеров. Открытие демо, выбор прогноза, исправление, память, PDF/CSV и клавиатура проверены в Chromium. Mypy показывает 17 прежних ошибок, набор совпадает с 37295d9. Чистая Windows, нативное окно, полевая оценка и внешние стенды не проверены.

[Файлы и SHA-256](../docs/releases/KARDON-4.0.0-rc.2.md)

- Ветка: `main`, коммит `25363a1`.
- Сборка интерфейса: `static/assets/index-BUKrI6KR.js`, `static/assets/index-CuMQQfvn.css`.
- Установщик: `desktop/src-tauri/target/release/bundle/nsis/KARDON_3.0.0_x64-full-setup.exe`
  (жёсткая ссылка на свежий `KARDON_3.0.0_x64-setup.exe`).
  Размер: 452 781 935 байт. SHA-256: `B3A8D0603F3CA43296526426D553DA9EADE38A57BB48230907D08CDB7BE852A1`.
- Проверено: полный `tests` — **231 passed, 5 skipped** (106.59s); `tests/test_platform_api.py` — 8 passed (паспорт участка: протокол, пропуск показателя, ручное исправление, PDF);
  `tsc --noEmit` — 0 ошибок; `tools/night_queue.ps1 -Steps desktop_build -Force` — desktop_build ok.
- Паспорт участка: почвенные/климатические сведения с состояниями «нет данных / предварительно / подтверждено»; неуказанные показатели не равны нулю или норме и перечислены в UI и PDF.
- Ночная очередь: установщик определяется по версии из `tauri.conf.json`; создаётся актуальная ссылка `full-setup`.
- Ограничения: реальная 1С/PostgreSQL, чистая Windows VM/macOS и полевая валидация не проверялись. Установщик не подписан (сертификат недоступен). Публикация GitHub Release не выполнялась.
