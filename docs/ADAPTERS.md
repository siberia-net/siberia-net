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
  "schema_version": "1.0",
  "title": "Отчёт лаборатории",
  "entity": "production",
  "extensions": [".csv", ".json", ".xlsx"],
  "mapping": {"title": "Показатель", "record_date": "Дата", "quantity": "Значение", "unit": "ЕдИзм"},
  "required_fields": ["title"],
  "unit_map": {"unit": ["т", "кг", "ц"]},
  "fields": ["title", "record_date", "quantity", "unit"]
}
```

- `mapping`: «поле KARDON → колонка источника». Пользователь видит предпросмотр и может изменить сопоставление перед подтверждением.
- `entity`: `equipment | production | expense`.
- API: `GET /api/platform/adapters`, `POST /api/platform/adapters/register`, `DELETE /api/platform/adapters/{id}`, `POST /api/platform/adapters/{id}/preview`, `POST /api/platform/adapters/{id}/apply`.
- **Валидация (Foundation):** `schema_version`, `required_fields`, `unit_map` (допустимые единицы для поля). Предпросмотр возвращает `validation`: корректные строки, ошибки по строкам (обязательное поле, недопустимая единица, повтор `external_id` внутри файла), предупреждения о дублях существующих записей и `normalized_preview`. Импорт с ошибками блокируется с понятным сообщением (HTTP 422).
- **Нормализация:** пробелы/неразрывные пробелы выравниваются, `normalized_name`/`normalized_title` — ключ сравнения без регистра/кавычек/ё; исходный текст пользователя сохраняется.
- **Экспорт нормализованных данных:** `GET /api/platform/adapters/export?enterprise_id=...&entity=equipment|production|expense&format=json|csv` — схема `kardon.normalized/1.0`, поле `source` и нормализованные ключи.
- **Дубли:** существующие записи по `external_id`/инвентарному номеру пропускаются, внутри файла повтор считается ошибкой валидации; SHA-256 контролируется в пакетном импорте.
- **История импорта:** `platform_import_jobs` (журнал и отмена пакетов) и `platform_exchange_journal` (события импорта/экспорта).
- Полный список полей оборудования и таблиц — в `docs/FORMATS.md`.
