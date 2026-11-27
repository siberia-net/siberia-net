# shawnmichael/vit-base-fire-smoke-detection-v6

| Поле | Значение |
|---|---|
| Архитектура | `vit_base_patch16_224` |
| Версия | `v6` |
| Задача | 4-class: none / fire / smoke / fire_and_smoke |
| Источник | https://huggingface.co/shawnmichael/vit-base-fire-smoke-detection-v6 |
| Веса (ONNX) | `models/vit_fire_smoke.onnx` |
| sha256 | `953d91859af487bc514788746e5d88d65f929596bff49091f82211439639c61a` |
| Лицензия кода | Apache-2.0 |
| Лицензия весов | Apache-2.0 |
| Данные | карточка не называет датасет («None dataset»); семейство обучено на fire/smoke-данных типа D-Fire (upstream CC0) |
| Вход | RGB, resize shortest 224, center crop 224, mean/std 0.5 |
| Выход | 4 логита → softmax |
| Runtime | ONNX Runtime CPU |
| Калибровка | temperature scaling, T=1.7 (fit: D-Fire test-00002, eval: test-00001; ECE 0.395→0.224) |
| Статус | VERIFIED_RUNTIME |

## Ограничения

- Автор не документировал training data и метрики; происхождение весов не подтверждено карточкой.
- 4-class smoke benchmark: accuracy 0.700, macro F1 0.673 на 80 изображениях D-Fire test; возможна утечка train/test.
- Binary any-hazard F1 0.931 на D-Fire, но на аэроснимках recall 0.433.
- Только классификация, без локализации.
- Не является промышленной валидацией.

## Benchmark

| Датасет | Accuracy | Macro F1 | Binary F1 | FPR | ECE | p95 |
|---|---:|---:|---:|---:|---:|---:|
| D-Fire test 4-class (80) | 0.700 | 0.673 | 0.931 | 0.100 | 0.103 | 184 ms |
| OpenFire validation binary (73) | 0.849 | — | 0.831 | 0.125 | — | 152 ms |
| VanRakshak aerial binary (60) | 0.717 | — | 0.605 | 0.000 | — | 145 ms |

Smoke benchmarks; не промышленная валидация. Полные результаты:
`benchmarks/results/dfire-4class-20261126-174057/` и `benchmarks/results/`.
