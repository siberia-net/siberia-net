# Multi-label vs ViT vs baseline dfire-multilabel-eval-20261126-183720

D-Fire test-00001, 80 изображений (20/класс). Thresholds: fire 0.75, smoke 0.55.

| Модель | Fire F1 | Smoke F1 | Macro F1 | Any-hazard F1 | FPR | ECE fire/smoke | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Multi-label MobileNetV3 | 0.811 | 0.649 | 0.730 | 0.853 | 0.900 | 0.1412/0.4471 | 14.08 ms |
| ViT 4-class | 0.794 | 0.575 | 0.685 | 0.702 | 0.050 | 0.1538/0.3039 | 145.2 ms |

Baseline binary: F1 0.760, FPR 0.100
