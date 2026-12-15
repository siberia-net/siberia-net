# KARDON 3.0 — открытые форматы данных и информационные интеграции

Документ описывает форматы обмена хозяйственными сведениями, документами, результатами анализа и историческими записями. Публичные интерфейсы не предназначены для дистанционного управления физическими аппаратами.

## 1. Единая модель предприятия

Основные сущности (таблицы `platform_*`, SQLite или PostgreSQL):

- `platform_enterprises` — предприятие;
- `platform_departments` — подразделение (`crop`, `livestock`, `poultry`, `other`);
- `platform_land_parcels` — земельный участок (площадь, статус, почвенные/климатические сведения, GeoJSON, смета освоения, известные/недостающие сведения, материалы);
- `platform_fields` — поле (культура, площадь, подразделение, участок);
- `platform_equipment` — информационный паспорт оборудования (категория, производитель, модель, серийный/инвентарный номер, дата приобретения, ответственный, расположение, источник, `external_id`);
- `platform_maintenance`, `platform_metrics`, `platform_incidents`, `platform_state_history` — обслуживание, диагностические измерения, инциденты и история состояний KARDON Health;
- `platform_production_records` — производственные записи и расходы;
- `platform_observations` — наблюдения, включая диагностику растений с Evidence и проверкой специалистом;
- `platform_memory_entries`, `platform_memory_links`, `platform_memory_history` — корпоративная память;
- `platform_documents` — документы и OCR-тексты;
- `platform_demo_ops` — учебная программная операция защитного механизма;
- `platform_exchange_journal`, `platform_1c_stand`, `platform_table_imports` — журнал обмена, учебный стенд 1С и импорт таблиц.

## 2. Информационный паспорт оборудования (JSON/CSV)

Примеры: `docs/formats/equipment.example.json`, `docs/formats/equipment.example.csv`.

Поля: `external_id`, `name`, `category`, `manufacturer`, `model`, `serial`, `inventory_no`, `acquired_at`, `responsible`, `location`, `notes`.
Категории: `agri_drone`, `ground_machinery`, `livestock_equipment`, `poultry_equipment`, `feeding`, `cleaning`, `stationary_sensor`, `other`.

Импорт: экран «Память → Импорт истории» или API:
- `POST /api/platform/import/table/preview` (multipart `file`, `enterprise_id`, `entity=equipment|production|expense`) — колонки, пример строк, предложенное сопоставление;
- `POST /api/platform/import/table/confirm` (multipart `file`, `enterprise_id`, `entity`, `mapping` JSON) — добавление записей без перезаписи, дубли по `external_id`/инвентарному номеру пропускаются.

## 3. KARDON Open Farm 1.0 (JSON)

`GET /api/platform/export?enterprise_id=...&format=json` возвращает:

```json
{
  "schema": "kardon.open-farm/1.0",
  "exported_at": "...",
  "enterprise": {},
  "departments": [],
  "fields": [],
  "land_parcels": [],
  "equipment": [],
  "maintenance": [],
  "metrics": [],
  "incidents": [],
  "production_records": [],
  "observations": [],
  "memory": [],
  "documents": []
}
```

GeoJSON: `GET /api/platform/export?enterprise_id=...&format=geojson` — `FeatureCollection` полей и участков (координаты и контур участка при наличии).

## 4. Обмен с 1С

Поддерживаемые сущности: `equipment` (справочник оборудования), `production_records`, `expenses`, `documents`, `maintenance`, `directories`.

- Режим **учебный стенд** (`stand`) — локальная имитация в таблице `platform_1c_stand`; явно помечается в интерфейсе и журнале. Не является реальной 1С.
- Режим **OData** (`odata`) — пользователь указывает `base_url`, логин/пароль; запросы идут на `/odata/standard.odata/<Entity>?$format=json` (например, `Catalog_Оборудование`, `Document_ПроизводственнаяЗапись`). Без настроенных реквизитов подключение не выполняется. Поля строк могут требовать маппинга на конкретную конфигурацию 1С.
- Форматы выгрузки: JSON, XML (`<KARDONExchange entity="..."><Row .../></KARDONExchange>`), CSV (разделитель `;`).
- Обмен всегда двухшаговый: предпросмотр (`confirm=false`) → ручное подтверждение (`confirm=true` / подтверждение импорта). Журнал: `platform_exchange_journal`. Повторный импорт защищён проверкой дублей по `external_id` и статусам preview/applied.

API: `/api/platform/integrations/1c`, `/config`, `/test`, `/stand/seed`, `/export`, `/import/preview`, `/import/confirm`.

## 5. PostgreSQL

- По умолчанию Desktop использует SQLite (`data/results.db` + файлы).
- Корпоративный режим: «Интеграции → PostgreSQL» или
  `POST /api/platform/integrations/postgres/test|save|switch|migrate|backup`.
- Драйвер: `psycopg[binary]`. Пароль шифруется ключом `data/keys/platform.key`.
- Схема создаётся `CREATE TABLE IF NOT EXISTS` (без изменения legacy-таблиц SQLite). Перенос `SQLite → PostgreSQL` аддитивен и запускается вручную. При недоступной базе API возвращает понятную ошибку 503; данные не удаляются.
- Резервная копия платформенных таблиц — ZIP с JSON (`platform-backup.json`).

## 6. HTTP API платформы (основное)

- `GET /api/platform/boot`, `POST /api/platform/enterprises`
- `GET /api/platform/overview?enterprise_id=...`
- `GET/POST /api/platform/fields`, `/parcels`, `/departments`
- `GET/POST/PATCH /api/platform/equipment`, `/maintenance`, `/metrics`, `/incidents`, `/safety/demo/*`
- `GET/POST/PATCH /api/platform/memory`, `/documents`, `/performance`, `/observations`
- `POST /api/platform/plants/diagnose`, `GET /api/platform/plants/model`
- `GET /api/platform/box/status`, `POST /api/platform/box/backup`
- Отчёты PDF: `/api/platform/reports/enterprise.pdf`, `/field/{id}.pdf`, `/parcel/{id}.pdf`, `/equipment/{id}.pdf`.

## 6a. Архив предприятия KARDON Farm Archive 1.0

`GET /api/platform/export/bundle?enterprise_id=...` возвращает ZIP:

```text
manifest.json          schema kardon.farm-archive/1.0, версия, предприятие, files{sha256,bytes}
open-farm.json         данные предприятия (schema kardon.open-farm/1.0)
documents/<id>/<file>  оригиналы документов предприятия
observations/<id>.*    изображения наблюдений
README.txt             краткое описание формата
```

Архив читается стандартными ZIP/JSON инструментами без KARDON. `manifest.json` содержит контрольные суммы SHA-256.

## 6b. Резервная копия BOX 1.0

`POST /api/platform/box/backup` создаёт ZIP: файлы каталога данных (без старых копий/кэша), `platform-backup.json` (таблицы `platform_*`) и `manifest.json` (`schema kardon.backup/1`, SHA-256 файлов). Проверка — `POST /api/platform/box/backups/verify`, восстановление — `POST /api/platform/box/backups/restore` только в новое предприятие (id переназначаются; рабочая база не перезаписывается).

## 6c. Адаптеры и пользователи

- Контракт адаптеров — `docs/ADAPTERS.md`; API `/api/platform/adapters*`. Только информационный импорт, без управления устройствами.
- Корпоративный вход опционален (`/api/platform/auth/*`, `/api/platform/users*`): роли `owner`, `admin`, `agronomist`, `engineer`, `economist`, `observer`; пароли scrypt; сессии — случайный токен с SHA-256 и сроком 12 часов. В автономном desktop-режиме вход выключен.

## 7. Использованные исследования открытых подходов

Изучены farmOS (сущности area/asset/log, открытые схемы), AgGateway ADAPT (обмен сельхозданными), FIWARE Smart Data Models (унифицированные модели), OGC SensorThings API (исторические измерения), STAC (метаданные снимков), GeoJSON, PostgreSQL/PostGIS. В первой версии применены простые документированные JSON/CSV/GeoJSON-форматы и общие сущности без добавления тяжёлых платформ; PostGIS не требуется.
