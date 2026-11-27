# Fire/smoke 4-class benchmark dfire-4class-20261126-174057

Датасет: dfire-test-4class-smoke · CC0-1.0 (upstream D-Fire); HF mirror does not declare a license · {'none': 20, 'fire': 20, 'smoke': 20, 'fire_and_smoke': 20}

Smoke benchmark; возможна утечка train/test. Не промышленная валидация.

| Модель | Accuracy | Macro F1 | Binary F1 | Binary FPR | ECE | p95 | RAM Δ |
|---|---:|---:|---:|---:|---:|---:|---:|
| vit-base-fire-smoke-detection-v6 | 0.700 | 0.673 | 0.931 | 0.100 | 0.103 | 183.53 ms | 395.3 MB |
| convnext-tiny-fire-smoke-detection-v1 | 0.637 | 0.599 | 0.893 | 0.100 | 0.127 | 72.43 ms | 145.3 MB |
| swin-fire-smoke-detection-v1 | 0.662 | 0.645 | 0.904 | 0.150 | 0.125 | 68.58 ms | 109.0 MB |
| efficienetb2-fire-smoke-detection-v1 | 0.300 | 0.261 | 0.547 | 0.450 | 0.256 | 40.54 ms | 42.7 MB |

**Best macro F1:** shawnmichael/vit-base-fire-smoke-detection-v6
