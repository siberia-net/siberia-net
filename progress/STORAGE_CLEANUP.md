# Очистка дискового пространства — 2026-12-16

Дополнительная задача после rc.3; код продукта, модели, датасеты, пользовательские БД, финальные установщики и активные сессии не изменялись.

## Инвентаризация

- C: 237,52 GiB (занято 144,69, свободно 92,83 на старте); E: 222,80 GiB (занято 142,07, свободно 80,73 на старте).
- KARDON до очистки: ~34,5 ГБ; VERITAS — отдельный проект (E:\VERITAS ~86 ГБ, не трогались).
- Крупные KARDON-артефакты: `data/_tests` 9,05 ГБ (тестовые БД/бэкапы), `desktop/src-tauri/target` 9,44 ГБ (release/bundle 6,3 ГБ — установщики), `.venv` 5,76 ГБ (активное), `models` 2,41 ГБ (исторические веса сохранены), `data/agro` 6,2 ГБ (датасеты сохранены).
- Общие кэши C: (uv 13,4 ГБ, npm 0,59 ГБ, HuggingFace ~8,2 ГБ, активные процессы `uv`/MCP) оставлены без изменений — требуют координации QUANTUM, в это время VERITAS активно использовал GPU/модели.

## Выполнено (`tools/storage_cleanup.py`, dry-run по умолчанию)

| Категория | Оценка | Что удалено/сделано |
|---|---:|---|
| `tests` | 9 054,9 МБ | `data/_tests` — тестовые базы/отчёты/бэкапы pytest; `data/results.db`, `data/uploads`, `data/agro` сохранены |
| `build` | 3 013,4 МБ | `desktop/dist`, `desktop/build`, `desktop/src-tauri/resources/kardon-server`, `target/release/build`, `kardon_desktop.pdb`; release exe, target resources sidecar и все установщики сохранены |
| `temp` | 3 855,6 МБ | старые KARDON temp-установки/тесты/снимки (`k201_install`, `k2final_install`, `k300rc3_install`, `rc2-tools`, pgserver/pgdata, demo_src и др.) и старый `kardon-agro-*`; активный `webview-profile-rc16` и чужие файлы пропущены |
| `dedup` | 3 085,5 МБ | SHA-256-подтверждённые пары установщиков (`-setup.exe` и `-full-setup.exe`) соединены NTFS hardlink; все 12 имён и SHA сохранены |
| **Итого оценка** | **18,56 GiB** | ~19,9 ГБ (десятичных) |

## Фактическое свободное место

- Непосредственно перед очисткой: C 92,81 GiB, E 78,42 GiB.
- После очистки: **C 95,86 GiB (+3,05 GiB), E 91,88 GiB (+13,46 GiB)**; суммарно наблюдаемо **+16,51 GiB**.
- Разница с оценкой объясняется одновременной активностью VERITAS (рост HuggingFace-кэша и загрузки во время очистки); перемещения между дисками не было.

## Сохранено и проверено

- `C:\Users\Sultan\AppData\Local\KARDON\kardon-desktop.exe` — SHA-256 `2856C62C…32EEF`, 5565 файлов (v1.5.2 не изменена).
- Финальные установщики: rc.3 (452 785 325 байт, `B4A89A36…D3B6`), rc.2, rc.1, 2.0.1, 2.0.0, 2.0.0-rc.3 — все пути и SHA на месте; пары hardlinked, проверено `fsutil hardlink list`.
- `data/results.db`, `data/agro/*`, `models/*` (исторические модели/датасеты), `.venv` (активное окружение), target/release exe + resources sidecar — на месте.
- Глобальный `~/.config/opencode/AGENTS.md` дополнен блоком **STORAGE EFFICIENCY POLICY**; резервная копия `AGENTS.md.bak-storage-20261216`.
- Повторный dry-run `tools/storage_cleanup.py --categories tests,build,temp,dedup` показывает 0 элементов к удалению.

## Крупные файлы/решения владельца

- `models/dpt_large_ade20k.onnx` (1,3 ГБ) и исторические fire/object-модели — не удалялись (исторические веса; вне текущего установщика).
- `data/agro/plantvillage.zip` (2,08 ГБ) и `plantdoc.zip` (0,94 ГБ) рядом с распакованными датасетами — исходные датасеты, не удалялись; возможна архивация/перенос только по решению владельца.
- Общие кэши C: (uv 13,4 ГБ, npm 0,59 ГБ, HuggingFace 8,2 ГБ) — оставлены для скоординированной очистки после завершения активных сессий/GPU-работ; скрипт только показывает их объём.
- `E:\VERITAS` и `E:\VERITAS-library` — чужие активные проекты, не изменялись.

## Предотвращение повторного засорения

- `tools/storage_cleanup.py` — dry-run по умолчанию, категории `tests/build/temp/dedup/shared`, защита активного `webview-profile-rc16`/dogfood/OllamaSetup, безопасное продолжение при занятых файлах, отчёт JSON.
- Политика в глобальном AGENTS.md: не копировать установщики, переиспользовать модели/runtime, чистить собственные temp, ограничивать логи/кэши, координировать общие кэши через QUANTUM.
- Автоматические фоновые удаления не настраивались.

## Повторная оптимизация — 2026-12-16 (storage maintenance pass 2)

- **C: свободно:** 95,90 → **100,64 GiB** (наблюдаемо +4,74 GiB; uv cache prune не изменил кэш — штатная команда упёрлась в lock активного uv-процесса, 13,11 GiB оставлены).
- **E: свободно:** 90,53 → **134,69 GiB** (наблюдаемо +44,16 GiB; основная часть — собственная очистка VERITAS, не KARDON; KARDON напрямую удалил 2,08 GiB).
- **KARDON:** 19,97 GiB apparent / **16,96 GiB hardlink-aware**; данные 6,36→4,28 GB; модели 2,35 GiB сохранены.
  - Удалён `data/agro/plantvillage.zip` 2 083,5 MiB: предварительно проверено совпадение всех 162 916 файлов zip с распакованным `data/agro/plantvillage` (0 mismatch, 0 missing); распакованный датасет сохранён.
  - `data/agro/plantdoc.zip` (938,8 MiB) **сохранён**: 6 mismatch / 87 missing относительно распакованной копии, проверенная замена отсутствует.
  - `tools/storage_cleanup.py --apply --categories build,pycache,temp,dedup` освободил 5 780 587 байт; `data/_tests` удаляется после успешного pytest (`tests/conftest.py`), staging — после сборки (`build.ps1`).
- **VERITAS:** на старте ~86 ГБ, к финальному замеру **0,77 GiB hardlink-aware** — уменьшено собственной сессией VERITAS; мы его файлы не изменяли. В `E:\VERITAS\AGENTS.md` уже есть постоянный раздел STORAGE ECONOMY (не дублировали).
- **Общие кэши (не изменялись):** uv 13,11 GiB, HuggingFace 3,01 GiB, npm 0,58 GiB — всего 16,70 GiB; `uv cache prune` без `--force` не смог взять lock (`--force` не использовался, чтобы не сломать активные MCP).
- **Автоматизация:** `tools/storage_cleanup.py` расширен: `--root` для повторного использования, `--inventory` + история `~/.config/opencode/storage_history.jsonl`, `--auto-low-space` (порог 30 GiB), категории `pycache`/`rust-cache`, безопасный пропуск активных. `tools/storage_guard.ps1` + Task Scheduler `KARDON Storage Maintenance` (еженедельно, вс 04:30; local-only; dry-run, автоочистка только безопасных категорий при <30 GiB). `build.ps1` и `tests/conftest.py` интегрированы. Документация: `tools/storage_maintenance.md`.
- **Глобальные инструкции:** расширен STORAGE EFFICIENCY POLICY в `~/.config/opencode/AGENTS.md` (бэкап `.bak-storage2-20261216`), компактная строка в `AGENTS.md` KARDON. Исходный код/активное `.venv` (torch 4,3 ГБ) не сокращались; это активная зависимость и кандидат на отдельное training-окружение по решению владельца.
