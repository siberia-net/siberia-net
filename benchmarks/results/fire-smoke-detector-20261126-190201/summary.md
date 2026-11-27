# Grounding DINO fire/smoke bbox fire-smoke-detector-20261126-190201

Модель: IDEA-Research/grounding-dino-tiny (Apache-2.0), prompt `fire. smoke.`, threshold 0.25.
Изображений: 20 (5/класс). Latency: 6519.6 ms mean / 6919.6 ms p95.

| Класс | AP@50 | AP@50:95 | GT | Pred |
|---|---:|---:|---:|---:|
| fire | 0.159 | 0.074 | 21 | 25 |
| smoke | 0.673 | 0.467 | 10 | 29 |

False-positive images: 5/5
