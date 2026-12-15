# KARDON — контракт информационных адаптеров

Адаптер преобразует файл источника (CSV/JSON/XLSX) в хозяйственные записи KARDON. Это информационный импорт; адаптеры **не управляют** физическими аппаратами, полётами и исполнительными механизмами.

## Встроенные адаптеры

- `equipment-register` → `equipment` (реестр оборудования);
- `production-log` → `production` (производственные записи);
- `expense-report` → `expense` (расходы).

## Пользовательский адаптер

Хранится как JSON в `data/platform/adapters/<id>.json`, исполняемого кода не содержит:

```json
{
  "id": "lab-report-v1",
  "title": "Отчёт лаборатории",
  "entity": "production",
  "extensions": [".csv", ".json", ".xlsx"],
  "mapping": {"title": "Показатель", "record_date": "Дата", "quantity": "Значение", "unit": "ЕдИзм"},
  "fields": ["title", "record_date", "quantity", "unit"]
}
```

- `mapping`: «поле KARDON → колонка источника». Пользователь видит предпросмотр и может изменить сопоставление перед подтверждением.
- `entity`: `equipment | production | expense`.
- API: `GET /api/platform/adapters`, `POST /api/platform/adapters/register`, `DELETE /api/platform/adapters/{id}`, `POST /api/platform/adapters/{id}/preview`, `POST /api/platform/adapters/{id}/apply`.
- Защита от повторного импорта: `external_id`/инвентарный номер + SHA-256 пакета/документа; импорт только добавляет записи.
- Полный список полей оборудования и таблиц — в `docs/FORMATS.md`.
