"""Russian display names for plant-disease classifier labels.

The model keeps its original class names in code and in saved payloads metadata;
only the user-facing crop and disease strings are localized. Unknown labels fall
back to the normalized English form so a new model never breaks the interface.
"""

from __future__ import annotations

LABELS_RU: dict[str, tuple[str, str]] = {
    # PlantDoc — 27 field classes
    'Apple Scab Leaf': ('Яблоня', 'парша'),
    'Apple leaf': ('Яблоня', 'лист без выраженных признаков'),
    'Apple rust leaf': ('Яблоня', 'ржавчина'),
    'Bell_pepper leaf': ('Перец сладкий', 'лист без выраженных признаков'),
    'Bell_pepper leaf spot': ('Перец сладкий', 'пятнистость листьев'),
    'Blueberry leaf': ('Голубика', 'лист без выраженных признаков'),
    'Cherry leaf': ('Вишня', 'лист без выраженных признаков'),
    'Corn Gray leaf spot': ('Кукуруза', 'серая пятнистость листьев'),
    'Corn leaf blight': ('Кукуруза', 'северная листовая пятнистость'),
    'Corn rust leaf': ('Кукуруза', 'ржавчина'),
    'Peach leaf': ('Персик', 'лист без выраженных признаков'),
    'Potato leaf early blight': ('Картофель', 'ранняя пятнистость (альтернариоз)'),
    'Potato leaf late blight': ('Картофель', 'фитофтороз'),
    'Raspberry leaf': ('Малина', 'лист без выраженных признаков'),
    'Soyabean leaf': ('Соя', 'лист без выраженных признаков'),
    'Squash Powdery mildew leaf': ('Тыквенные', 'мучнистая роса'),
    'Strawberry leaf': ('Земляника', 'лист без выраженных признаков'),
    'Tomato Early blight leaf': ('Томат', 'ранняя пятнистость (альтернариоз)'),
    'Tomato Septoria leaf spot': ('Томат', 'септориоз'),
    'Tomato leaf': ('Томат', 'лист без выраженных признаков'),
    'Tomato leaf bacterial spot': ('Томат', 'бактериальная пятнистость'),
    'Tomato leaf late blight': ('Томат', 'фитофтороз'),
    'Tomato leaf mosaic virus': ('Томат', 'вирус мозаики'),
    'Tomato leaf yellow virus': ('Томат', 'вирус жёлтой курчавости листьев'),
    'Tomato mold leaf': ('Томат', 'плесень листьев (кладоспориоз)'),
    'grape leaf': ('Виноград', 'лист без выраженных признаков'),
    'grape leaf black rot': ('Виноград', 'чёрная гниль'),
    # PlantVillage — 38 lab classes
    'Apple___Apple_scab': ('Яблоня', 'парша'),
    'Apple___Black_rot': ('Яблоня', 'чёрная гниль'),
    'Apple___Cedar_apple_rust': ('Яблоня', 'ржавчина'),
    'Apple___healthy': ('Яблоня', 'без признаков болезни'),
    'Blueberry___healthy': ('Голубика', 'без признаков болезни'),
    'Cherry_(including_sour)___Powdery_mildew': ('Вишня', 'мучнистая роса'),
    'Cherry_(including_sour)___healthy': ('Вишня', 'без признаков болезни'),
    'Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot': ('Кукуруза', 'серая пятнистость листьев'),
    'Corn_(maize)___Common_rust_': ('Кукуруза', 'ржавчина'),
    'Corn_(maize)___Northern_Leaf_Blight': ('Кукуруза', 'северная листовая пятнистость'),
    'Corn_(maize)___healthy': ('Кукуруза', 'без признаков болезни'),
    'Grape___Black_rot': ('Виноград', 'чёрная гниль'),
    'Grape___Esca_(Black_Measles)': ('Виноград', 'эска (чёрная корь)'),
    'Grape___Leaf_blight_(Isariopsis_Leaf_Spot)': ('Виноград', 'листовая пятнистость (изариопсис)'),
    'Grape___healthy': ('Виноград', 'без признаков болезни'),
    'Orange___Haunglongbing_(Citrus_greening)': ('Цитрус', 'позеленение плодов (HLB)'),
    'Peach___Bacterial_spot': ('Персик', 'бактериальная пятнистость'),
    'Peach___healthy': ('Персик', 'без признаков болезни'),
    'Pepper,_bell___Bacterial_spot': ('Перец сладкий', 'бактериальная пятнистость'),
    'Pepper,_bell___healthy': ('Перец сладкий', 'без признаков болезни'),
    'Potato___Early_blight': ('Картофель', 'ранняя пятнистость (альтернариоз)'),
    'Potato___Late_blight': ('Картофель', 'фитофтороз'),
    'Potato___healthy': ('Картофель', 'без признаков болезни'),
    'Raspberry___healthy': ('Малина', 'без признаков болезни'),
    'Soybean___healthy': ('Соя', 'без признаков болезни'),
    'Squash___Powdery_mildew': ('Тыквенные', 'мучнистая роса'),
    'Strawberry___Leaf_scorch': ('Земляника', 'ожог листьев'),
    'Strawberry___healthy': ('Земляника', 'без признаков болезни'),
    'Tomato___Bacterial_spot': ('Томат', 'бактериальная пятнистость'),
    'Tomato___Early_blight': ('Томат', 'ранняя пятнистость (альтернариоз)'),
    'Tomato___Late_blight': ('Томат', 'фитофтороз'),
    'Tomato___Leaf_Mold': ('Томат', 'плесень листьев (кладоспориоз)'),
    'Tomato___Septoria_leaf_spot': ('Томат', 'септориоз'),
    'Tomato___Spider_mites Two-spotted_spider_mite': ('Томат', 'паутинный клещ'),
    'Tomato___Target_Spot': ('Томат', 'мишеневая пятнистость'),
    'Tomato___Tomato_Yellow_Leaf_Curl_Virus': ('Томат', 'вирус жёлтой курчавости листьев'),
    'Tomato___Tomato_mosaic_virus': ('Томат', 'вирус мозаики'),
    'Tomato___healthy': ('Томат', 'без признаков болезни'),
}


def localize_label(label: str, split_label) -> tuple[str, str]:
    """Return Russian crop and disease, falling back to the English split."""
    if label in LABELS_RU:
        return LABELS_RU[label]
    return split_label(label)
