"""Build KARDON Demo Experience pack (embedded offline demonstration materials).

Sources:
- PlantDoc (CC-BY-4.0) and PlantVillage (CC-BY-SA-3.0) clean manifests,
  local datasets under data/agro;
- Wikimedia Commons photos (public domain / CC0 / CC BY / CC BY-SA), original
  metadata is recorded in the manifest;
- GroMo25 (CC BY 4.0, IIT Ropar) time-series plant photos from Hugging Face;
- KARDON-generated educational documents, calibration sheet and synthetic
  terrain point cloud (explicitly labelled as educational/synthetic).

The script downloads only the selected few source photos, never full datasets.
Run:  .venv\\Scripts\\python.exe tools\\build_demo_pack.py
"""

from __future__ import annotations

import hashlib
import json
import math
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "demo_pack"
MATS = PACK / "materials"
CACHE = Path(r"C:\Users\Sultan\AppData\Local\Temp\opencode\demo_src")
WIKI_CACHE = CACHE / "wiki"
GROMO_CACHE = CACHE / "gromo"

UA = "KARDON-Demo-Builder/2.0 (educational local demo)"
WIKI_TITLES = {
    "196586222": "File:An Agricultural Mosaic in Taiwan (1215103 - taiwan agriculture oli2 20260318).jpg",
    "84431082": "File:Beech Forest (AU), Great Otway National Park, Beauchamp Falls -- 2019 -- 1271.jpg",
    "27833459": "File:Forest Fire (8045036104).jpg",
    "24922654": "File:Huge smoke rising from forest fire.jpg",
    "146416936": "File:Khndzoresk, Wheat field, Armenia.jpg",
    "195750570": "File:Lake Louise obscured by wildfire smoke, Banff National Park, Alberta, Canada.jpg",
    "174511214": "File:Landsat sees crops in Kansas.jpg",
    "107639709": "File:Lick Fire on the Umatilla National Forest burning at night.jpg",
    "93596950": "File:Tractor cultivating a field in Brittany.jpg",
    "153620696": "File:Albuquerque Bicycle Boulevard.jpg",
    "128997010": "File:Claas Lexion 480-20080806-RM-133435.jpg",
    "167910214": "File:Cotton field experiencing drought conditions Ropesville Texas 2014.png",
    "177885399": "File:Cow on pasture, Ehrenbach.jpg",
    "14358": "File:Field, corn, Liechtenstein, Mountains, Alps, Vaduz, sky, clouds, landscape.jpg",
    "85571242": "File:Potato Field-2.jpg",
    "88955003": "File:Tree and wheat field in Röe 1.jpg",
    "130209675": "File:Road maintenance truck in Ebisu.jpg",
    "78051714": "File:Traffic in main streets of Bangui, CAR, 2014.jpg",
    "196017245": "File:DSV truck meets Kaukokiito truck on narrow road.jpg",
    "17113408": "File:PARKED CAR ADDS TO CROSSTOWN TRAFFIC CONGESTION ON 47TH STREET - NARA - 554310.jpg",
    "51485257": "File:NASA Sees Fields of Green Spring up in Saudi Arabia (7027523783).jpg",
    "175705403": "File:How to Rotate Crops (154601 - 9 lrg).jpg",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_wiki_meta(pageid: str) -> dict:
    meta_path = WIKI_CACHE / "meta.json"
    if meta_path.exists():
        all_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        title = WIKI_TITLES[pageid]
        if title in all_meta and Path(all_meta[title].get("file", "")).exists():
            return all_meta[title]
    import requests

    s = requests.Session()
    s.headers["User-Agent"] = UA
    j = s.get(
        "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query",
            "titles": WIKI_TITLES[pageid],
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|size|mime",
            "iiurlwidth": 1200,
            "format": "json",
        },
        timeout=60,
    ).json()
    pg = next(iter(j["query"]["pages"].values()))
    ii = pg["imageinfo"][0]
    em = ii.get("extmetadata", {})

    def val(key: str) -> str:
        return em.get(key, {}).get("value", "")

    WIKI_CACHE.mkdir(parents=True, exist_ok=True)
    dest = WIKI_CACHE / f"{pageid}.jpg"
    if not dest.exists():
        src = ii.get("thumburl") or ii["url"]
        dest.write_bytes(s.get(src, timeout=120).content)
    return {
        "title": WIKI_TITLES[pageid],
        "pageid": pageid,
        "url": ii.get("url"),
        "thumburl": ii.get("thumburl"),
        "width": ii.get("width"),
        "height": ii.get("height"),
        "mime": ii.get("mime"),
        "license": val("LicenseShortName"),
        "license_url": val("LicenseUrl"),
        "artist": val("Artist"),
        "credit": val("Credit"),
        "description": val("ImageDescription"),
        "datetime": val("DateTimeOriginal"),
        "file": str(dest),
    }


def strip_html(value: str) -> str:
    import re

    text = re.sub(r"<[^>]+>", " ", value or "")
    text = text.replace("&quot;", '"').replace("&amp;", "&").replace("&nbsp;", " ")
    return " ".join(text.split())


def save_image(src: Path, dest: Path, *, max_side: int = 1100, quality: int = 86, webp: bool = False) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as opened:
        image = opened.convert("RGB")
        if max(image.size) > max_side:
            scale = max_side / max(image.size)
            image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
        if webp:
            image.save(dest, "WEBP", quality=quality, method=6)
        else:
            image.save(dest, "JPEG", quality=quality, optimize=True, progressive=True)


def material(
    materials: list[dict],
    *,
    mid: str,
    title: str,
    category: str,
    relative: str,
    source: str,
    license_name: str,
    license_url: str,
    author: str,
    source_url: str,
    description: str,
    **extra,
) -> dict:
    path = MATS / relative
    record = {
        "id": mid,
        "title": title,
        "category": category,
        "path": f"materials/{relative}",
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
        "license": license_name,
        "license_url": license_url,
        "author": author,
        "source": source,
        "source_url": source_url,
        "description": description,
        "educational": True,
    }
    if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
        with Image.open(path) as im:
            record["width"], record["height"] = im.size
    record.update(extra)
    materials.append(record)
    return record


def wiki_material(materials, mid, title, category, relative, pageid, extra=None):
    meta = fetch_wiki_meta(pageid)
    src = Path(meta["file"])
    dest = MATS / relative
    save_image(src, dest, max_side=1100, quality=86)
    desc = strip_html(meta.get("description", ""))[:280]
    author = strip_html(meta.get("artist", ""))[:160]
    source_url = f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(meta['title'].replace(' ', '_'))}"
    return material(
        materials,
        mid=mid,
        title=title,
        category=category,
        relative=relative,
        source=f"Wikimedia Commons: {meta['title']}",
        license_name=meta.get("license") or "Public domain",
        license_url=meta.get("license_url") or "",
        author=author,
        source_url=source_url,
        description=desc or title,
        source_datetime=strip_html(meta.get("datetime", ""))[:120],
        **(extra or {}),
    )


def make_documents(materials: list[dict]) -> None:
    from fpdf import FPDF

    font_dir = Path(r"C:\Windows\Fonts")
    regular = font_dir / "arial.ttf"
    bold = font_dir / "arialbd.ttf"
    if not regular.exists():
        raise SystemExit("Arial TTF not found for PDF generation")

    docs_dir = MATS / "documents"
    docs_dir.mkdir(parents=True, exist_ok=True)
    docs = [
        (
            "doc_akt_pdf",
            "Акт обследования поля № 14-У",
            "akt_obsledovaniya_pole.pdf",
            [
                "УЧЕБНЫЙ ДОКУМЕНТ · ДЕМОНСТРАЦИЯ KARDON",
                "Не является реальным документом хозяйства. Персональные данные отсутствуют.",
                "",
                "ОРГАНИЗАЦИЯ: Учебное хозяйство KARDON",
                "Документ: Акт обследования поля № 14-У",
                "Дата: 18 июня 2026 г.",
                "",
                "Поле: Северный клин (учебное), культура: пшеница яровая, площадь 42,5 га.",
                "Обследовано: 3 маршрутных точки, 12 фото, 2 растительных образца.",
                "Метод: визуальный осмотр и локальный анализ RGB-индексов KARDON.",
                "",
                "Результаты:",
                "1. Общая густота посевов удовлетворительная.",
                "2. Очаг пожелтения в северо-западной части 0,8 га — требуется осмотр.",
                "3. Признаков массового поражения листьев не выявлено.",
                "4. Рекомендована контрольная съёмка через 10–14 дней.",
                "",
                "Исполнитель: агроном (учебная запись)",
                "Проверил: руководитель практики (учебная запись)",
                "",
                "Учебный документ подготовлен для демонстрации OCR и поиска KARDON.",
            ],
        ),
        (
            "doc_otchet_pdf",
            "Отчёт агронома за июнь 2026",
            "otchet_agronoma.pdf",
            [
                "УЧЕБНЫЙ ДОКУМЕНТ · ДЕМОНСТРАЦИЯ KARDON",
                "ОРГАНИЗАЦИЯ: Учебное хозяйство KARDON",
                "Отчёт агронома за июнь 2026 г. (учебные данные)",
                "",
                "За период обследовано 4 поля общей площадью 95,0 га.",
                "Проведено 6 обследований, обработано 48 фотографий.",
                "Подтверждено 3 наблюдения, исправлено 1, ожидает проверки 2.",
                "",
                "Краткие выводы:",
                "- Картофель: признаки альтерниоза на листьях, требуется обработка.",
                "- Томат: единичные случаи бактериальной пятнистости.",
                "- Кукуруза: признаки ржавчины на южном участке.",
                "- Пшеница: контроль влажности и повторная съёмка.",
                "",
                "Экономика обследований: плановые затраты 48 000 руб., фактические 43 200 руб.",
                "Экономия времени на камеральной обработке — 38 часов (учебная оценка).",
                "",
                "Ответственный: главный агроном (учебная запись)",
            ],
        ),
        (
            "doc_pasport_pdf",
            "Паспорт поля «Северный клин»",
            "pasport_polya.pdf",
            [
                "УЧЕБНЫЙ ДОКУМЕНТ · ДЕМОНСТРАЦИЯ KARDON",
                "ПАСПОРТ ПОЛЯ (учебный)",
                "",
                "Название: Северный клин",
                "Хозяйство: Учебное хозяйство KARDON",
                "Кадастровый номер: отсутствует (учебный объект)",
                "Площадь: 42,5 га",
                "Культура: пшеница яровая, сорт учебный",
                "Сезон: 2026",
                "Почва: чернозём выщелоченный, тяжёлый суглинок",
                "Предшественник: картофель",
                "Рельеф: слабоволнистая равнина, уклон до 2 градусов",
                "",
                "История обследований:",
                "01.06.2026 — базовое обследование, 12 фото.",
                "15.06.2026 — контрольная съёмка, 10 фото.",
                "18.06.2026 — осмотр очага пожелтения.",
                "",
                "Примечание: паспорт создан для демонстрации работы KARDON.",
            ],
        ),
        (
            "doc_zhurnal_pdf",
            "Журнал полевых работ",
            "zhurnal_rabot.pdf",
            [
                "УЧЕБНЫЙ ДОКУМЕНТ · ДЕМОНСТРАЦИЯ KARDON",
                "ЖУРНАЛ ПОЛЕВЫХ РАБОТ (учебные записи)",
                "",
                "Дата       Поле          Работа                         Часы   Исполнитель",
                "02.06.2026 Северный клин  Выездное обследование          3,5    Агроном 1",
                "05.06.2026 Южный склон   Диагностика картофеля          2,0    Агроном 2",
                "09.06.2026 Огородный     Осмотр томатов                 1,5    Агроном 1",
                "12.06.2026 Восточный     Контроль кукурузы              2,5    Агроном 2",
                "15.06.2026 Северный клин  Повторная съёмка               3,0    Агроном 1",
                "18.06.2026 Северный клин  Осмотр очага пожелтения        1,5    Агроном 1",
                "",
                "Техника: опрыскиватель учебный, ТО проведено 10.06.2026.",
                "Замечания: после дождя 11.06.2026 перенесена обработка картофеля.",
            ],
        ),
        (
            "doc_lab_pdf",
            "Лабораторный протокол анализа листьев",
            "laboratorny_protokol.pdf",
            [
                "УЧЕБНЫЙ ДОКУМЕНТ · ДЕМОНСТРАЦИЯ KARDON",
                "ЛАБОРАТОРНЫЙ ПРОТОКОЛ № 7-У",
                "",
                "Образец: листья томата, 3 растения, 6 снимков.",
                "Условия: лабораторный фон, освещение 5200 К, масштаб 4 px/см (условно).",
                "Методы: цветовая морфометрия KARDON, ExG, доля хлороза и некроза.",
                "",
                "Результаты (средние по растениям):",
                "Видимая площадь листа: 18,4 кв. см",
                "Зелёная ткань: 82,1 %",
                "Хлороз: 9,4 %",
                "Некроз: 8,5 %",
                "Индекс зелёности: 0,21",
                "",
                "Вывод: признаки стресса средней степени; требуется повторный осмотр.",
                "Протокол не является медицинским или ветеринарным заключением.",
            ],
        ),
        (
            "doc_rashody_pdf",
            "Таблица расходов на обследования",
            "tablica_rashodov.pdf",
            [
                "УЧЕБНЫЙ ДОКУМЕНТ · ДЕМОНСТРАЦИЯ KARDON",
                "ТАБЛИЦА РАСХОДОВ (учебные допущения)",
                "",
                "Статья                          План, руб.    Факт, руб.",
                "Оплата труда агрономов         24000         21600",
                "Транспортные расходы           8000          7200",
                "Ручная обработка материалов    12000         10400",
                "Амортизация техники            4000          4000",
                "ИТОГО                          48000         43200",
                "",
                "Площадь обследований: 95,0 га.",
                "Стоимость на гектар: план 505 руб/га, факт 455 руб/га.",
                "Все значения приведены как учебный пример, не как бухгалтерский отчёт.",
            ],
        ),
    ]
    texts: dict[str, list[str]] = {}
    for mid, title, filename, lines in docs:
        pdf = FPDF()
        pdf.set_auto_page_break(auto=False)
        pdf.add_page()
        pdf.add_font("Arial", "", str(regular))
        pdf.add_font("Arial", "B", str(bold))
        pdf.set_fill_color(22, 25, 24)
        pdf.rect(0, 0, 210, 30, style="F")
        pdf.set_text_color(235, 229, 217)
        pdf.set_font("Arial", "B", 13)
        pdf.set_xy(16, 10)
        pdf.cell(178, 8, "KARDON · УЧЕБНЫЙ АРХИВ ДОКУМЕНТОВ")
        pdf.set_text_color(26, 30, 28)
        pdf.set_font("Arial", "B", 17)
        pdf.set_xy(16, 40)
        pdf.multi_cell(178, 8, title)
        pdf.set_font("Arial", "", 11)
        pdf.set_xy(16, 60)
        for line in lines[1:]:
            if line == "":
                pdf.ln(3)
            else:
                pdf.multi_cell(178, 6.2, line)
        pdf.set_text_color(120, 120, 110)
        pdf.set_font("Arial", "", 8)
        pdf.set_xy(16, 283)
        pdf.cell(178, 5, "Учебный документ KARDON. Не является реальным документом хозяйства.")
        dest = docs_dir / filename
        pdf.output(str(dest))
        texts[mid] = lines
        material(
            materials,
            mid=mid,
            title=title,
            category="documents",
            relative=f"documents/{filename}",
            source="KARDON generated educational document (synthetic, no real personal data)",
            license_name="CC0-1.0 (KARDON educational sample)",
            license_url="https://creativecommons.org/publicdomain/zero/1.0/",
            author="KARDON project",
            source_url="",
            description="Синтетический учебный документ для демонстрации импорта, OCR, поиска и отчётов.",
            kind="pdf",
        )

    font = ImageFont.truetype(str(regular), 26)
    font_small = ImageFont.truetype(str(regular), 17)
    scans = [
        ("doc_scan_akt_jpg", "scan_akt_obsledovaniya.jpg", "Акт обследования поля № 14-У (скан)", texts["doc_akt_pdf"]),
        ("doc_scan_zhurnal_jpg", "scan_zhurnal_rabot.jpg", "Журнал полевых работ (скан)", texts["doc_zhurnal_pdf"]),
    ]
    for mid, filename, title, lines in scans:
        page = Image.new("RGB", (1240, 1754), (247, 244, 235))
        draw = ImageDraw.Draw(page)
        draw.rectangle((70, 70, 1170, 1684), outline=(180, 176, 165), width=2)
        y = 110
        for index, line in enumerate(lines[:24]):
            f = font if index < 3 else font_small
            draw.text((100, y), line[:78], fill=(32, 34, 31), font=f)
            y += 46 if index < 3 else 32
        draw.rectangle((760, 1460, 1060, 1600), outline=(170, 90, 70), width=3)
        draw.text((785, 1480), "УЧЕБНЫЙ", fill=(170, 90, 70), font=font)
        draw.text((785, 1520), "ОБРАЗЕЦ", fill=(170, 90, 70), font=font)
        # realistic scan noise / slight skew
        page = page.rotate(-0.6, resample=Image.Resampling.BICUBIC, fillcolor=(247, 244, 235))
        px = np.asarray(page, dtype=np.float32)
        rng = np.random.default_rng(7)
        noise = rng.normal(0, 3.0, size=(px.shape[0], px.shape[1], 1))
        px = np.clip(px + noise, 0, 255).astype(np.uint8)
        image = Image.fromarray(px).filter(ImageFilter.GaussianBlur(0.25))
        dest = docs_dir / filename
        image.save(dest, "JPEG", quality=78, optimize=True)
        material(
            materials,
            mid=mid,
            title=title,
            category="documents",
            relative=f"documents/{filename}",
            source="KARDON generated educational document scan (synthetic, no real personal data)",
            license_name="CC0-1.0 (KARDON educational sample)",
            license_url="https://creativecommons.org/publicdomain/zero/1.0/",
            author="KARDON project",
            source_url="",
            description="Синтетический скан учебного документа для OCR и полнотекстового поиска.",
            kind="scan",
        )


def make_calibration_sheet(materials: list[dict]) -> None:
    dest = MATS / "biolab" / "calibration_sheet.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    width, height = 1200, 700
    image = Image.new("RGB", (width, height), (243, 240, 230))
    draw = ImageDraw.Draw(image)
    font_path = Path(r"C:\Windows\Fonts\arial.ttf")
    title_font = ImageFont.truetype(str(font_path), 30)
    small = ImageFont.truetype(str(font_path), 20)
    draw.text((50, 40), "УЧЕБНЫЙ КАЛИБРОВОЧНЫЙ ЛИСТ KARDON", fill=(28, 32, 28), font=title_font)
    draw.text((50, 90), "Синтетический пример. Не является физическим измерением.", fill=(90, 92, 84), font=small)
    draw.text((50, 130), "Линия 0–10 см: 400 px → 40 px/см. В BioLab укажите 40 в поле «px/см».", fill=(40, 48, 40), font=small)
    x0, y0, px_per_cm = 150, 280, 40
    draw.rectangle((x0 - 20, y0 - 70, x0 + px_per_cm * 10 + 20, y0 + 100), fill=(250, 248, 240), outline=(60, 64, 58), width=2)
    draw.line((x0, y0, x0 + px_per_cm * 10, y0), fill=(30, 34, 30), width=5)
    for cm in range(0, 11):
        x = x0 + cm * px_per_cm
        draw.line((x, y0 - (28 if cm % 5 == 0 else 16), x, y0 + 18), fill=(30, 34, 30), width=3)
        draw.text((x - 8, y0 + 26), str(cm), fill=(30, 34, 30), font=small)
    draw.text((x0 + px_per_cm * 10 + 40, y0 - 16), "10 см = 400 px", fill=(30, 34, 30), font=small)
    draw.text((50, 520), "Для реальных снимков положите линейку в плоскость листа и измерьте", fill=(70, 74, 66), font=small)
    draw.text((50, 552), "расстояние между двумя делениями в пикселях. Калибровка условна и", fill=(70, 74, 66), font=small)
    draw.text((50, 584), "зависит от высоты съёмки, ракурса и объектива.", fill=(70, 74, 66), font=small)
    image.save(dest, "PNG", optimize=True)
    material(
        materials,
        mid="biolab_calibration_sheet",
        title="Учебный калибровочный лист (10 см = 400 px)",
        category="biolab",
        relative="biolab/calibration_sheet.png",
        source="KARDON generated educational calibration sheet",
        license_name="CC0-1.0 (KARDON educational sample)",
        license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        author="KARDON project",
        source_url="",
        description="Синтетический пример калибровки px/см для морфометрии BioLab; не физическое измерение.",
        kind="calibration",
    )


def make_terrain(materials: list[dict]) -> None:
    dest = MATS / "terrain" / "field_surface_educational.ply"
    dest.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(11)
    nx, ny = 220, 170
    points = []
    for iy in range(ny):
        for ix in range(nx):
            x = ix / (nx - 1) * 120.0 + rng.normal(0, 0.22)
            y = iy / (ny - 1) * 90.0 + rng.normal(0, 0.22)
            z = (
                3.2
                + 2.4 * math.sin(x / 18.0) * math.cos(y / 22.0)
                + 1.6 * math.sin((x + y) / 13.0)
                + 0.45 * math.sin(y / 3.2)
                + rng.normal(0, 0.04)
            )
            # crop rows + elevation colouring
            row = 0.5 + 0.5 * math.sin(y * 1.9)
            z_norm = max(0.0, min(1.0, (z - 0.2) / 5.8))
            if row > 0.55 and z < 4.6:
                r, g, b = 70, 132 + int(40 * z_norm), 62
            elif z >= 4.6:
                r, g, b = 168, 142, 82
            else:
                r, g, b = 94, 104, 68
            points.append((x, y, z, r, g, b))
    header = (
        "ply\nformat binary_little_endian 1.0\n"
        f"element vertex {len(points)}\n"
        "property float x\nproperty float y\nproperty float z\n"
        "property uchar red\nproperty uchar green\nproperty uchar blue\n"
        "end_header\n"
    ).encode("ascii")
    import struct

    body = b"".join(struct.pack("<fffBBB", *p) for p in points)
    dest.write_bytes(header + body)
    material(
        materials,
        mid="terrain_surface",
        title="Учебная поверхность поля с рядками культур (PLY)",
        category="terrain",
        relative="terrain/field_surface_educational.ply",
        source="KARDON generated synthetic educational point cloud",
        license_name="CC0-1.0 (KARDON educational sample)",
        license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        author="KARDON project",
        source_url="",
        description="Синтетическое облако точек 120×90 м с рельефом и цветными рядками растений. Не LiDAR-съёмка.",
        kind="pointcloud",
        format="ply",
        points=len(points),
    )


def fetch_gromo(species: str, plant: int, day: int) -> Path:
    dest = GROMO_CACHE / f"{species}_p{plant}_d{day}.png"
    if dest.exists():
        return dest
    import requests

    GROMO_CACHE.mkdir(parents=True, exist_ok=True)
    url = (
        f"https://huggingface.co/datasets/MrigLabIITRopar/GroMo25/resolve/main/"
        f"{species}/p{plant}/d{day}/L1/{species}_p{plant}_d{day}_L1_0.png"
    )
    r = requests.get(url, headers={"User-Agent": UA}, timeout=120)
    r.raise_for_status()
    dest.write_bytes(r.content)
    return dest


def build_plants(materials: list[dict]) -> None:
    pd_root = ROOT / "data" / "agro" / "plantdoc" / "PlantDoc-Dataset-master"
    pv_root = ROOT / "data" / "agro" / "plantvillage"
    pd_manifest = json.loads((ROOT / "ml/datasets/plantdoc-clean.json").read_text(encoding="utf-8"))
    pv_manifest = json.loads((ROOT / "ml/datasets/plantvillage-clean.json").read_text(encoding="utf-8"))
    pd_files = {(f["path"], f["class"]): f for f in pd_manifest["files"]}

    field_selection = [
        ("plant_field_apple_scab", "Яблоня · парша (поле)", "test/Apple Scab Leaf/apples_apple-scab_01_zoom.jpg", "Apple Scab Leaf", "showcase", "Показательный пример: выраженные признаки парши."),
        ("plant_field_corn_rust", "Кукуруза · ржавчина (поле)", "test/Corn rust leaf/393.jpg", "Corn rust leaf", "showcase", "Выраженная ржавчина на листе кукурузы."),
        ("plant_field_tomato_early_blight", "Томат · ранняя пятнистость (поле)", "train/Tomato Early blight leaf/tomato_D2b-Early-blight---RPitblado_zoom.jpg", "Tomato Early blight leaf", "showcase", "Характерный некроз листа томата."),
        ("plant_field_potato_late_blight", "Картофель · фитофтороз (поле)", "train/Potato leaf late blight/lb7_l.jpg", "Potato leaf late blight", "showcase", "Полевой лист картофеля с признаками фитофтороза."),
        ("plant_field_pepper_spot", "Перец · пятнистость листьев (поле)", "test/Bell_pepper leaf spot/H5w92.jpg", "Bell_pepper leaf spot", "showcase", "Пятнистость сладкого перца."),
        ("plant_field_pepper_healthy", "Перец · лист без выраженных признаков (поле)", "test/Bell_pepper leaf/GREEN%20BELL%20PLANT%20YELLOW%20LEAF.JPG.jpg", "Bell_pepper leaf", "healthy", "Желтеющий лист перца; модель может трактовать как норму."),
        ("plant_field_grape_black_rot", "Виноград · чёрная гниль (поле)", "train/grape leaf black rot/Black_rot_on_grape_leaves5.jpg", "grape leaf black rot", "showcase", "Листья винограда с признаками чёрной гнили."),
        ("plant_field_grape_healthy", "Виноград · лист без выраженных признаков (поле)", "train/grape leaf/GrapeLeaf.jpg", "grape leaf", "healthy", "Здоровый лист винограда."),
        ("plant_field_potato_late_wrong", "Картофель · фитофтороз — сложный случай", "test/Potato leaf late blight/20090710-lateblight.jpg", "Potato leaf late blight", "hard", "Сложный ракурс: модель путает культуру и даёт низкую уверенность."),
        ("plant_field_tomato_bacterial_wrong", "Томат · бактериальная пятнистость — сложный случай", "train/Tomato leaf bacterial spot/Bacterial_spots562.jpg", "Tomato leaf bacterial spot", "hard", "Похожие пятна: модель может уверенно ошибиться с культурой."),
        ("plant_field_tomato_septoria_wrong", "Томат · септориоз — сложный случай", "train/Tomato Septoria leaf spot/septoria-leaf-spot-tomato-1.jpg", "Tomato Septoria leaf spot", "hard", "Септориоз vs бактериальная пятнистость — трудная пара классов."),
        ("plant_field_corn_gray_uncertain", "Кукуруза · серая пятнистость — неопределённый случай", "train/Corn Gray leaf spot/gray-leafspt-09-227x300.jpg", "Corn Gray leaf spot", "uncertain", "Небольшой фрагмент листа: уверенность модели невысокая."),
    ]
    for mid, title, rel, cls, role, note in field_selection:
        source_path = pd_root / rel
        if not source_path.exists():
            raise SystemExit(f"PlantDoc source missing: {source_path}")
        manifest_item = pd_files.get((rel, cls))
        dest = MATS / "plants" / f"{mid}.jpg"
        save_image(source_path, dest, max_side=1000, quality=84)
        material(
            materials,
            mid=mid,
            title=title,
            category="plants_field",
            relative=f"plants/{mid}.jpg",
            source=f"PlantDoc test (clean split) — {rel}",
            license_name="CC-BY-4.0",
            license_url="https://creativecommons.org/licenses/by/4.0/",
            author="PlantDoc dataset (pratikkayal/PlantDoc-Dataset), CC-BY-4.0",
            source_url="https://github.com/pratikkayal/PlantDoc-Dataset",
            description=note,
            true_class=cls,
            split="test",
            group=manifest_item.get("group") if manifest_item else "",
            dataset_path=rel,
            dataset_sha256=manifest_item.get("sha256") if manifest_item else "",
            role=role,
            model="plantdoc-efficientnet-b0-clean",
        )

    # Low-quality derived examples (clearly marked as degraded derivatives).
    derivations = [
        ("plant_field_low_quality_dark", "Низкое качество: тёмный размытый кадр (производный)", "plant_field_corn_rust", "Тёмный размытый фрагмент — учебное ухудшение исходного PlantDoc."),
        ("plant_field_low_quality_small", "Низкое качество: маленький кадр (производный)", "plant_field_tomato_early_blight", "Сильно уменьшенный кадр — учебное ухудшение исходного PlantDoc."),
    ]
    for mid, title, source_mid, note in derivations:
        src_path = MATS / f"plants/{source_mid}.jpg"
        with Image.open(src_path) as opened:
            im = opened.convert("RGB")
            if mid.endswith("dark"):
                im = im.resize((max(24, im.width // 14), max(24, im.height // 14)), Image.Resampling.BILINEAR)
                im = Image.eval(im, lambda value: int(value * 0.55)).filter(ImageFilter.GaussianBlur(1.4))
            else:
                im = im.resize((72, max(24, round(72 * im.height / im.width))), Image.Resampling.BILINEAR)
            im = im.resize((im.width * 4, im.height * 4), Image.Resampling.BILINEAR)
            dest = MATS / "plants" / f"{mid}.jpg"
            im.save(dest, "JPEG", quality=62)
        material(
            materials,
            mid=mid,
            title=title,
            category="plants_field",
            relative=f"plants/{mid}.jpg",
            source=f"Derived from PlantDoc clean test ({source_mid}) — educational degradation",
            license_name="CC-BY-4.0 (derivative of PlantDoc)",
            license_url="https://creativecommons.org/licenses/by/4.0/",
            author="PlantDoc dataset; degraded derivative by KARDON for quality-control demo",
            source_url="https://github.com/pratikkayal/PlantDoc-Dataset",
            description=note,
            true_class="degraded",
            split="test",
            role="low_quality",
            derived_from=source_mid,
            model="plantdoc-efficientnet-b0-clean",
        )

    lab_selection = [
        ("plant_lab_tomato_healthy", "Томат · здоровый лист (лаборатория)", "Tomato___healthy", "healthy", "Лабораторный снимок на однородном фоне."),
        ("plant_lab_tomato_early_blight", "Томат · ранняя пятнистость (лаборатория)", "Tomato___Early_blight", "showcase", "Лабораторный снимок с признаками альтернариоза."),
        ("plant_lab_potato_late_blight", "Картофель · фитофтороз (лаборатория)", "Potato___Late_blight", "showcase", "Лабораторный лист картофеля."),
        ("plant_lab_corn_rust", "Кукуруза · ржавчина (лаборатория)", "Corn_(maize)___Common_rust_", "showcase", "Лабораторный лист кукурузы."),
        ("plant_lab_apple_scab", "Яблоня · парша (лаборатория)", "Apple___Apple_scab", "showcase", "Лабораторный лист яблони."),
        ("plant_lab_grape_black_rot", "Виноград · чёрная гниль (лаборатория)", "Grape___Black_rot", "showcase", "Лабораторный лист винограда."),
        ("plant_lab_strawberry_scorch", "Земляника · ожог листьев (лаборатория)", "Strawberry___Leaf_scorch", "showcase", "Лабораторный лист земляники."),
        ("plant_lab_peach_bacterial_spot", "Персик · бактериальная пятнистость (лаборатория)", "Peach___Bacterial_spot", "hard", "Лабораторный лист персика; сходство с другими пятнистостями."),
    ]
    chosen_pv: set[str] = set()
    for mid, title, cls, role, note in lab_selection:
        candidates = [f for f in pv_manifest["files"] if f.get("class") == cls and f.get("split") == "test" and f["path"] not in chosen_pv]
        if not candidates:
            raise SystemExit(f"No PlantVillage clean test image for {cls}")
        item = sorted(candidates, key=lambda f: f["path"])[0]
        chosen_pv.add(item["path"])
        source_path = pv_root / item["path"]
        if not source_path.exists():
            raise SystemExit(f"PlantVillage source missing: {source_path}")
        dest = MATS / "plants" / f"{mid}.jpg"
        save_image(source_path, dest, max_side=640, quality=86)
        material(
            materials,
            mid=mid,
            title=title,
            category="plants_lab",
            relative=f"plants/{mid}.jpg",
            source=f"PlantVillage clean split (test) — {item['path']}",
            license_name="CC-BY-SA-3.0",
            license_url="https://creativecommons.org/licenses/by-sa/3.0/",
            author="PlantVillage dataset (mohanty/PlantVillage), CC-BY-SA-3.0",
            source_url="https://huggingface.co/datasets/mohanty/PlantVillage",
            description=note,
            true_class=cls,
            split="test",
            group=item.get("group", ""),
            dataset_path=item["path"],
            dataset_sha256=item.get("sha256", ""),
            role=role,
            model="plantvillage-mobilenetv3",
        )


def prepare_biolab_frame(src: Path, dest: Path) -> None:
    """Separate the plant from pot/soil for educational leaf morphometry.

    The source remains a real GroMo25 photograph; background pixels (pot,
    soil, cloth) are replaced with white using a colour mask while keeping
    the original crop, scale and plant positions.
    """
    with Image.open(src) as opened:
        image = opened.convert("RGB")
        if max(image.size) > 640:
            scale = 640 / max(image.size)
            image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
        arr = np.asarray(image, dtype=np.float32)
        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        green = (2 * g - r - b > 10.0) & (g > 28.0) & (g > r * 0.93) & (g > b * 1.0)
        yellow = (g > 60.0) & (r > 70.0) & (b < g * 0.72) & (r < g * 1.25) & (g > r * 0.78)
        mask = green | yellow
        dilated = Image.fromarray((mask * 255).astype(np.uint8), "L").filter(ImageFilter.MaxFilter(3))
        keep = np.asarray(dilated) > 0
        white = np.full_like(arr, 244.0)
        result = np.where(keep[..., None], arr, white)
        Image.fromarray(np.clip(result, 0, 255).astype(np.uint8)).save(dest, "JPEG", quality=88, optimize=True)


def build_biolab(materials: list[dict]) -> None:
    days = [1, 10, 20]
    dates = {1: "2026-05-01", 10: "2026-05-10", 20: "2026-05-20"}
    for species, title_prefix in (("wheat", "Пшеница"), ("radish", "Редис")):
        for plant in (1, 2, 3):
            for day in days:
                raw = fetch_gromo(species, plant, day)
                dest = MATS / "biolab" / f"{species}_p{plant}_d{day}.jpg"
                prepare_biolab_frame(raw, dest)
                material(
                    materials,
                    mid=f"biolab_{species}_p{plant}_d{day}",
                    title=f"{title_prefix} · растение {plant} · день {day}",
                    category="biolab",
                    relative=f"biolab/{species}_p{plant}_d{day}.jpg",
                    source=f"GroMo25 (MrigLabIITRopar/GroMo25), {species}/p{plant}/d{day}/L1 angle 0",
                    license_name="CC-BY-4.0",
                    license_url="https://creativecommons.org/licenses/by/4.0/",
                    author="MrigLab, IIT Ropar — GroMo25 (CC BY 4.0)",
                    source_url="https://huggingface.co/datasets/MrigLabIITRopar/GroMo25",
                    description=(
                        f"Реальное фото растения {title_prefix.lower()} из GroMo25 (день {day}); "
                        "фон отделён цветовой маской для учебной морфометрии без изменения кадрирования."
                    ),
                    preparation="Фон (горшок, почва, ткань) заменён белым цветовой маской; исходное фото GroMo25, кадрирование сохранено.",
                    species=species,
                    plant=plant,
                    day=day,
                    group=title_prefix,
                    captured_at=dates[day],
                    kind="photo",
                )


def build() -> dict:
    for sub in ("plants", "fire", "objects", "satellite", "vegetation", "biolab", "terrain", "documents"):
        (MATS / sub).mkdir(parents=True, exist_ok=True)
    materials: list[dict] = []

    # --- Wikimedia photo materials
    wiki_specs = [
        # objects
        ("objects_tractor_brittany", "Трактор на вспашке поля (Бретань)", "objects", "objects/tractor_brittany.jpg", "93596950", {"role": "hard", "model_output_note": "YOLOS-tiny не знает класса «трактор» и может отнести технику к truck; это ограничение COCO-классов."}),
        ("objects_combine_lexion", "Зерноуборочный комбайн Claas Lexion", "objects", "objects/combine_lexion.jpg", "128997010", {"role": "gallery", "model_output_note": "Сельхозтехника; детектор ограничен 6 гражданскими классами COCO."}),
        ("objects_truck_ebisu", "Ремонтная машина на улице Эбису", "objects", "objects/truck_ebisu.jpg", "130209675", {"role": "showcase"}),
        ("objects_bicycle_blvd", "Велосипедная улица, Альбукерке", "objects", "objects/bicycle_blvd.jpg", "153620696", {"role": "hard", "model_output_note": "На фото улица с велополосой; наличие велосипеда не гарантировано."}),
        ("objects_cow_pasture", "Корова на пастбище (Эренбах)", "objects", "objects/cow_pasture.jpg", "177885399", {"role": "out_of_scope", "model_output_note": "Животные не входят в 6 классов детектора — ожидается отсутствие находок."}),
        ("objects_traffic_bangui", "Уличное движение в Банги", "objects", "objects/traffic_bangui.jpg", "78051714", {"role": "showcase"}),
        ("objects_cars_1973", "Уличное движение и припаркованные автомобили (1973)", "objects", "objects/cars_1973.jpg", "17113408", {"role": "showcase"}),
        ("objects_trucks_road", "Два грузовика на узкой дороге", "objects", "objects/trucks_road.jpg", "196017245", {"role": "showcase"}),
        # fire
        ("fire_lick_night", "Ночной лесной пожар Lick Fire (Umatilla)", "fire", "fire/lick_fire_night.jpg", "107639709", {"role": "positive_fire", "expected": "fire"}),
        ("fire_forest_smoke", "Лесной пожар: столб дыма над холмом", "fire", "fire/forest_fire_smoke.jpg", "27833459", {"role": "positive_smoke", "expected": "smoke"}),
        ("fire_huge_smoke", "Крупный дым от лесного пожара (аэросъёмка)", "fire", "fire/huge_smoke.jpg", "24922654", {"role": "positive_smoke", "expected": "smoke"}),
        ("fire_lake_haze", "Озеро Луиз в дымке от лесных пожаров", "fire", "fire/lake_louise_haze.jpg", "195750570", {"role": "hard_haze", "expected": "uncertain", "model_output_note": "Дымка без видимого очага: возможна ошибка или неопределённый результат."}),
        ("fire_forest_waterfall", "Лесной водопад (отрицательный пример)", "fire", "fire/forest_waterfall_negative.jpg", "84431082", {"role": "negative", "expected": "none"}),
        # vegetation / fire negative
        ("veg_wheat_armenia", "Пшеничное поле, Армения", "vegetation", "vegetation/wheat_armenia.jpg", "146416936", {"role": "showcase", "fire_role": "negative", "expected_fire": "none"}),
        ("veg_wheat_tree", "Пшеничное поле с примесью ромашки (Рёэ)", "vegetation", "vegetation/wheat_tree.jpg", "88955003", {"role": "showcase", "expected_fire": "none"}),
        ("veg_potato_field", "Картофельное поле крупным планом", "vegetation", "vegetation/potato_field.jpg", "85571242", {"role": "showcase"}),
        ("veg_corn_field", "Кукурузное поле на фоне гор", "vegetation", "vegetation/corn_field.jpg", "14358", {"role": "showcase"}),
        ("veg_cotton_drought", "Хлопковое поле в условиях засухи (Техас)", "vegetation", "vegetation/cotton_drought.jpg", "167910214", {"role": "stress_example", "model_output_note": "Сухая почва и стресс растительности; RGB-индексы зависят от освещения и камеры."}),
        # satellite
        ("sat_kansas_crops", "Landsat: сельхозугодья Канзаса, центр-пивот", "satellite", "satellite/landsat_kansas_crops.jpg", "174511214", {"role": "showcase", "sensor": "Landsat", "acquired": "2025 (публикация NASA)", "location": "Kansas, USA"}),
        ("sat_taiwan_mosaic", "Landsat 9 OLI-2: сельскохозяйственная мозаика Тайваня", "satellite", "satellite/landsat_taiwan_mosaic.jpg", "196586222", {"role": "showcase", "sensor": "Landsat 9 OLI-2", "acquired": "2026-03-18", "location": "Yunlin County, Taiwan"}),
        ("sat_saudi_fields", "Landsat: поля Саудовской Аравии", "satellite", "satellite/landsat_saudi_fields.jpg", "51485257", {"role": "showcase", "sensor": "Landsat", "acquired": "2013 (NASA Earth Observatory)", "location": "Saudi Arabia"}),
        ("sat_crop_rotation", "Landsat: севооборот на полях США", "satellite", "satellite/landsat_crop_rotation.jpg", "175705403", {"role": "showcase", "sensor": "Landsat / USDA NASS", "acquired": "2021 (NASA Earth Observatory)", "location": "USA"}),
    ]
    for mid, title, category, rel, pageid, extra in wiki_specs:
        wiki_material(materials, mid, title, category, rel, pageid, extra)

    # Existing repository CC0 object photo (Porlamar) — good dense example.
    existing = ROOT / "frontend" / "public" / "media" / "objects-street.webp"
    dest = MATS / "objects" / "porlamar_street.webp"
    dest.write_bytes(existing.read_bytes())
    material(
        materials,
        mid="objects_porlamar_street",
        title="Улица в Порламаре: пешеходы, автомобили, мотоцикл",
        category="objects",
        relative="objects/porlamar_street.webp",
        source="Wikimedia Commons: Traffic and pedestrians on Calle Velásquez near Catedral San Nicolás de Bari in Porlamar, Venezuela",
        license_name="CC0-1.0",
        license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        author="Wilfredo Rodríguez (Wilfredor)",
        source_url="https://commons.wikimedia.org/wiki/File:Traffic_and_pedestrians_on_Calle_Vel%C3%A1squez_near_Catedral_San_Nicol%C3%A1s_de_Bari_in_Porlamar,_Venezuela.jpg",
        description="Городская улица с пешеходами и транспортом; стандартный гражданский кадр детектора YOLOS-tiny.",
        role="showcase",
    )

    build_plants(materials)
    build_biolab(materials)
    make_documents(materials)
    make_calibration_sheet(materials)
    make_terrain(materials)

    by_cat: dict[str, list[dict]] = {}
    for item in materials:
        by_cat.setdefault(item["category"], []).append(item)
    ids = {m["id"] for m in materials}

    def mats(*wanted: str) -> list[dict]:
        out = []
        for mid in wanted:
            if mid not in ids:
                raise SystemExit(f"Unknown material id {mid}")
            m = next(x for x in materials if x["id"] == mid)
            out.append({"id": mid, "role": m.get("role", "material"), "title": m["title"], "note": m.get("model_output_note") or m.get("description", "")})
        return out

    scenarios = [
        {
            "id": "farm",
            "title": "Учебное хозяйство KARDON",
            "tagline": "Четыре поля, история обследований, экономика, задачи и отчёты",
            "category": "Агрохозяйство",
            "description": "Целостный учебный профиль: пшеница, картофель, томаты и кукуруза, паспорта полей, наблюдения диагностики, подтверждения и исправления, техника, план работ и отчёты. Все данные изолированы в демонстрационном профиле и помечены как учебные.",
            "models": ["plantdoc-efficientnet-b0-clean", "rgb-vegetation-indices"],
            "materials": [],
            "capabilities": ["Поля и паспорта", "Диагностика листьев", "Очередь проверки", "Экономика", "Задачи", "Отчёты"],
            "offline": True,
            "featured": True,
            "workspace": "overview",
        },
        {
            "id": "objects",
            "title": "Компьютерное зрение: гражданские объекты",
            "tagline": "YOLOS-tiny на обычных статических фотографиях",
            "category": "Компьютерное зрение",
            "description": "Реальный локальный детектор YOLOS-tiny (COCO, 6 гражданских классов: человек, автомобиль, грузовик, автобус, мотоцикл, велосипед). Показаны типичные кадры, сельхозтехника и честные ограничения: трактор может быть принят за грузовик, животные и растения вне области классов.",
            "models": ["hustvl/yolos-tiny"],
            "materials": mats(
                "objects_porlamar_street", "objects_traffic_bangui", "objects_cars_1973",
                "objects_truck_ebisu", "objects_trucks_road", "objects_combine_lexion",
                "objects_tractor_brittany", "objects_bicycle_blvd", "objects_cow_pasture",
            ),
            "capabilities": ["Рамки объектов", "Классы и уверенность", "Время анализа", "Ограничения классов"],
            "offline": True,
        },
        {
            "id": "fire",
            "title": "Пожары и дым: экологический анализ",
            "tagline": "PyroVision RexNet · ViT fire/smoke · RetinaNet",
            "category": "Экология",
            "description": "Положительные, отрицательные и сложные кадры: ночной пожар, дым над лесом, дымка над озером, водопад и пшеничное поле. Три независимые локальные модели; результат не является сертифицированным противопожарным оборудованием.",
            "models": ["pyronear/rexnet1_0x", "shawnmichael/vit-base-fire-smoke-detection-v6", "kardon/fire-smoke-retinanet"],
            "materials": mats(
                "fire_lick_night", "fire_forest_smoke", "fire_huge_smoke",
                "fire_lake_haze", "fire_forest_waterfall", "veg_wheat_armenia",
            ),
            "capabilities": ["Класс wildfire", "4-классовый fire/smoke", "Рамки RetinaNet", "Сложные случаи"],
            "offline": True,
        },
        {
            "id": "plants",
            "title": "Диагностика растений",
            "tagline": "Полевая EfficientNet-B0 Clean и лабораторная MobileNetV3",
            "category": "Агрономия",
            "description": "Показательные, здоровые, сложные и низкокачественные снимки из очищенных тестовых сплитов PlantDoc и PlantVillage. Модель, русское название класса, калиброванная уверенность, качество кадра, Evidence и обязательная проверка специалистом; личный и пакетный анализ.",
            "models": ["plantdoc-efficientnet-b0-clean", "plantvillage-mobilenetv3"],
            "materials": mats(
                "plant_field_apple_scab", "plant_field_corn_rust", "plant_field_tomato_early_blight",
                "plant_field_potato_late_blight", "plant_field_pepper_spot", "plant_field_pepper_healthy",
                "plant_field_grape_black_rot", "plant_field_grape_healthy", "plant_field_potato_late_wrong",
                "plant_field_tomato_bacterial_wrong", "plant_field_tomato_septoria_wrong",
                "plant_field_corn_gray_uncertain", "plant_field_low_quality_dark", "plant_field_low_quality_small",
                "plant_lab_tomato_healthy", "plant_lab_tomato_early_blight", "plant_lab_potato_late_blight",
                "plant_lab_corn_rust", "plant_lab_apple_scab", "plant_lab_grape_black_rot",
                "plant_lab_strawberry_scorch", "plant_lab_peach_bacterial_spot",
            ),
            "capabilities": ["Полевая модель", "Лабораторная модель", "Пакетный анализ", "Evidence", "Подтверждение и исправление"],
            "offline": True,
        },
        {
            "id": "satellite",
            "title": "Спутниковая аналитика",
            "tagline": "Локальные снимки Landsat с метаданными и сравнением",
            "category": "Данные",
            "description": "Открытые снимки Landsat (NASA/USGS, public domain) сельскохозяйственных угодий: Канзас, Тайвань, Саудовская Аравия, севооборот в США. Локальная библиотека работает офлайн; онлайн-подложка карты необязательна.",
            "models": [],
            "materials": mats("sat_kansas_crops", "sat_taiwan_mosaic", "sat_saudi_fields", "sat_crop_rotation"),
            "capabilities": ["Локальный импорт", "Метаданные", "Сравнение снимков", "Офлайн-просмотр"],
            "offline": True,
        },
        {
            "id": "vegetation",
            "title": "Аналитика растительности по RGB",
            "tagline": "ExG · VARI · GLI и маска видимой растительности",
            "category": "Агрономия",
            "description": "Реальный расчёт RGB-индексов и доли видимой растительности на разных снимках: зелёная пшеница, картофель, кукуруза, засушливое поле. Это не NDVI и не мультиспектральные данные; сравнение ограничено освещением, камерой и ракурсом.",
            "models": ["rgb-vegetation-indices"],
            "materials": mats("veg_wheat_armenia", "veg_wheat_tree", "veg_potato_field", "veg_corn_field", "veg_cotton_drought"),
            "capabilities": ["ExG/VARI/GLI", "Маска", "Доля растительности", "Ограничения сопоставимости"],
            "offline": True,
        },
        {
            "id": "terrain",
            "title": "LiDAR и 3D-просмотр",
            "tagline": "Интерактивное облако точек и учебная поверхность поля",
            "category": "3D",
            "description": "Встроенная учебная синтетическая поверхность поля с рядками культур (PLY, 37 400 точек, явно помечена как учебная). Просмотр, вращение, масштабирование, раскраска по высоте/интенсивности/цвету файла; поддерживаются LAS/LAZ/PLY/OBJ/GLB/GLTF.",
            "models": [],
            "materials": mats("terrain_surface"),
            "capabilities": ["Импорт PLY", "3D-просмотр", "Раскраска", "Метаданные"],
            "offline": True,
        },
        {
            "id": "biolab",
            "title": "BioLab: рост пшеницы и редиса",
            "tagline": "Учебный научный эксперимент с повторными измерениями",
            "category": "Наука",
            "description": "Реальные фотографии GroMo25 (CC BY 4.0): две группы (пшеница и редис), по три независимых растения, дни 1/10/20. Морфометрия, маски, ExG, площадь, доверительные интервалы, Welch t-test, Манна — Уитни, поправка Холма, g Хеджеса, корреляции и PCA 2D/3D. Наблюдательное учебное сравнение, не доказательство эффективности препарата.",
            "models": ["biolab-rgb-morphometry"],
            "materials": mats("biolab_calibration_sheet") + [
                {"id": f"biolab_{sp}_p{p}_d{d}", "role": "observation", "title": f"{'Пшеница' if sp == 'wheat' else 'Редис'} · p{p} · день {d}",
                 "note": f"группа={'wheat' if sp=='wheat' else 'radish'}, plant={p}, day={d}"}
                for sp in ("wheat", "radish") for p in (1, 2, 3) for d in (1, 10, 20)
            ],
            "capabilities": ["Морфометрия", "Маски и overlay", "Динамика и 95% ДИ", "Welch/Манн — Уитни/Холм", "Корреляции", "PCA 2D/3D"],
            "offline": True,
        },
        {
            "id": "economics",
            "title": "Экономика обследований",
            "tagline": "Водопад затрат, план/факт, сценарии и чувствительность",
            "category": "Агрохозяйство",
            "description": "Учебные допущения по четырём полям: стоимость обследований, трудозатраты, ручная обработка, план/факт, сценарии потенциальных потерь, сравнение полей, тепловая карта и 3D-поверхность чувствительности. Изменение параметров пересчитывает экономику; это не бухгалтерский факт и не гарантия окупаемости.",
            "models": [],
            "materials": [],
            "capabilities": ["Waterfall", "План/факт", "Структура затрат", "Сравнение полей", "3D-чувствительность", "PDF/CSV"],
            "offline": True,
            "workspace": "field-economics",
        },
        {
            "id": "ocr",
            "title": "OCR и документы",
            "tagline": "Русскоязычные PDF и сканы, поиск и отчёты без Ollama",
            "category": "Документы",
            "description": "Шесть учебных PDF и два скана: акт обследования, отчёт агронома, паспорт поля, журнал работ, лабораторный протокол, таблица расходов. Реальное OCR RapidOCR/PP-OCRv5 Cyrillic, извлечение реквизитов, полнотекстовый поиск FTS и отчёт по документу.",
            "models": ["rapidocr/pp-ocrv5-cyrillic"],
            "materials": mats("doc_akt_pdf", "doc_otchet_pdf", "doc_pasport_pdf", "doc_zhurnal_pdf", "doc_lab_pdf", "doc_rashody_pdf", "doc_scan_akt_jpg", "doc_scan_zhurnal_jpg"),
            "capabilities": ["Импорт PDF/сканов", "Реальное OCR", "Реквизиты", "Поиск", "Отчёт"],
            "offline": True,
        },
        {
            "id": "evidence",
            "title": "Evidence и Learning",
            "tagline": "Проверка прогноза, исправление, история и экспорт разметки",
            "category": "Наука",
            "description": "Отдельный сценарий проверяемости: прогноз модели, качество кадра, калиброванная уверенность, ограничения, подтверждение или исправление специалистом, история проверки, создание задачи и экспорт исправленной разметки. Учебные исправления хранятся отдельно и не обучают production-модели автоматически.",
            "models": ["plantdoc-efficientnet-b0-clean"],
            "materials": mats("plant_field_tomato_bacterial_wrong", "plant_field_potato_late_wrong", "plant_field_corn_gray_uncertain"),
            "capabilities": ["Прогноз и Evidence", "Подтверждение/исправление", "История", "Задача", "Экспорт разметки"],
            "offline": True,
        },
        {
            "id": "ops",
            "title": "Задачи, план работ и техника",
            "tagline": "Связанные задачи, план обработки и журнал ТО",
            "category": "Агрохозяйство",
            "description": "Учебные задачи по полям, план работ с утверждением, справочник техники и обслуживания, предпросмотр формата обмена с 1С без имитации подключения реальной системы и без управления техникой.",
            "models": [],
            "materials": [],
            "capabilities": ["Задачи", "План и утверждение", "Техника и ТО", "Формат обмена 1С", "Сводка"],
            "offline": True,
            "workspace": "plan",
        },
        {
            "id": "reports",
            "title": "Отчётность",
            "tagline": "Поле, обследование, BioLab, экономика и подтверждённые наблюдения",
            "category": "Документы",
            "description": "Отчёты формируются существующим движком KARDON: поле, период/обследование, BioLab, экономика, подтверждённые наблюдения, планы и сводка хозяйства; графики KARDON Charts в светлой теме PDF; проверка подписи отчёта там, где она доступна.",
            "models": [],
            "materials": [],
            "capabilities": ["PDF-отчёты", "Графики", "Подпись/проверка", "Экспорт"],
            "offline": True,
            "workspace": "reports",
        },
    ]

    versions = {
        "version": "2.0.1",
        "schema": "kardon.demo-pack/1",
        "title": "KARDON Demo Experience",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "profile": {
            "id": "kardon-educational-farm",
            "name": "Учебное хозяйство KARDON",
            "isolation": "Отдельный каталог demo-profile и отдельная БД; реальные данные пользователя не затрагиваются.",
            "disclaimer": "Все демонстрационные материалы — учебные. Не являются полевыми испытаниями, данными клиента, диагнозом или сертифицированным противопожарным оборудованием.",
        },
        "materials": materials,
        "scenarios": scenarios,
        "presentations": [
            {
                "id": "quick",
                "title": "Быстрая демонстрация",
                "minutes": 3,
                "description": "Обзор хозяйства, анализ растения, проверяемость, экономический график и отчёт.",
                "steps": [
                    {"scenario": "farm", "tab": "overview", "title": "Обзор учебного хозяйства", "hint": "Четыре поля, наблюдения и очередь проверки."},
                    {"scenario": "plants", "material": "plant_field_tomato_early_blight", "title": "Анализ растения", "hint": "Полевая модель на реальном фото PlantDoc."},
                    {"scenario": "evidence", "material": "plant_field_tomato_bacterial_wrong", "title": "Проверяемость результата", "hint": "Уверенность, ограничения и исправление специалистом."},
                    {"scenario": "economics", "title": "Экономический график", "hint": "Водопад затрат и сценарии по учебным допущениям."},
                    {"scenario": "reports", "title": "Формирование отчёта", "hint": "PDF существующим движком KARDON."},
                ],
            },
            {
                "id": "full",
                "title": "Полная демонстрация",
                "minutes": 10,
                "description": "Компьютерное зрение, экология, растения, поля, спутник, 3D, BioLab, экономика, OCR и отчёты.",
                "steps": [
                    {"scenario": "objects", "title": "Компьютерное зрение", "hint": "YOLOS-tiny на обычных фотографиях."},
                    {"scenario": "fire", "title": "Экологический анализ", "hint": "Три модели огня и дыма."},
                    {"scenario": "plants", "title": "Диагностика растений", "hint": "Полевая и лабораторная модели."},
                    {"scenario": "farm", "tab": "fields", "title": "Поля и история", "hint": "Паспорта, наблюдения и динамика."},
                    {"scenario": "satellite", "title": "Спутниковые материалы", "hint": "Локальные снимки Landsat."},
                    {"scenario": "terrain", "title": "3D и облако точек", "hint": "Учебная поверхность поля."},
                    {"scenario": "biolab", "title": "BioLab", "hint": "Пшеница и редис: морфометрия и статистика."},
                    {"scenario": "economics", "title": "Экономика", "hint": "Водопад, тепловая карта, 3D."},
                    {"scenario": "ocr", "title": "OCR и документы", "hint": "Распознавание учебных PDF и сканов."},
                    {"scenario": "reports", "title": "Отчёты", "hint": "Формирование и проверка подписи."},
                ],
            },
            {
                "id": "science",
                "title": "Научная демонстрация",
                "minutes": 7,
                "description": "Эксперимент BioLab, морфометрия, статистика, графики, Evidence и воспроизводимость.",
                "steps": [
                    {"scenario": "biolab", "title": "Эксперимент BioLab", "hint": "Две группы, повторные измерения, 3 растения на группу."},
                    {"scenario": "biolab", "stage": "morphometry", "title": "Морфометрия и маски", "hint": "Overlay реально вычисленных масок."},
                    {"scenario": "biolab", "stage": "stats", "title": "Статистика", "hint": "Welch, Манна — Уитни, поправка Холма, g Хеджеса."},
                    {"scenario": "biolab", "stage": "charts", "title": "Графики", "hint": "Динамика, доверительные интервалы, forest plot, PCA."},
                    {"scenario": "evidence", "title": "Evidence", "hint": "Проверка прогноза и исправление."},
                    {"scenario": "reports", "tab": "biolab", "title": "Воспроизводимость", "hint": "protocol.json, CSV и научный PDF-отчёт."},
                ],
            },
        ],
    }
    manifest_path = PACK / "manifest.json"
    manifest_path.write_text(json.dumps(versions, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(m["bytes"] for m in materials)
    print(f"materials={len(materials)} bytes={total} ({total/1048576:.2f} MiB) scenarios={len(scenarios)}")
    return versions


if __name__ == "__main__":
    build()
