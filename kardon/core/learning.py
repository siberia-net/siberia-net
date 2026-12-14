"""Dataset export for active learning (COCO / YOLO / KARDON JSON)."""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

from kardon.core import storage
from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__import__("os").environ.get("KARDON_DATA_DIR") or ROOT / "data")
EXPORTS = DATA / "datasets"
CLASSES = ["person", "bicycle", "car", "motorcycle", "bus", "truck"]


def _items(project_id: str, include_unreviewed: bool) -> list[dict]:
    project = workspace.get_project(project_id)
    if project is None:
        raise ValueError("Проект не найден.")
    selected = []
    for series in project.get("series", []):
        detail = workspace.get_series(series["id"]) or series
        for item in detail.get("items", []):
            if item.get("status") != "ready" or not item.get("analysis_id"):
                continue
            analysis = storage.get(item["analysis_id"])
            if analysis is None:
                continue
            reviews = workspace.reviews(item["analysis_id"])
            if not include_unreviewed and not reviews:
                continue
            path = Path(item.get("source_path") or analysis.image_path)
            if not path.exists():
                continue
            selected.append(
                {
                    "item": item,
                    "series": series,
                    "analysis": analysis,
                    "reviews": reviews,
                    "path": path,
                }
            )
    return selected


def export_dataset(
    project_id: str,
    fmt: str = "coco",
    name: str = "dataset",
    include_unreviewed: bool = False,
) -> dict:
    fmt = fmt if fmt in ("coco", "yolo", "kardon") else "coco"
    rows = _items(project_id, include_unreviewed)
    if not rows and not include_unreviewed:
        include_unreviewed = True
        rows = _items(project_id, True)
    if not rows:
        raise ValueError("Нет проверенных кадров для экспорта.")
    version = workspace.create_dataset_version(project_id, name, fmt, len(rows), 0)
    version_id = version["id"]
    out_dir = EXPORTS / version_id
    images_dir = out_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    coco_images, coco_annotations = [], []
    classes_used = set()
    finding_count = 0
    manifest = {
        "schema": "kardon.dataset/1",
        "version": version_id,
        "project_id": project_id,
        "format": fmt,
        "classes": CLASSES,
        "items": [],
    }
    for image_id, row in enumerate(rows, start=1):
        analysis = row["analysis"]
        target = images_dir / f"{image_id:05d}{row['path'].suffix.lower()}"
        shutil.copyfile(row["path"], target)
        reviews = row["reviews"]
        boxes = []
        for index, detection in enumerate(analysis.detections):
            decision = (reviews.get(str(index)) or {}).get("decision", "unreviewed")
            if decision == "error":
                continue
            if not include_unreviewed and decision != "confirm":
                continue
            classes_used.add(detection.class_name)
            finding_count += 1
            boxes.append(
                {
                    "class_name": detection.class_name,
                    "confidence": detection.confidence,
                    "decision": decision,
                    "note": (reviews.get(str(index)) or {}).get("note", ""),
                    "bbox": [detection.x1, detection.y1, detection.x2, detection.y2],
                }
            )
        record = {
            "image": target.name,
            "analysis_id": analysis.analysis_id,
            "series": row["series"].get("name"),
            "taken_at": row["item"].get("taken_at") or analysis.created_at,
            "lat": row["item"].get("lat"),
            "lon": row["item"].get("lon"),
            "sha256": analysis.image_sha256,
            "quality": json.loads(row["item"].get("quality_json") or "{}"),
            "boxes": boxes,
        }
        manifest["items"].append(record)
        coco_images.append(
            {
                "id": image_id,
                "file_name": f"images/{target.name}",
                "width": analysis.width,
                "height": analysis.height,
                "sha256": analysis.image_sha256,
                "reviewed": bool(reviews),
            }
        )
        for box in boxes:
            x1, y1, x2, y2 = box["bbox"]
            coco_annotations.append(
                {
                    "id": len(coco_annotations) + 1,
                    "image_id": image_id,
                    "category_id": CLASSES.index(box["class_name"]) + 1
                    if box["class_name"] in CLASSES
                    else len(CLASSES) + 1,
                    "bbox": [round(x1, 2), round(y1, 2), round(x2 - x1, 2), round(y2 - y1, 2)],
                    "area": round((x2 - x1) * (y2 - y1), 2),
                    "iscrowd": 0,
                    "score": box["confidence"],
                    "review": box["decision"],
                }
            )
        if fmt == "yolo":
            labels = []
            for box in boxes:
                if box["class_name"] not in CLASSES:
                    continue
                x1, y1, x2, y2 = box["bbox"]
                cx = ((x1 + x2) / 2) / max(1, analysis.width)
                cy = ((y1 + y2) / 2) / max(1, analysis.height)
                bw = (x2 - x1) / max(1, analysis.width)
                bh = (y2 - y1) / max(1, analysis.height)
                labels.append(
                    f"{CLASSES.index(box['class_name'])} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}"
                )
            (out_dir / "labels").mkdir(exist_ok=True)
            (out_dir / "labels" / f"{target.stem}.txt").write_text("\n".join(labels), encoding="utf-8")
    if fmt == "coco":
        (out_dir / "annotations.json").write_text(
            json.dumps(
                {
                    "info": {"description": name, "version": version_id},
                    "images": coco_images,
                    "annotations": coco_annotations,
                    "categories": [
                        {"id": index + 1, "name": cls}
                        for index, cls in enumerate(CLASSES)
                    ],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    if fmt == "yolo":
        (out_dir / "classes.txt").write_text("\n".join(CLASSES), encoding="utf-8")
        (out_dir / "data.yaml").write_text(
            f"path: {out_dir.as_posix()}\ntrain: images\nnames:\n"
            + "\n".join(f"  {i}: {c}" for i, c in enumerate(CLASSES)),
            encoding="utf-8",
        )
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    zip_path = EXPORTS / f"{version_id}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in out_dir.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(out_dir))
    # update counts/version path
    db = workspace.connect()
    try:
        db.execute(
            "UPDATE dataset_versions SET count_findings = ?, path = ? WHERE id = ?",
            (finding_count, str(zip_path), version_id),
        )
        db.commit()
    finally:
        db.close()
    return {
        "version": version_id,
        "format": fmt,
        "images": len(rows),
        "findings": finding_count,
        "classes": sorted(classes_used),
        "zip": f"/api/learning/datasets/{version_id}/download",
        "path": str(zip_path),
    }
