"""Create a compact, explicitly labelled demonstration profile for KARDON rc.3.

The script NEVER touches the default data directory: pass a fresh --data-dir and
--results-db (for example under %TEMP%). It exercises the real HTTP API through
TestClient and creates:

- demo organisation + field + vegetation time series (synthetic frames);
- three leaf diagnoses from PlantDoc photos (CC-BY-4.0, if local data exists):
  one confirmed, one corrected, one left pending;
- a service record for the economics section;
- a BioLab study with two groups, three plants each, repeated photos and
  calibration px/cm, with explicit demo labels;
- PDF/CSV reports saved into --artifact-dir.

All names contain "Демо" and the profile explicitly says these are demonstration
materials, not real farm data or field trials.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _leaf(color: tuple[int, int, int], spots: int = 0, size: tuple[int, int] = (420, 320)) -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", size, (238, 238, 232))
    draw = ImageDraw.Draw(image)
    w, h = size
    draw.ellipse((w * 0.12, h * 0.08, w * 0.88, h * 0.94), fill=color)
    for index in range(spots):
        x = w * (0.3 + (index % 2) * 0.38)
        y = h * (0.3 + (index // 2) * 0.22)
        r = min(w, h) * 0.07
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(112, 78, 36))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=92)
    return buffer.getvalue()


def _field_frame(healthy: bool = True, seed: int = 1) -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (640, 360), (84, 124, 58) if healthy else (126, 128, 62))
    draw = ImageDraw.Draw(image)
    for row in range(0, 360, 44):
        draw.rectangle((0, row, 640, row + 5), fill=(74, 88, 48))
    for index in range(18):
        x = 30 + ((index * 97 + seed * 41) % 580)
        y = 40 + ((index * 53 + seed * 17) % 280)
        r = 10 + (index % 5) * 3
        color = (185, 158, 74) if (index % 4 == 0 or not healthy) else (104, 146, 68)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=color)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=91)
    return buffer.getvalue()


def _plantdoc_photos(limit: int = 3) -> list[Path]:
    test_root = ROOT / "data" / "agro" / "plantdoc" / "PlantDoc-Dataset-master" / "test"
    if not test_root.exists():
        return []
    paths = sorted(path for path in test_root.rglob("*.jpg") if path.is_file())
    if not paths:
        return []
    step = max(1, len(paths) // max(1, limit))
    return paths[::step][:limit]


def build_demo(data_dir: Path, results_db: Path, artifact_dir: Path | None) -> dict:
    data_dir = data_dir.resolve()
    results_db = results_db.resolve()
    if data_dir.exists() and any(data_dir.iterdir()):
        raise SystemExit(
            f"Каталог данных не пуст: {data_dir}. Для демо укажите новый пустой каталог, "
            "чтобы не затронуть основную установку."
        )
    if results_db.exists():
        raise SystemExit(f"База результатов уже существует: {results_db}. Укажите новую.")
    os.environ["KARDON_DATA_DIR"] = str(data_dir)
    os.environ["KARDON_RESULTS_DB"] = str(results_db)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    from fastapi.testclient import TestClient

    from kardon.api.server import app

    client = TestClient(app)
    artifact_dir = (artifact_dir or data_dir.parent / "demo-artifacts").resolve()
    artifact_dir.mkdir(parents=True, exist_ok=True)
    summary: dict[str, object] = {
        "profile": "Демонстрационный профиль KARDON (не данные хозяйства)",
        "data_dir": str(data_dir),
        "results_db": str(results_db),
        "artifact_dir": str(artifact_dir),
    }

    org = client.put(
        "/api/organization",
        json={
            "name": "Демонстрационный профиль KARDON",
            "unit": "Учебные данные · не хозяйство",
            "footer": "Демонстрационные материалы KARDON; не полевые испытания и не данные клиента",
        },
    )
    assert org.status_code == 200, org.text
    project_response = client.post(
        "/api/projects",
        json={
            "name": "Демо-проект rc.3: Северный клин",
            "description": (
                "Явно демонстрационный проект KARDON 2.0.0-rc.3. Синтетические кадры растительности "
                "и учебные снимки PlantDoc (CC-BY-4.0) для показа сценария; не данные хозяйства."
            ),
        },
    )
    assert project_response.status_code == 200, project_response.text
    project = project_response.json()
    project_id = project["id"]
    summary["project_id"] = project_id

    field_response = client.post(
        "/api/agro/fields",
        json={
            "name": "Демо-поле «Северный клин»",
            "crop": "Пшеница яровая (демо)",
            "season": "2026",
            "area_ha": 12.5,
            "soil": "Чернозём (учебное описание)",
            "notes": "Демонстрационное поле. Все наблюдения и экономика — учебный пример, не отчёт о реальном хозяйстве.",
            "project_id": project_id,
        },
    )
    assert field_response.status_code == 200, field_response.text
    field = field_response.json()["field"]
    field_id = field["field_id"]
    summary["field_id"] = field_id

    # 1. Vegetation time series: two explicitly synthetic frames.
    series_ids = []
    for index, day in enumerate(("2026-06-01", "2026-06-15"), start=1):
        created = client.post(
            f"/api/projects/{project_id}/series",
            json={
                "name": f"Демо-съёмка {index} · растительность (синтетика)",
                "captured_at": day,
                "mode": "vegetation",
                "location": "Демо-поле «Северный клин»",
                "source": "синтетический демо-кадр KARDON",
            },
        )
        assert created.status_code == 200, created.text
        series = created.json()
        series_ids.append(series["id"])
        uploaded = client.post(
            f"/api/series/{series['id']}/batch",
            files={
                "files": (
                    f"demo-vegetation-{index}.jpg",
                    _field_frame(healthy=(index == 1), seed=index),
                    "image/jpeg",
                )
            },
        )
        assert uploaded.status_code == 200, uploaded.text
        items = uploaded.json()["series"]["items"]
        assert items and items[0]["status"] == "ready", uploaded.text
    summary["series_ids"] = series_ids

    # 2. Leaf diagnoses. PlantDoc photos are CC-BY-4.0; fallback is synthetic.
    photo_paths = _plantdoc_photos(3)
    leaf_sources: list[tuple[str, bytes, str]] = []
    if len(photo_paths) >= 3:
        for path in photo_paths:
            leaf_sources.append((path.name, path.read_bytes(), "PlantDoc test (CC-BY-4.0), учебный кадр"))
    else:
        for index in range(3):
            leaf_sources.append(
                (
                    f"demo-leaf-{index + 1}.jpg",
                    _leaf((70 + index * 6, 140 - index * 4, 66), index + 1),
                    "синтетический демо-кадр KARDON",
                )
            )
    observation_ids: list[str] = []
    for index, (name, payload, source_note) in enumerate(leaf_sources):
        diagnosed = client.post(
            "/api/agro/diagnose",
            data={"field_id": field_id, "sector_id": f"demo-{index + 1}", "source": source_note},
            files={"file": (name, payload, "image/jpeg")},
        )
        assert diagnosed.status_code == 200, diagnosed.text
        observation_ids.append(diagnosed.json()["observation_id"])
    # Confirm one, correct one, leave one pending to demonstrate the review queue.
    confirmed = client.post(
        f"/api/intelligence/queue/agro:{observation_ids[0]}/action",
        json={
            "action": "confirm",
            "reviewer": "Демо-агроном",
            "note": "Учебное подтверждение в демонстрационном профиле; не реальное полевое наблюдение.",
        },
    )
    assert confirmed.status_code == 200, confirmed.text
    corrected = client.post(
        f"/api/intelligence/queue/agro:{observation_ids[1]}/action",
        json={
            "action": "correct",
            "crop": "Яблоня (демо-исправление)",
            "disease": "Лист без выраженных признаков (демо)",
            "reviewer": "Демо-агроном",
            "note": "Учебное исправление для демонстрации истории и экспорта исправленных меток.",
        },
    )
    assert corrected.status_code == 200, corrected.text
    summary["observation_ids"] = observation_ids
    summary["queue"] = client.get("/api/intelligence/queue?limit=20").json().get("total")

    # 3. Equipment/service record for measured economics.
    equipment = client.post(
        "/api/agro/equipment",
        json={
            "name": "Демо-опрыскиватель №1",
            "kind": "Опрыскиватель (демо)",
            "serial": "DEMO-001",
            "year": 2024,
            "hours": 120,
            "next_service": "2026-12-01",
            "notes": "Учебная единица техники; не реальный парк.",
        },
    )
    if equipment.status_code == 200:
        equipment_id = equipment.json()["equipment"]["equipment_id"]
        service = client.post(
            f"/api/agro/equipment/{equipment_id}/service",
            json={
                "kind": "maintenance",
                "description": "Демо-ТО: учебная запись для экономики",
                "hours": 4,
                "cost": 12000,
                "performed_at": "2026-06-10",
            },
        )
        assert service.status_code == 200, service.text
    summary["economics"] = client.get(f"/api/intelligence/economics/{field_id}").json().get("measured")

    # 4. BioLab demo study with plant-level repeats and calibration.
    study_response = client.post(
        "/api/biolab/studies",
        json={
            "name": "Демо-BioLab: учебное сравнение окраски листьев",
            "crop": "Томат (демо, синтетические изображения)",
            "hypothesis": "Демонстрация сравнения двух групп растений с повторными снимками; биологический вывод не делается.",
            "conditions": "Синтетические изображения KARDON, одинаковый фон 238/238/232; калибровка px/см условная.",
            "design": {
                "replicate_scheme": "2 группы × 3 растения; у части растений 2 снимка в один день",
                "lighting": "Учебные синтетические изображения, освещение не меняется",
                "camera": "Не используется; синтетическая генерация",
                "calibration_method": "Условная калибровка 4 px/см для демонстрации единиц см²",
            },
        },
    )
    assert study_response.status_code == 200, study_response.text
    study = study_response.json()["study"]
    study_id = study["id"]
    groups = {}
    for name, treatment in (("Контроль (демо)", "Без обработки, учебная группа"), ("Опыт (демо)", "Учебный вариант")):
        response = client.post(f"/api/biolab/studies/{study_id}/groups", json={"name": name, "treatment": treatment})
        assert response.status_code == 200, response.text
        groups[name] = response.json()["group"]["id"]
    uploads = [
        ("Контроль (демо)", "К-1", 1, (70, 142, 66), 0, "2026-06-01"),
        ("Контроль (демо)", "К-1", 1, (72, 140, 68), 0, "2026-06-01"),
        ("Контроль (демо)", "К-2", 1, (68, 138, 64), 0, "2026-06-01"),
        ("Контроль (демо)", "К-3", 1, (71, 141, 65), 0, "2026-06-01"),
        ("Контроль (демо)", "К-1", 14, (72, 140, 66), 1, "2026-06-15"),
        ("Контроль (демо)", "К-2", 14, (70, 140, 66), 1, "2026-06-15"),
        ("Контроль (демо)", "К-3", 14, (74, 142, 68), 0, "2026-06-15"),
        ("Опыт (демо)", "О-1", 1, (108, 128, 52), 3, "2026-06-01"),
        ("Опыт (демо)", "О-2", 1, (104, 126, 50), 3, "2026-06-01"),
        ("Опыт (демо)", "О-3", 1, (106, 128, 52), 4, "2026-06-01"),
        ("Опыт (демо)", "О-1", 14, (105, 126, 52), 3, "2026-06-15"),
        ("Опыт (демо)", "О-2", 14, (108, 128, 52), 2, "2026-06-15"),
        ("Опыт (демо)", "О-3", 14, (106, 126, 50), 4, "2026-06-15"),
    ]
    for group_name, label, day, color, spots, captured in uploads:
        response = client.post(
            f"/api/biolab/studies/{study_id}/observations",
            data={
                "group_id": groups[group_name],
                "plant_label": label,
                "day_index": str(day),
                "captured_at": captured,
                "calibration_px_per_cm": "4",
            },
            files={"file": (f"demo-{label}-d{day}-{color[0]}.jpg", _leaf(color, spots), "image/jpeg")},
        )
        assert response.status_code == 200, response.text
    detail = client.get(f"/api/biolab/studies/{study_id}").json()
    summary["biolab_study_id"] = study_id
    summary["biolab_groups"] = [{k: group.get(k) for k in ("name", "n", "units", "repeated_plants")} for group in detail["groups"]]
    comparison = next(item for item in detail["comparisons"] if item["trait"] == "damage_pct" and item["available"])
    summary["biolab_example"] = {
        "trait": "damage_pct",
        "n_a": comparison["n_a"],
        "n_b": comparison["n_b"],
        "diff": comparison["diff"],
        "diff_ci95": [comparison["diff_ci95_low"], comparison["diff_ci95_high"]],
        "p_holm": comparison["p_holm"],
        "repeated_measures": comparison["repeated_measures"],
    }

    # 5. Reports: save generated PDF/CSV into artifact dir (not into programme data).
    artifacts: dict[str, str] = {}
    field_pdf = client.get(f"/api/intelligence/reports/field/{field_id}.pdf")
    assert field_pdf.status_code == 200 and field_pdf.content.startswith(b"%PDF"), field_pdf.text
    (artifact_dir / "demo-field-report.pdf").write_bytes(field_pdf.content)
    artifacts["field_pdf"] = str(artifact_dir / "demo-field-report.pdf")
    field_csv = client.get(f"/api/intelligence/reports/field/{field_id}.csv")
    assert field_csv.status_code == 200
    (artifact_dir / "demo-field-report.csv").write_bytes(field_csv.content)
    artifacts["field_csv"] = str(artifact_dir / "demo-field-report.csv")
    timeline_csv = client.get(f"/api/intelligence/reports/field/{field_id}/timeline.csv")
    if timeline_csv.status_code == 200:
        (artifact_dir / "demo-timeline.csv").write_bytes(timeline_csv.content)
        artifacts["timeline_csv"] = str(artifact_dir / "demo-timeline.csv")
    bio_pdf = client.get(f"/api/biolab/studies/{study_id}/report.pdf")
    assert bio_pdf.status_code == 200 and bio_pdf.content.startswith(b"%PDF"), bio_pdf.text
    (artifact_dir / "demo-biolab-report.pdf").write_bytes(bio_pdf.content)
    artifacts["biolab_pdf"] = str(artifact_dir / "demo-biolab-report.pdf")
    protocol = client.get(f"/api/biolab/studies/{study_id}/protocol.json")
    assert protocol.status_code == 200
    (artifact_dir / "demo-biolab-protocol.json").write_text(
        json.dumps(protocol.json(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    artifacts["biolab_protocol"] = str(artifact_dir / "demo-biolab-protocol.json")
    summary["artifacts"] = artifacts
    summary["next_steps"] = [
        "Запустите KARDON с KARDON_DATA_DIR и KARDON_RESULTS_DB из этого профиля.",
        "Откройте /workspace — демо-поле, наблюдения, BioLab и отчёты уже заполнены.",
        "Все демонстрационные данные явно помечены; не используйте их как реальные результаты.",
    ]
    (artifact_dir / "demo-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed KARDON 2.0.0-rc.3 demonstration profile")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--results-db", type=Path, required=True)
    parser.add_argument("--artifact-dir", type=Path, default=None)
    args = parser.parse_args()
    summary = build_demo(args.data_dir, args.results_db, args.artifact_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
