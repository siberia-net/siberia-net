# KARDON Agro: инженерный справочник

Короткое описание того, что реально работает, где лежит и как проверяется.

## Поток данных

```
Снимок → ONNX-модель → AgroDiagnosis → SQLite (наблюдение)
Поле + находки → CatBoost/эвристика → очередь (ACO) → утверждение
Утверждённый план → PDF / CSV / JSON / XML → журнал обмена 1С
```

## Компоненты

| Слой | Файлы | Назначение |
|---|---|---|
| Контракты | `kardon/agro/contracts.py` | Sector, CVFinding, TreatmentRule, DronePassport, MissionPlan |
| План | `kardon/agro/planner.py`, `pheromone.py` | ACO, разведка по энтропии, бак, ветер |
| Риск | `kardon/agro/risk.py` | эвристика `heuristic-v1`, место под CatBoost |
| CV | `kardon/agro/vision.py` | ONNX-инференс, топ-3, порог проверки 0,55 |
| Реестр | `kardon/agro/models.py` | список ONNX-моделей, активная модель |
| Память | `kardon/agro/store.py` | SQLite: поля, наблюдения, планы, обмен, оборудование |
| Поиск/вопросы | `kardon/agro/store.py` (FTS5), `ask.py` | поиск и ответы со ссылками |
| Отчёты | `kardon/agro/report.py` | PDF задания, паспорта поля, сервисного отчёта |
| 1С | `kardon/agro/exchange.py`, `one_c.py` | схема 1.0, проверка, sha256, журнал; OData dry-run |
| API | `kardon/api/agro_api.py` | `/api/agro/*` |
| UI | `frontend/src/components/AgroPage.tsx` | `/agro` |
| Обучение | `ml/training/` | PlantVillage, PlantDoc, ONNX |

## База данных

Одна БД KARDON (`data/kardon.db`, в установке — AppData).

| Таблица | Содержимое |
|---|---|
| `agro_fields` | паспорт поля |
| `agro_observations` | результаты CV, привязка к полю |
| `agro_observations_fts` | FTS5-поиск по наблюдениям |
| `agro_plans` | план и его состояние (payload JSON) |
| `agro_exchanges` | журнал выгрузок, sha256 |
| `agro_equipment` | паспорта оборудования |
| `agro_measurements` | измерения оборудования |
| `agro_service` | журнал ТО, ремонтов и осмотров |

Миграции идемпотентные: `CREATE TABLE IF NOT EXISTS` + `ALTER TABLE` по колонкам.

## Модели и метрики

| Модель | Данные | Accuracy | Macro-F1 |
|---|---|---:|---:|
| PlantVillage MobileNetV3 | лабораторные, 38 классов | 0,9661 | 0,9654 |
| PlantDoc zero-shot | полевые, 27 классов | 0,2076 | 0,1416 |
| PlantDoc v1 (6 эпох) | полевые | 0,5593 | 0,5384 |
| PlantDoc v2 (12 эпох) | полевые | **0,6059** | **0,5965** |

Веса и датасеты в Git не входят. Модели лежат в `models/agro/<id>/`
(`model.onnx`, `classes.json`, `metrics.json`) и автоматически появляются в
реестре и селекторе.

## Ночная автоматизация

- `tools/night_queue.ps1`: lock, окно 22:00–09:00, таймауты, retry, лог,
  checkpoint, восстановление `static`.
- `KARDON-NightQueue`: ежедневно **01:00**, `IgnoreNew`, 9 ч.
- `KARDON-WeeklyTrain`: воскресенье **02:00**, дообучение PlantDoc.
- Шаги: RAG-индекс, PlantDoc-оценка, тесты, PDF-отчёт, perf, frontend build,
  sidecar, NSIS, API/UI-smoke.

## Проверки

```powershell
python -m app.agro                       # консольный план
.venv\Scripts\python.exe -m pytest tests/test_agro_api.py tests/test_agro_vision.py -q
.venv\Scripts\python.exe tools\night_queue.ps1 -Force -SkipBuild
```

Браузер: `/agro` на 1440 и 390; проверяются карта, диагностика, история,
экономика, 1С, оборудование, отсутствие горизонтального overflow.

## Что честно не сделано

- Нет пилота на реальном поле и собственной разметки хозяйства.
- PlantDoc-модель Experimental: 0,60 accuracy — мало для автоматических решений.
- 1С-обмен не сверен с конкретной конфигурацией; REST/OData не реализован.
- Экономика — сценарий, не измерение урожая.
- Роли и разграничение доступа к агро-разделам не проработаны.
- Установщик требует финальной пересборки с последним UI и моделью.
