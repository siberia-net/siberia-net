# Эксперимент: LR-ASPP MobileNetV3-Large vs DeepLabV3 MobileNetV3-Large

Статус: обучение, оценка и ONNX-экспорт завершены на RTX 3050. Сравнение
проведено на одном и том же grouped-split VegAnn; порог выбирался только на
validation. Кандидат **не** подключён к веб-рантайму и не заменяет
`models/candidates/`.

Связанный отчёт по DeepLabV3 и ExG: `docs/MODEL_EXPERIMENT.md`.

## Источники, версии, лицензии

Данные:

- VegAnn v1.1, 3 775 изображений 512×512, бинарные маски.
- https://huggingface.co/datasets/simonMadec/VegAnn
- DOI: 10.1038/s41597-023-02098-y; статья: https://doi.org/10.1038/s41597-023-02098-y
- лицензия данных: **CC-BY 4.0**; код VegAnn: MIT.
- локальные parquet-шарды (SHA-256):
  - `train-00000-of-00004.parquet` — 479 935 005 Б — `7198699283C475024F07FB51C446D2A50F87B3C609FA1C702B7458E34A4B3E42`
  - `train-00001-of-00004.parquet` — 467 444 330 Б — `9D12BBDF19C9A13F8FEA83DF7727758F9009FE73B2C9538A262FAC29127FACEF`
  - `train-00002-of-00004.parquet` — 504 566 289 Б — `E049BCEE89E65FA618D167BC818A267B0594EEB710D9C31EA745F3CB87C06928`
  - `train-00003-of-00004.parquet` — 488 368 133 Б — `6F5498142AAE74569CD07A284718FFC962DEAEB0C0C40B5278B966F9C28F4178`
- производный `manifest.csv` — `B7DF06E9B6C12A89473A65C74E36AC5A559BF32DE5357DA7D8B1F1361DFACE69`.

Модели и софт:

- TorchVision 0.21.0+cu124, код и веса — **BSD-3-Clause**.
- `lraspp_mobilenet_v3_large` COCO/VOC checkpoint:
  `https://download.pytorch.org/models/lraspp_mobilenet_v3_large-d234d4ea.pth`,
  13 097 061 Б, SHA-256 `D234D4EAE9D55D5F76DE18B77CF0DC62C66FE5C5482758209D00F950C92BB280`.
- DeepLabV3 checkpoint (для честного сравнения):
  `deeplabv3_mobilenet_v3_large-fc3c493d.pth`, 44 356 159 Б,
  SHA-256 `FC3C493D68E89CC31EF488C803D5D7DD2F3190FB570598FAA49FEF69BE8E5E70`.
- Python 3.12.10, torch 2.6.0+cu124, CUDA 12.4, onnx 1.23.2,
  onnxruntime-gpu 1.23.0.

## Данные и протокол split

Официальный `TVT-split1` отклонён: он image-level, 37 из 64 групп и 2 520
изображений пересекаются между split'ами. Использована группировка:

- группа = `Owner | Dataset-Name | date`;
- группы объединяются, если dHash Hamming ≤ 8 (объединено 20 близких пар);
- 64 независимых компонента распределены жадно 80/10/10;
- каждый компонент целиком попадает только в один split.

Итог: **train 2 910 / val 500 / test 365**. Test не использовался ни для
обучения, ни для выбора порога, ни для выбора эпохи.

## Конфигурация обучения

Одинаковая для DeepLabV3 и LR-ASPP, кроме архитектуры:

| Параметр | Значение |
|---|---|
| Вход | RGB 512×512, ImageNet mean/std |
| Аугментации | hflip 0.5, vflip 0.25, rot90, scale 0.82–1.0 + crop |
| Loss | BCEWithLogits + Dice (aux 0.4 только у DeepLabV3) |
| Оптимизатор | AdamW, lr 3e-4, weight decay 1e-4 |
| Расписание | cosine по шагам, grad clip 1.0 |
| AMP | да (float16) |
| Batch | 8, `drop_last=True` |
| Эпохи | 8 |
| Seed | 42 (основной) и 43 (контроль) |

LR-ASPP: `lraspp_mobilenet_v3_large(weights="DEFAULT")`, голова заменена на
`low_classifier 40→1` и `high_classifier 128→1` (1 канал, без aux loss).
3 218 138 параметров против 11 023 968 у DeepLabV3.

## Пилот и стоимость обучения

Пилот (20 шагов, затем resume с `last.pt`): GPU-шаги выполняются, чекпоинт
восстанавливает эпоху/шаг/best, пик VRAM 1.27 ГБ allocated / 1.42 ГБ reserved.

| Прогон | Время, с | Лучший val Dice | Пик VRAM | Устройство |
|---|---:|---:|---:|---|
| DeepLabV3, seed 42 | 619.4 | 0.8309 | 1.42 ГБ | RTX 3050 |
| LR-ASPP, seed 42 | 504.7 | 0.8580 (эпоха 4) | 1.27 ГБ alloc / 1.42 ГБ reserved | RTX 3050 |
| LR-ASPP, seed 43 | 499.2 | 0.8540 (эпоха 5) | 1.27 ГБ alloc / 1.42 ГБ reserved | RTX 3050 |

Эпоха LR-ASPP: 60–61 с после прогрева; первая эпоха 74–75 с. Пик памяти ниже,
чем у DeepLabV3, примерно на 10%.

## Результаты на test

Порог выбирался на validation по micro Dice (сетка 0.20–0.80 с шагом 0.05).
У LR-ASPP выбран 0.55 в обоих seed'ах; у DeepLabV3 — 0.50.

| Модель | mean IoU | mean Dice | micro IoU | micro Dice | TP | FP | FN |
|---|---:|---:|---:|---:|---:|---:|---:|
| DeepLabV3, seed 42 | 0.7468 | 0.8392 | 0.8199 | 0.9010 | 44 556 378 | 4 966 209 | 4 821 543 |
| **LR-ASPP, seed 42** | **0.7669** | **0.8526** | **0.8377** | **0.9117** | 44 633 909 | 3 901 356 | 4 744 012 |
| **LR-ASPP, seed 43** | **0.7646** | **0.8511** | **0.8382** | **0.9120** | 44 351 651 | 3 534 603 | 5 026 270 |

Дельта LR-ASPP (seed 42 / seed 43) к DeepLabV3:

- mean IoU: **+0.0201 / +0.0178**;
- mean Dice: **+0.0135 / +0.0119**;
- micro IoU: **+0.0178 / +0.0183**;
- micro Dice: **+0.0107 / +0.0109**.

Оба seed'а дают стабильный прирост и заметно меньше FP (3.53–3.90 млн против
4.97 млн), при небольшом росте FN во втором seed'е. Это воспроизводимый
выигрыш **на данном split**, а не доказательство превосходства на любых данных.

## Задержка (batch 1, 512×512, одна и та же машина)

| Формат / провайдер | p50, мс | p95, мс | mean, мс |
|---|---:|---:|---:|
| DeepLabV3 ONNX CPU (ранее) | — | — | 34.1 |
| **LR-ASPP ONNX CPU** | **21.5** | **33.3** | 23.8 |
| DeepLabV3 ONNX CUDA (ранее) | — | — | 9.25 |
| **LR-ASPP ONNX CUDA** | **6.47** | **6.79** | 6.49 |
| LR-ASPP PyTorch CUDA, seed 42 | 7.03 | 7.55 | 7.04 |
| LR-ASPP PyTorch CUDA, seed 43 | 7.10 | 7.48 | 7.13 |

ONNX: `opset 17`, `vegetation_lraspp.onnx`, 12 867 156 Б,
SHA-256 `ecad3bc8073ed6f5053a8786b30a4b4f8c411235deb52127e4cc56050b86c05f`.
Parity PyTorch/ONNX на 3 фиксированных test-кадрах: max abs diff 9.4e-06,
mean abs diff 1.4e-06; `onnx.checker` пройден. Для DeepLabV3 max abs diff был
8.58e-6. CPU p95 шумный из-за фоновой нагрузки, p50 стабилен.

## Примеры ошибок (seed 42, test)

| id | IoU | FP | FN | Характер ошибки |
|---|---:|---:|---:|---|
| 02899 | 0.00 | 24 507 | 0 | ложная растительность на почве/остатках |
| 03326 | 0.00 | 0 | 3 944 | пропущена растительность целиком |
| 03304 | 0.00 | 0 | 3 595 | пропущена растительность целиком |
| 00198 | 0.00 | 0 | 2 635 | пропущена растительность целиком |
| 00195 | 0.03 | 17 943 | 562 | крупное перекрытие «почва ↔ растительность» |
| 00311 | 0.11 | 69 | 32 938 | пропущен почти весь покров |
| 03362 | 0.22 | 381 | 2 896 | частичный пропуск |

Те же кадры 03326/03304/00198 входят в худшие и у DeepLabV3, то есть это
сложность данных (тёмные/сухие сцены, неоднозначная разметка), а не дефект
конкретной архитектуры. Лучшие кадры (IoU 0.98–1.00): 01001, 01003, 01007,
01009, 03302 — однородный зелёный покров.

## Вывод

- LR-ASPP быстрее обучается (≈505 с против 619 с), требует меньше VRAM
  (1.27 ГБ против 1.42 ГБ) и в 3.4 раза меньше параметров.
- На test оба seed'а LR-ASPP лучше DeepLabV3 по IoU и Dice, включая micro-метрики;
  прирост воспроизводится с разбросом ≈0.002 IoU между seed'ами.
- ONNX-кандидат меньше (12.9 МБ против 44.1 МБ), быстрее на CPU (p50 21.5 мс
  против 34.1 мс mean) и на CUDA (p50 6.5 мс против 9.25 мс mean), с корректным
  parity.
- Итог: **кандидат выигрывает на VegAnn grouped split**. Это основание
  подготовить его как альтернативу DeepLabV3, но не подключать автоматически.

Ограничения:

- VegAnn — наземная/над-грудная съёмка (handheld, DHP, nadir), 512×512,
  не косые кадры с БПЛА. Перенос на аэросъёмку не проверен.
- Один split, две seed-точки; нет кросс-валидации и проверки на других
  датасетах/сезонах.
- Порог 0.55 подобран на validation этого split; на других данных его нужно
  переподбирать.
- DeepLabV3 обучен один раз (seed 42), поэтому сравнение архитектур, а не
  строгий многократный бенчмарк.
- Задержки сняты на RTX 3050 и локальном CPU; цифры нельзя переносить на
  другое железо.
- Кандидат не интегрирован в `kardon/`, `web/` или сервер.

## Артефакты

Вне репозитория (временный каталог):

- `C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-run` — seed 42:
  `config.json`, `journal.jsonl`, `best.pt` (эпоха 4), `last.pt`,
  `train-summary.json`.
- `C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-run-seed43` — seed 43.
- `C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-pilot` — пилот и
  проверка resume.
- `C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-eval`
  и `...-eval-seed43` — `eval-report-lraspp.json` / `.md`.
- `C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-export` —
  `vegetation_lraspp.onnx`, `export-report-lraspp.json`.

В репозитории:

- `ml/experiments/vegann/train_lraspp.py`
- `ml/experiments/vegann/evaluate_lraspp.py`
- `ml/experiments/vegann/export_onnx_lraspp.py`

## Воспроизведение

Из корня worktree, PowerShell:

```powershell
$py = ".venv-gpu\Scripts\python.exe"

# пилот: 20 шагов + resume
& $py ml/experiments/vegann/train_lraspp.py --epochs 1 --max-steps 20 `
  --out C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-pilot
& $py ml/experiments/vegann/train_lraspp.py --epochs 2 --max-steps 20 `
  --resume C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-pilot\last.pt `
  --out C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-pilot

# полный прогон seed 42 и контроль seed 43
& $py ml/experiments/vegann/train_lraspp.py --epochs 8 `
  --out C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-run
& $py ml/experiments/vegann/train_lraspp.py --epochs 8 --seed 43 `
  --out C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-run-seed43

# оценка на test с порогом только из validation
& $py ml/experiments/vegann/evaluate_lraspp.py
& $py ml/experiments/vegann/evaluate_lraspp.py `
  --run C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-run-seed43 `
  --out C:\Users\Sultan\AppData\Local\Temp\opencode\vegann-lraspp-eval-seed43

# ONNX + parity + latency
& $py ml/experiments/vegann/export_onnx_lraspp.py
```
