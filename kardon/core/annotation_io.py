"""Обмен разметкой KARDON с внешними инструментами.

Поддержаны форматы COCO JSON, YOLO TXT, CVAT for images XML и Label Studio
JSON. KARDON хранит нормализованные координаты (0…1), внешние форматы —
пиксели или нормализованные центры, поэтому конвертация выполняется здесь.

Текстовые пометки и линии переносятся частично: COCO и YOLO описывают только
прямоугольники, поэтому такие пометки пропускаются с явным счётчиком.
"""

from __future__ import annotations

import json
import uuid
import xml.etree.ElementTree as ET

SUPPORTED = ("coco", "yolo", "cvat", "label-studio")
LABEL_FALLBACK = "object"


def _number(value, fallback: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return round(max(low, min(high, value)), 6)


def _dimensions(payload: dict, width: int, height: int) -> tuple[int, int]:
    return int(payload.get("width") or width or 0), int(payload.get("height") or height or 0)


def _label(shape: dict, index: int) -> str:
    value = str(shape.get("label") or shape.get("category") or "").strip()
    return value[:80] or f"{LABEL_FALLBACK}-{index + 1}"


def _color(shape: dict) -> str:
    value = str(shape.get("color") or "#f2b84b")
    return value if value.startswith("#") and len(value) in {4, 7, 9} else "#f2b84b"


def summarize(payload: dict) -> dict:
    shapes = payload.get("shapes") or []
    counts: dict[str, int] = {}
    for shape in shapes:
        key = str(shape.get("type") or "unknown")
        counts[key] = counts.get(key, 0) + 1
    return {
        "shapes": len(shapes),
        "rects": counts.get("rect", 0),
        "lines": counts.get("line", 0),
        "texts": counts.get("text", 0),
    }


def export_payload(fmt: str, payload: dict, *, image_name: str = "image.jpg",
                   width: int = 0, height: int = 0) -> dict:
    """Вернуть {filename: content} для выбранного формата."""
    fmt = str(fmt or "").lower()
    if fmt not in SUPPORTED:
        raise ValueError(f"Неизвестный формат: {fmt}")
    img_w, img_h = _dimensions(payload, width, height)
    shapes = payload.get("shapes") or []
    rects = [shape for shape in shapes if shape.get("type") == "rect"]

    if fmt == "coco":
        categories: dict[str, int] = {}
        annotations = []
        for index, shape in enumerate(rects):
            label = _label(shape, index)
            category_id = categories.setdefault(label, len(categories) + 1)
            box_w = _clamp(_number(shape.get("w"))) * img_w
            box_h = _clamp(_number(shape.get("h"))) * img_h
            annotations.append(
                {
                    "id": index + 1,
                    "image_id": 1,
                    "category_id": category_id,
                    "bbox": [
                        round(_clamp(_number(shape.get("x"))) * img_w, 2),
                        round(_clamp(_number(shape.get("y"))) * img_h, 2),
                        round(box_w, 2),
                        round(box_h, 2),
                    ],
                    "area": round(box_w * box_h, 2),
                    "iscrowd": 0,
                }
            )
        document = {
            "info": {"description": "KARDON annotation export", "version": "1.0"},
            "images": [{"id": 1, "file_name": image_name, "width": img_w, "height": img_h}],
            "annotations": annotations,
            "categories": [{"id": value, "name": name, "supercategory": "kardon"} for name, value in categories.items()],
        }
        return {"annotations.coco.json": json.dumps(document, ensure_ascii=False, indent=2)}

    if fmt == "yolo":
        labels = [_label(shape, index) for index, shape in enumerate(rects)]
        unique: list[str] = []
        for label in labels:
            if label not in unique:
                unique.append(label)
        lines = []
        for shape, label in zip(rects, labels):
            box_w = _clamp(_number(shape.get("w")))
            box_h = _clamp(_number(shape.get("h")))
            center_x = _clamp(_number(shape.get("x"))) + box_w / 2
            center_y = _clamp(_number(shape.get("y"))) + box_h / 2
            lines.append(
                f"{unique.index(label)} {center_x:.6f} {center_y:.6f} {box_w:.6f} {box_h:.6f}"
            )
        stem = image_name.rsplit(".", 1)[0] or "image"
        return {
            f"labels/{stem}.txt": "\n".join(lines) + ("\n" if lines else ""),
            "classes.txt": "\n".join(unique) + ("\n" if unique else ""),
        }

    if fmt == "cvat":
        root = ET.Element("annotations")
        ET.SubElement(root, "version").text = "1.1"
        image = ET.SubElement(root, "image", {"id": "0", "name": image_name, "width": str(img_w), "height": str(img_h)})
        for index, shape in enumerate(shapes):
            label = _label(shape, index)
            if shape.get("type") == "rect":
                x, y = _clamp(_number(shape.get("x"))) * img_w, _clamp(_number(shape.get("y"))) * img_h
                w, h = _clamp(_number(shape.get("w"))) * img_w, _clamp(_number(shape.get("h"))) * img_h
                ET.SubElement(
                    image,
                    "box",
                    {
                        "label": label,
                        "source": "manual",
                        "occluded": "0",
                        "xtl": f"{x:.2f}",
                        "ytl": f"{y:.2f}",
                        "xbr": f"{x + w:.2f}",
                        "ybr": f"{y + h:.2f}",
                        "z_order": "0",
                    },
                )
            elif shape.get("type") == "line":
                points = " ".join(
                    f"{_clamp(_number(shape.get(axis))) * (img_w if axis.startswith('x') else img_h):.2f}"
                    for axis in ("x1", "y1", "x2", "y2")
                )
                ET.SubElement(
                    image,
                    "polyline",
                    {"label": label, "source": "manual", "occluded": "0", "points": points, "z_order": "0"},
                )
        ET.indent(root)
        return {"annotations.xml": ET.tostring(root, encoding="unicode")}

    tasks = []
    for index, shape in enumerate(shapes):
        label = _label(shape, index)
        if shape.get("type") == "rect":
            value = {
                "x": round(_clamp(_number(shape.get("x"))) * 100, 3),
                "y": round(_clamp(_number(shape.get("y"))) * 100, 3),
                "width": round(_clamp(_number(shape.get("w"))) * 100, 3),
                "height": round(_clamp(_number(shape.get("h"))) * 100, 3),
                "rotation": 0,
                "rectanglelabels": [label],
            }
            kind = "rectanglelabels"
        elif shape.get("type") == "text":
            value = {
                "x": round(_clamp(_number(shape.get("x"))) * 100, 3),
                "y": round(_clamp(_number(shape.get("y"))) * 100, 3),
                "width": 20,
                "height": 5,
                "text": [" ".join(str(shape.get("text") or "").split())[:500]],
            }
            kind = "textarea"
        else:
            continue
        tasks.append(
            {
                "id": index + 1,
                "data": {"image": "/data/local-files/?d=" + image_name},
                "annotations": [
                    {
                        "id": index + 1,
                        "result": [
                            {
                                "id": uuid.uuid4().hex[:8],
                                "type": kind,
                                "from_name": "label" if kind == "rectanglelabels" else "note",
                                "to_name": "image",
                                "original_width": img_w,
                                "original_height": img_h,
                                "image_rotation": 0,
                                "value": value,
                            }
                        ],
                    }
                ],
            }
        )
    return {"label-studio.json": json.dumps(tasks, ensure_ascii=False, indent=2)}


def _rect(x: float, y: float, w: float, h: float, label: str) -> dict:
    return {
        "id": uuid.uuid4().hex[:10],
        "type": "rect",
        "x": _clamp(x),
        "y": _clamp(y),
        "w": _clamp(w),
        "h": _clamp(h),
        "color": "#f2b84b",
        "width": 3,
        "label": str(label or LABEL_FALLBACK)[:80],
    }


def import_payload(fmt: str, data: str | bytes, *, width: int = 0, height: int = 0) -> dict:
    fmt = str(fmt or "").lower()
    if fmt not in SUPPORTED:
        raise ValueError(f"Неизвестный формат: {fmt}")
    text = data.decode("utf-8-sig") if isinstance(data, bytes) else str(data)
    shapes: list[dict] = []
    notes: list[str] = []
    img_w, img_h = int(width or 0), int(height or 0)

    if fmt == "coco":
        document = json.loads(text)
        image = (document.get("images") or [{}])[0]
        img_w = int(image.get("width") or img_w)
        img_h = int(image.get("height") or img_h)
        names = {item.get("id"): item.get("name", "") for item in document.get("categories") or []}
        for item in document.get("annotations") or []:
            bbox = item.get("bbox") or [0, 0, 0, 0]
            if img_w <= 0 or img_h <= 0:
                raise ValueError("В COCO нет размеров изображения.")
            shapes.append(
                _rect(bbox[0] / img_w, bbox[1] / img_h, bbox[2] / img_w, bbox[3] / img_h, names.get(item.get("category_id"), ""))
            )

    elif fmt == "yolo":
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if img_w <= 0 or img_h <= 0:
            raise ValueError("Для YOLO нужны ширина и высота изображения.")
        for index, line in enumerate(lines):
            parts = line.split()
            if len(parts) < 5:
                notes.append(f"строка {index + 1} пропущена")
                continue
            _, cx, cy, bw, bh = parts[:5]
            w, h = float(bw), float(bh)
            shapes.append(_rect(float(cx) - w / 2, float(cy) - h / 2, w, h, f"class {parts[0]}"))

    elif fmt == "cvat":
        root = ET.fromstring(text)
        image = root.find("image")
        if image is not None:
            img_w = int(image.get("width") or img_w)
            img_h = int(image.get("height") or img_h)
        if img_w <= 0 or img_h <= 0:
            raise ValueError("В CVAT XML нет размеров изображения.")
        for element in root.iter():
            if element.tag == "box":
                x, y = float(element.get("xtl", 0)), float(element.get("ytl", 0))
                x2, y2 = float(element.get("xbr", 0)), float(element.get("ybr", 0))
                shapes.append(_rect(x / img_w, y / img_h, (x2 - x) / img_w, (y2 - y) / img_h, element.get("label", "")))
            elif element.tag == "polygon":
                points = [float(value) for value in (element.get("points") or "").replace(";", " ").split()]
                if len(points) >= 4:
                    xs, ys = points[0::2], points[1::2]
                    x, y = min(xs), min(ys)
                    shapes.append(_rect(x / img_w, y / img_h, (max(xs) - x) / img_w, (max(ys) - y) / img_h, element.get("label", "")))
                    notes.append("полигон сведён к прямоугольнику")

    else:
        document = json.loads(text)
        tasks = document if isinstance(document, list) else [document]
        for task in tasks:
            for annotation in task.get("annotations") or []:
                for result in annotation.get("result") or []:
                    value = result.get("value") or {}
                    item_w = int(result.get("original_width") or img_w or 0)
                    item_h = int(result.get("original_height") or img_h or 0)
                    img_w, img_h = item_w or img_w, item_h or img_h
                    if result.get("type") == "rectanglelabels":
                        labels = value.get("rectanglelabels") or [LABEL_FALLBACK]
                        shapes.append(
                            _rect(
                                _number(value.get("x")) / 100,
                                _number(value.get("y")) / 100,
                                _number(value.get("width")) / 100,
                                _number(value.get("height")) / 100,
                                labels[0] if labels else LABEL_FALLBACK,
                            )
                        )
                    elif result.get("type") == "textarea":
                        text_value = " ".join(value.get("text") or [""])
                        if text_value.strip():
                            shapes.append(
                                {
                                    "id": uuid.uuid4().hex[:10],
                                    "type": "text",
                                    "x": _clamp(_number(value.get("x")) / 100),
                                    "y": _clamp(_number(value.get("y")) / 100),
                                    "text": text_value[:500],
                                    "color": "#f2b84b",
                                    "font": 24,
                                }
                            )

    if img_w <= 0 or img_h <= 0:
        raise ValueError("Не удалось определить размеры изображения.")
    payload = {"version": 1, "width": img_w, "height": img_h, "shapes": shapes}
    return {"payload": payload, "format": fmt, "notes": notes, **summarize(payload)}
