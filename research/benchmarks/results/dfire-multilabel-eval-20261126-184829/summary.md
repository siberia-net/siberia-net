# Multi-label vs ViT vs baseline dfire-multilabel-eval-20261126-184829

D-Fire test-00001, 80 изображений (20/класс). Thresholds: fire 0.40000000000000013, smoke 0.45000000000000007.

| Модель | Fire F1 | Smoke F1 | Macro F1 | Any-hazard F1 | FPR | ECE fire/smoke | p95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Multi-label MobileNetV3 | 0.842 | 0.505 | 0.674 | 0.721 | 0.900 | 0.1171/0.4817 | 13.85 ms |
| ViT 4-class | 0.794 | 0.575 | 0.685 | 0.702 | 0.050 | 0.1538/0.3039 | 189.6 ms |

Baseline binary: F1 0.760, FPR 0.100
