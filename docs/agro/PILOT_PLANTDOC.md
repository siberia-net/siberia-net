# Пилот: PlantDoc v2 на полевых фото

Дата: 2026-12-15. Модель: `plantdoc-mobilenetv3-v2`.
Данные: `pratikkayal/PlantDoc-Dataset`, тестовый сплит, лицензия CC-BY-4.0.
Это измерение доменного разрыва, а не полевая приёмка хозяйства.

## Итог

- Изображений: **236**
- Accuracy: **0.6102**
- Macro-F1: **0.6005**

## Худшие классы

| Класс | Фото | Верно | Accuracy |
|---|---:|---:|---:|
| Tomato leaf mosaic virus | 10 | 1 | 0.10 |
| Corn Gray leaf spot | 4 | 1 | 0.25 |
| Tomato leaf | 8 | 2 | 0.25 |
| Blueberry leaf | 11 | 3 | 0.27 |
| Bell_pepper leaf spot | 9 | 3 | 0.33 |
| Tomato leaf bacterial spot | 9 | 3 | 0.33 |
| Apple Scab Leaf | 10 | 5 | 0.50 |
| Potato leaf late blight | 8 | 4 | 0.50 |

## Частые ошибки

| Истина | Предсказано | Раз |
|---|---|---:|
| Corn leaf blight | Corn Gray leaf spot | 4 |
| Tomato leaf bacterial spot | Tomato Septoria leaf spot | 4 |
| Bell_pepper leaf spot | Tomato leaf bacterial spot | 3 |
| Blueberry leaf | Apple leaf | 3 |
| Corn Gray leaf spot | Corn leaf blight | 3 |

## Калибровка уверенности

| Уверенность | Фото | Точность |
|---|---:|---:|
| 0.00–0.50 | 85 | 0.45 |
| 0.50–0.70 | 66 | 0.56 |
| 0.70–0.90 | 45 | 0.71 |
| 0.90–1.01 | 40 | 0.93 |

## Вывод

- Модель пригодна как черновой помощник, не как автоматическое решение.
- Ошибки концентрируются в похожих классах; решение принимает специалист.
- Нужны собственные фото хозяйства и подтверждённая разметка.

Машиночитаемый результат: `ml\training\results\plantdoc-v2-pilot.json`.
