# Пилот: PlantDoc v2 на полевых фото

Дата: 2026-12-14. Модель: `plantdoc-mobilenetv3-v2`.
Данные: `pratikkayal/PlantDoc-Dataset`, тестовый сплит, лицензия CC-BY-4.0.
Это измерение доменного разрыва, а не полевая приёмка хозяйства.

## Итог

- Изображений: **236**
- Accuracy: **0.5890**
- Macro-F1: **0.5747**

## Худшие классы

| Класс | Фото | Верно | Accuracy |
|---|---:|---:|---:|
| Tomato leaf mosaic virus | 10 | 1 | 0.10 |
| Bell_pepper leaf spot | 9 | 2 | 0.22 |
| Corn Gray leaf spot | 4 | 1 | 0.25 |
| Tomato leaf | 8 | 2 | 0.25 |
| Tomato leaf bacterial spot | 9 | 3 | 0.33 |
| Blueberry leaf | 11 | 4 | 0.36 |
| Cherry leaf | 10 | 4 | 0.40 |
| Bell_pepper leaf | 8 | 4 | 0.50 |

## Частые ошибки

| Истина | Предсказано | Раз |
|---|---|---:|
| Corn leaf blight | Corn Gray leaf spot | 5 |
| Bell_pepper leaf spot | Tomato leaf bacterial spot | 3 |
| Corn Gray leaf spot | Corn leaf blight | 3 |
| Peach leaf | Cherry leaf | 3 |
| Potato leaf early blight | Potato leaf late blight | 3 |

## Калибровка уверенности

| Уверенность | Фото | Точность |
|---|---:|---:|
| 0.00–0.50 | 98 | 0.41 |
| 0.50–0.70 | 58 | 0.57 |
| 0.70–0.90 | 52 | 0.77 |
| 0.90–1.01 | 28 | 0.93 |

## Вывод

- Модель пригодна как черновой помощник, не как автоматическое решение.
- Ошибки концентрируются в похожих классах; решение принимает специалист.
- Нужны собственные фото хозяйства и подтверждённая разметка.

Машиночитаемый результат: `ml\training\results\plantdoc-v2-pilot.json`.
