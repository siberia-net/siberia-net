# Установка локальных моделей

KARDON использует локальные веса. Они не входят в git: каталог `models/` исключён.
Сайт работает без кандидатов: растительность анализируется по RGB ExG/VARI/GLI.

Публичные демоснимки объектов открываются без весов. В этом режиме KARDON
показывает сохранённый результат локального YOLOS-tiny. Для анализа новых
снимков в режиме «Объекты» нужен локальный `models/yolos_tiny.onnx`.
Модели дыма и огня можно установить командой `python tools/fetch_model.py --all`.

## Кандидаты растительности

| Ключ | Файл | SHA-256 | Размер | Статус |
| --- | --- | --- | --- | --- |
| `vegann-deeplabv3` | `models/candidates/vegetation_deeplabv3.onnx` | `2a1f81999b698435ecc6ee37663099df8977b7d5e268f07b741c8e5080b049ca` | 44 089 594 B | кандидат, не по умолчанию |
| `vegann-lraspp` | `models/candidates/vegetation_lraspp.onnx` | `ecad3bc8073ed6f5053a8786b30a4b4f8c411235deb52127e4cc56050b86c05f` | 12 867 156 B | кандидат, не по умолчанию |

Проверка:

```powershell
Get-FileHash models\candidates\vegetation_lraspp.onnx -Algorithm SHA256
```

Рядом с весами должен лежать sidecar `<имя>.json`. Для LR-ASPP:

```json
{
  "key": "vegann-lraspp",
  "task": "vegetation",
  "title": "LR-ASPP MobileNetV3 · VegAnn",
  "model_id": "lr_aspp_mobilenet_v3_large + VegAnn",
  "license": "CC-BY-4.0 (VegAnn) · BSD-3-Clause (TorchVision)",
  "classes": ["vegetation"],
  "file": "candidates/vegetation_lraspp.onnx",
  "present": true,
  "verified": true,
  "runtime": "ONNX Runtime · CUDA/CPU",
  "device": "cuda",
  "threshold": 0.55,
  "out_channels": 1,
  "method": "lraspp-mobilenet-v3-vegann-binary",
  "latency_ms": 6.47,
  "sha256": "ecad3bc8073ed6f5053a8786b30a4b4f8c411235deb52127e4cc56050b86c05f",
  "note": "VegAnn, наземные кадры. Test mean IoU 0.7669 / Dice 0.8526."
}
```

После копирования перезапустить сервер. Модель появится в «Настройки → Модели» и
станет доступна для выбора. Прошлые анализы сохраняют свой паспорт модели.

## Обучение

Скрипты и протокол: `ml/experiments/vegann/`, отчёты `docs/MODEL_EXPERIMENT*.md`.
Веса и журналы обучения лежат вне репозитория; в отчётах зафиксированы метрики и
контрольные суммы. Эксперимент VegAnn — наземные кадры, не аэросъёмка БПЛА.
