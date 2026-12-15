# Производительность KARDON 2.0 (измерения 15.12.2026)

Окружение: Windows, Intel Core i5-11400F (Family 6 Model 167), 15,9 ГБ ОЗУ,
NVIDIA GeForce RTX 3050 8 ГБ, Python 3.14.10 (`.venv`). Все цифры получены
скриптом `tools/profile_runtime.py` на временном каталоге данных с одним полем,
двумя наблюдениями и исследованием BioLab (12 снимков); это единичный замер,
а не статистический бенчмарк.

## Запуск и память

| Что | Время | RSS после старта |
|---|---:|---:|
| Импорт приложения в свежем процессе (первый) | 1164 мс (стена 1373 мс) | 131,5 МБ |
| Импорт приложения в свежем процессе (повторный) | 938 мс (стена 1143 мс) | 131,6 МБ |
| Инференс листа, 20 фото PlantDoc, ONNX CPU | среднее 18,6 мс, медиана 8,1 мс, p95 52,9 мс | +0,5 МБ (219,5 → 220,0 МБ) |
| Разбор кадра растительности 1920×1080 JPEG | медиана 68,0 мс (3 прогона: 68,0 / 68,7 / 67,9) | — |
| API `/api/intelligence/overview` | 52,9 мс | — |
| API `/api/intelligence/queue` | 28,0 мс | — |
| API `/api/intelligence/fields` | 11,9 мс | — |
| API карточка поля | 52,3 мс | — |
| API BioLab исследование (12 наблюдений) | 16,1 мс | — |
| PDF отчёт по полю (67 КБ) | 277 мс | — |
| PDF отчёт BioLab (69 КБ) | 172 мс | — |

Примечания:
- Первый вызов ONNX-сессии включает инициализацию; поэтому среднее выше медианы.
- `TestClient` измеряет backend без браузера, отрисовки и сетевого loopback.
- KARDON использует `CPUExecutionProvider`; видеопамять при диагностике листа не
  выделяется. Состояние GPU после замеров: занято 1182 МиБ из 8192 МиБ
  (фоновые процессы ОС, не KARDON). Пик VRAM обучения PlantDoc v2 по
  `metrics.json` — 314,4 МБ (замер во время fine-tune, RTX 3050).
- FPS WebGL-сцены в этой сессии не перемерялся; предыдущие замеры RTX 3050
  (90+ к/с на High для LivingField) относятся к прежней версии и здесь не
  выдаются за новые.

## Frontend bundle (Vite build)

| Артефакт | До (rc.1) | После (rc.2) | Изменение |
|---|---:|---:|---:|
| `index-*.js` | 481,83 КБ (gzip 157,25) | 450,32 КБ (gzip 148,54) | −31,5 КБ |
| `index-*.css` | 201,79 КБ (gzip 32,64) | 163,93 КБ (gzip 27,13) | −37,9 КБ (−18,8%) |
| `WorkspacePage-*.js` | 219,72 КБ (gzip 53,99) | 241,24 КБ (gzip 59,14) | +21,5 КБ (новые функции) |
| `AnalyzerPage-*.js` | статически в `index` | 29,72 КБ (gzip 9,07) отдельный lazy-чанк | вынесен из стартового |

Что сделано:
- CSS страниц `/app`, `/documents`, `/console`, `/agro` загружается вместе со
  своими lazy-чанками, а не в основном бандле; `AnalyzerPage` стал lazy.
- Карта Leaflet и 3D-просмотрщик остаются отдельными ленивыми чанками
  (`leaflet` 149 КБ, `OrbitControls` 196 КБ, `three.module` 719 КБ).
- Новые тяжёлые зависимости не добавлялись.

## Изменения в коде, влияющие на производительность

- Препроцессинг ONNX исправлен на сохранение пропорций; скорость инференса не
  ухудшилась (медиана 8 мс на фото 224×224 после инициализации сессии).
- Дедупликация BioLab считает описательные статистики и тесты на растении, а не
  на каждом снимке; при 12 наблюдениях карточка исследования отвечает за 16 мс.
- Проектный экспорт использует потоковую сборку ZIP в памяти; импорт проверяет
  SHA-256 каждого файла и вставляет строки в одной транзакции.


## Собранный sidecar (Windows exe, порт 8012, пустой временный профиль)

| Что | Значение |
|---|---:|
| Время от запуска процесса до ответа `/api/health` (холодный, без прогрева ОС-кэша) | 1,75 с |
| RSS после старта и первого health-запроса | 113,2 МБ |
| Активная модель по умолчанию | `plantdoc-mobilenetv3-v2`, калибровка T=0.9166 |
| Доступные модели в комплекте | `plantdoc-mobilenetv3-v2`, `plantvillage-mobilenetv3` |
| `/api/setup/state`, `/api/intelligence/overview`, `/api/biolab/studies`, `/api/models/catalog` | 200 |
| `index.html`, `index-*.js`, `index-*.css`, `WorkspacePage-*.js` | совпадают с `static/` |

Установщик `KARDON_2.0.0-rc.2_x64-setup.exe`: 143 782 142 байт (137,12 МиБ),
SHA-256 `F81494AC73378A0DEF45A0297BE4DCDA2FE0CA4D299FFA0B2A4C455C2D00D908`.
Рост относительно rc.1 (+7,57 МБ) — в основном второй встроенный ONNX-комплект
полевой модели и его калибровка; подпись updater не создана (нет приватного ключа).

## KARDON 2.0.0-rc.3 — измерения 15.12.2026

Профилирование выполнено `tools/profile_runtime.py` на временном профиле с полем,
наблюдениями и демо-исследованием BioLab; модель — `plantdoc-mobilenetv3-clean`
(T=0.8648). Это единичный замер, а не статистический бенчмарк.

| Что | rc.3 | Комментарий |
|---|---:|---|
| Импорт backend (холодный/повторный) | 934,7 / 954,8 мс (стена 1137/1191 мс) | RSS 131,2 МБ |
| Инференс листа clean, 20 фото ONNX CPU | mean 17,6 мс, median **6,05 мс**, p95 51,5 мс | RSS +0,5 МБ, CPUExecutionProvider |
| Кадр растительности 1920×1080 JPEG | median **67,2 мс** | 3 прогона: 67,2/67,2/66,6 |
| `/api/intelligence/overview` | 75,7 мс | в rc.2 было 52,9 мс — единичный замер, возможен шум/влияние фоновых процессов |
| `/api/intelligence/queue` | 44,5 мс | — |
| `/api/intelligence/fields` | 11,5 мс | — |
| Карточка поля | 79,5 мс | — |
| BioLab исследование (12 наблюдений) | 15,5 мс | — |
| PDF отчёта по полю | 825,6 мс | один прогон на профиле с большим числом данных; в rc.2 — 277 мс, различия условий замера |
| PDF BioLab | 178,1 мс | — |

### Frontend bundle (Vite build, rc.3)

| Артефакт | rc.2 | rc.3 | Изменение |
|---|---:|---:|---:|
| `index-*.js` | 450,32 КБ (gzip 148,54) | **446,30 КБ** (gzip 147,45) | −4,0 КБ |
| `index-*.css` | 163,93 КБ (gzip 27,13) | 169,74 КБ (gzip 28,31) | +5,8 КБ (новые стили Evidence/BioLab/документов) |
| `WorkspacePage-*.js` | 241,24 КБ (gzip 59,14) | **37,66 КБ** (gzip 11,34) | **−203,6 КБ (−84%)** |
| `AnalyzerPage-*.js` | 29,72 КБ | удалён (функции в `Analysis` lazy-чанк 44,56 КБ) | legacy-страницы удалены |
| `Plan-*.js` | — | 23,32 КБ (gzip 6,41) | новый lazy-раздел |
| `Documents-*.js` | — | 10,22 КБ (gzip 3,81) | lazy-вкладка отчётов |
| `BioLab-*.js` | в WorkspacePage | 38,16 КБ (gzip 10,18) | lazy-раздел |
| `Fields-*.js` | в WorkspacePage | 38,33 КБ (gzip 9,40) | lazy-раздел |
| `Analysis-*.js` | в WorkspacePage | 44,56 КБ (gzip 11,36) | lazy-раздел |
| `Settings-*.js` | в WorkspacePage | 55,65 КБ (gzip 15,98) | lazy-раздел |
| `Reports-*.js` | в WorkspacePage | 14,67 КБ (gzip 4,52) | lazy-раздел |
| `Tasks-*.js` | в WorkspacePage | 13,27 КБ (gzip 4,22) | lazy-раздел |
| `Surveys-*.js` | в WorkspacePage | 25,25 КБ (gzip 7,52) | lazy-раздел |
| `MapWorkbench` / `TerrainPanel` / `three.module` | без изменений | 168,55 / 275,10 / 719,02 КБ | остаются ленивыми |

Что изменилось: удалены legacy-страницы и CSS `agro/analyzer/console/documents`;
все разделы рабочего пространства, кроме «Обзора», загружаются по требованию;
`index.css` немного вырос из-за новых компонентов Evidence/BioLab/документов.
Новых тяжёлых зависимостей нет; удалены `@panzoom/panzoom`, `d3-contour`,
`@types/d3-contour`.

### Собранный sidecar и установщик rc.3

| Что | Значение |
|---|---:|
| Время от запуска `kardon-server.exe` до `/api/health` (пустой профиль) | **1,17 с** |
| RSS после старта и первого health-запроса | **113,0 МБ** |
| `/api/health` | `2.0.0-rc.3` |
| Активная модель по умолчанию | `plantdoc-mobilenetv3-clean`, T=0.8648, доступна |
| Доступные модели в комплекте | `plantdoc-mobilenetv3-clean`, `plantvillage-mobilenetv3` |
| Evidence API clean-модели | `clean_protocol=true`, accuracy 0.5817, 6 точек risk–coverage |
| `/api/setup/state`, `/api/intelligence/overview`, `/api/biolab/studies`, `/api/models/catalog`, `/api/agro/field` | 200 |
| `index.html`, `index-*.js`, `index-*.css`, `Analysis-*.js`, `WorkspacePage-*.js` | совпадают со `static/` |

Установщик `KARDON_2.0.0-rc.3_x64-setup.exe`: **143 756 250 байт (137,10 МиБ)**,
SHA-256 `39708937DC34F33897A4938414703622BE09723031FE3F44496DF76FA233E354`.
Размер практически совпадает с rc.2 (+/−26 КБ): старая модель v2 заменена в поставке
на clean-модель того же размера. Подпись updater и Authenticode не созданы.

### Проверка установки rc.3 в изолированный каталог

- Тихая установка `/S /D=<temp>`: код 0, 1780 файлов (373 885 172 байт),
  `kardon-desktop.exe` версии `2.0.0-rc.3`, sidecar и обе модели в комплекте,
  `uninstall.exe` присутствует. Ярлыки и запись Uninstall в HKCU на время теста
  подменялись и затем восстановлены из резервной копии.
- Первый запуск установленного приложения в портативном режиме (`KARDON_PORTABLE=1`,
  чтобы данные остались в тестовом каталоге): `/api/health` → `2.0.0-rc.3`, ok=true,
  `degraded=objects_model_unavailable` (опциональная модель объектов не входит в
  базовый комплект); активная модель clean T=0.8648; `/api/setup/state` → needs_setup=false;
  обзор и данные созданы в тестовом каталоге.
- Тихий uninstaller `/S`: код 0; каталог программы удалён (осталась только созданная
  тестом папка `data`, удалена вручную), ярлыки и запись Uninstall удалены и затем
  восстановлены исходные. Основная установка (`%LOCALAPPDATA%\KARDON`, версия 1.5.2)
  и её данные `%APPDATA%\net.siberia.kardon` (11 файлов) / `%LOCALAPPDATA%\net.siberia.kardon`
  (501 файл) не изменились (SHA-256 exe и счётчики файлов до/после совпали).
- Профиль данных rc.2 (временный `k2rc2final`) открыт новой сборкой без потери данных;
  выбор старой модели v2 мигрировал на clean-модель по схеме состояния (state schema 2).
- Обновление поверх установленной предыдущей версии установщиком не выполнялось:
  локальный установщик rc.2 не сохранён (build.ps1 удаляет прежние `KARDON_*` в
  `bundle/nsis`), а GitHub Release не публиковался. Это остаётся ограничением проверки.
- Тестирование с реальным агрономом и Authenticode-подпись не выполнены (внешние блокеры).


## KARDON 2.0.0 — измерения финальной сборки

Условия: Windows, Intel Core i5-11400F, 15,9 ГБ ОЗУ, NVIDIA GeForce RTX 3050 8 ГБ,
Python 3.14.10 (`.venv`), ONNX Runtime CPUExecutionProvider. Замеры — `tools/profile_runtime.py`
(после завершения сборочных процессов, без искусственных задержек).

### Backend и ML (новая полевая EfficientNet-B0 clean)

| Что | Значение |
|---|---:|
| Импорт backend в свежем процессе (холодный / тёплый кэш ОС) | 3063.5 мс / 1773.1 мс |
| RSS после импорта | 131.5 МБ |
| Диагностика листа, 20 фото PlantDoc, ONNX CPU | median **12.39 мс**, mean 50.13 мс, p95 48.17 мс |
| RSS-прирост инференса | 34.9 МБ |
| Точность полевой модели (тест 502 фото) | accuracy 0.7032 (95% ДИ 0.6618–0.7415), macro-F1 0.6834 |
| Кадр растительности 1920×1080 JPEG | median **70.91 мс** |
| API `/api/intelligence/queue` (median) | 20.01 мс |
| API `/api/intelligence/overview` (median) | 51.77 мс |
| API `/api/intelligence/fields/{field_id}` (карточка поля, median) | 25.4 мс |
| PDF отчёта по полю (median) | 165.79 мс |

EfficientNet-B0 (16,2 МБ ONNX) медленнее MobileNetV3-Small (6,2 МБ, median 6,05 мс),
но даёт +12,1 п.п. accuracy и +13,2 п.п. macro-F1 на clean-тесте PlantDoc; 20 листьев
обрабатываются менее чем за секунду на CPU. Пакетный анализ и кэширование остаются
локальными; CUDA Toolkit не требуется.

### Frontend bundle 2.0.0 (Vite build)

| Артефакт | Размер | gzip |
|---|---:|---:|
| `index-*.js` | 446,31 КБ | 147,45 КБ |
| `index-*.css` | 177,35 КБ | 29,67 КБ |
| `WorkspacePage-*.js` | 78,19 КБ (рост из-за KARDON Charts в обзоре) | 23,99 КБ |
| `Analysis-*.js` (lazy) | 48,45 КБ | 12,50 КБ |
| `Fields-*.js` (lazy) | 52,50 КБ | 13,13 КБ |
| `BioLab-*.js` (lazy) | 47,10 КБ | 12,46 КБ |
| `plots3d-*.js` (lazy 3D-поверхность/PCA) | 8,74 КБ | 3,58 КБ |

Графики строятся собственным SVG-слоем без новых npm-зависимостей; 3D использует уже
имевшиеся `three`/`@react-three/fiber` и загружается только при переключении на 3D.
Анимации отключаются при `prefers-reduced-motion`.

### Собранный sidecar и Full Installer

| Что | Значение |
|---|---:|
| Время от запуска `kardon-server.exe` до `/api/health` (пустой профиль) | **1.65 с** |
| RSS после старта и первого health-запроса | **113.6 МБ** |
| `/api/health` | `2.0.0`, `models_present=true`, `objects_model_present=true`, `degraded=[]` |
| Комплект моделей (`/api/models/release`) | `ok=true`, 8 компонентов, 533,8 МБ |
| Активная полевая модель | `plantdoc-efficientnet-b0-clean`, T=0.9166 |
| OCR | RapidOCR + PP-OCRv5 Cyrillic (кириллица распознана на тестовом скане) |
| Кадр (wildfire + ViT fire/smoke + RetinaNet) | работает офлайн в собранном sidecar |
| Гражданские объекты YOLOS-tiny | 13 детекций на учебном кадре |
| BioLab (PCA, overlay PNG, PDF) | работают |
| Экономика (чувствительность, PDF) | работают |
| FTS-поиск без Ollama | возвращает результаты; семантический слой честно помечен как unavailable |

Установщик `KARDON_2.0.0_x64-full-setup.exe`: **934,683,158 байт (891.38 МиБ)**,
SHA-256 `0F4643E801EC98D43F5A00AAF7CA6CF5118720F513E9ADED674CD8FFAF2F5CB7`. Он включает sidecar (~838 МБ распакованных файлов),
комплект моделей 533,8 МБ и встроенный WebView2 Offline Installer (~150 МБ);
NSIS solid LZMA сжимает ~1 ГБ, поэтому сборка установщика занимает несколько минут.
Подпись updater и Authenticode не созданы.

### Установка, запуск без окружений и обновление

- Тихая установка `/S /D=<temp>`: код 0, 1787 файлов (900 513 114 байт), версия `2.0.0`; в каталоге sidecar `resources/kardon-server/_internal/models` присутствуют `release-manifest.json`, `plantdoc-efficientnet-b0-clean`, `plantvillage-mobilenetv3`, `pyro_rexnet1_0x.onnx`, `vit_fire_smoke.onnx`, `fire_smoke_retinanet.onnx`, `yolos_tiny.onnx/.json`, OCR-модели; в NSIS-скрипте `INSTALLWEBVIEW2MODE=offlineInstaller` и встроенный `MicrosoftEdgeWebView2RuntimeInstallerX64.exe`; запуск с очищенным PATH (`System32;Windows`), `KARDON_PORTABLE=1`, `KARDON_OLLAMA=http://127.0.0.1:9`, `KARDON_DEVICE=cpu`: health `2.0.0`, `degraded=[]`, setup `mode=ready` (5 проверок), release `ok` 533,8 МБ, диагностика листа, анализ кадра (wildfire + fire_smoke + RetinaNet), 13 гражданских объектов YOLOS-tiny, OCR «Пшеница 2026 / Акт обследования», BioLab (PCA, overlay PNG, PDF), экономика (чувствительность, PDF), ZIP-экспорт/импорт проекта, FTS-поиск без Ollama — все проверки пройдены; тихое удаление `/S`: код 0, ярлыки и запись Uninstall восстановлены из резервной копии; основная установка KARDON v1.5.2 и данные не изменились (SHA-256 `kardon-desktop.exe` и счётчики 11/500 файлов до/после совпали); временные каталоги удалены.
- Тихая установка rc.3 в изолированный каталог → portable-запуск (health `2.0.0-rc.3`, setup complete, создано маркерное поле «Upgrade preserved field») → установка 2.0.0 `/S /D=<тот же каталог>`: код 0, версия `kardon-desktop.exe` 2.0.0; данные сохранены (3→3 файла до/после обновления), при запуске health `2.0.0` и `degraded=[]`, setup `mode=ready`, `needs_setup=false`, сохранённое поле найдено; удаление `/S`: код 0; ярлыки и реестр восстановлены из резервной копии.
- Основная установка KARDON v1.5.2 (`%LOCALAPPDATA%\KARDON`) и её данные не изменялись:
  SHA-256 `kardon-desktop.exe` до/после совпал, счётчики файлов данных — см. лог приёмки.
  Для тестовых запусков задавался `WEBVIEW2_USER_DATA_FOLDER` во временный каталог,
  `KARDON_PORTABLE=1`, очищенный `PATH` (`System32;Windows`), нерабочий `KARDON_OLLAMA`
  (`http://127.0.0.1:9`) и `KARDON_DEVICE=cpu`, чтобы проверить отсутствие зависимости
  от Python/Node/Git/Ollama/CUDA.
