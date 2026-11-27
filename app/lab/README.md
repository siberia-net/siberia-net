# Detection Lab (учебный модуль)

Отдельное локальное приложение для анализа **наземных фотографий** готовыми
COCO-моделями. Не связано с системой Kardon, DefectReport, картой,
телеметрией и управлением БПЛА.

## Модели

| Ключ | HF model | Лицензия | Классы (фильтр) |
|---|---|---|---|
| `yolos-tiny` | `hustvl/yolos-tiny` | Apache-2.0 | person, car, truck, bus, motorcycle, bicycle |
| `yolos-small` | `hustvl/yolos-small` | Apache-2.0 | те же |

Обе — YOLOS (ViT-подобный детектор) на COCO. Веса скачиваются Hugging Face
при первом запуске (~25 МБ и ~120 МБ), в Git не попадают.

## Запуск

```powershell
streamlit run lab/app.py
```

Нужны `transformers`, `torch` (CPU), `Pillow`, `psutil`, `streamlit`.
Они не входят в runtime-зависимости основного продукта: `requirements-lab.txt`.

## Что делает

- загрузка фото;
- реальный inference, реальные bounding boxes;
- класс + confidence + координаты;
- оригинал и аннотированное изображение;
- latency и RSS delta;
- сравнение tiny/small на одном кадре.

## Ограничения

- Это не benchmark: сравнение на одном кадре не доказывает качество.
- Нет распознавания лиц, идентификации, трекинга, геолокации.
- Класс `person` — обычный COCO-объект; модуль не предназначен для наблюдения.
- Модели обучены на COCO, а не на экологических сценах; возможны пропуски.
- CPU-only; GPU не используется.
