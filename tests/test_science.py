from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from kardon.api.server import app
from kardon.core import biolab, calibration, workspace
from kardon.vision.pipeline import analyze_image

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


def _leaf(color: tuple[int, int, int], spots: int = 0) -> bytes:
    image = Image.new("RGB", (320, 320), (238, 238, 232))
    draw = ImageDraw.Draw(image)
    draw.ellipse((50, 35, 270, 290), fill=color)
    for index in range(spots):
        x = 110 + (index % 2) * 90
        y = 120 + (index // 2) * 80
        draw.ellipse((x - 24, y - 24, x + 24, y + 24), fill=(120, 84, 38))
    buffer = BytesIO()
    image.save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def test_confidence_calibration_tools() -> None:
    import numpy as np

    logits = np.array([[3.0, 1.0, 0.0], [0.2, 2.4, 0.1], [0.1, 0.1, 1.5], [2.0, 2.1, 0.0]])
    labels = np.array([0, 1, 0, 1])
    probs = calibration.softmax(logits, 1.0)
    assert np.allclose(probs.sum(axis=1), 1.0)
    temperature = calibration.fit_temperature(logits, labels)
    assert 0.3 <= temperature <= 5.0
    before = calibration.model_metrics(calibration.softmax(logits, 1.0), labels)
    after = calibration.model_metrics(calibration.softmax(logits, temperature), labels)
    assert after["nll"] <= before["nll"] + 1e-6
    assert after["accuracy"] == before["accuracy"]
    assert 0.0 <= after["ece"]["ece"] <= 1.0
    thresholds = [row["threshold"] for row in after["selective"]]
    assert thresholds == sorted(thresholds)
    coverages = [row["coverage"] for row in after["selective"]]
    assert coverages == sorted(coverages, reverse=True)

    low = calibration.guidance(0.30)
    medium = calibration.guidance(0.62)
    high = calibration.guidance(0.88, calibrated=True, calibration={"temperature": 0.9, "test": {"accuracy": 0.61, "ece_after": 0.07}})
    assert low["band"] == "low" and low["needs_review"] is True
    assert medium["band"] == "medium" and medium["needs_review"] is True
    assert high["band"] == "high" and high["reliable"] is True
    assert high["calibrated"] is True and high["field_accuracy"] == 0.61


def test_biolab_statistics_plant_level_and_reanalysis() -> None:
    assert biolab._t_critical(10) == pytest.approx(2.228, abs=0.002)
    holm = biolab.holm_adjust([0.01, 0.04, 0.03, None])
    assert holm[:3] == [0.03, 0.06, 0.06]
    assert holm[3] is None
    mw = biolab.mann_whitney([1.0, 1.2, 0.9], [3.0, 3.3, 2.8])
    assert mw["available"] is True
    assert 0.0 <= mw["p_value"] <= 1.0
    assert mw["rank_biserial"] == -1.0

    created = client.post(
        "/api/biolab/studies",
        json={"name": "Plant-level stats", "crop": "Томат", "hypothesis": "проверка", "conditions": "одинаковый фон"},
    ).json()["study"]
    assert created["conditions"] == "одинаковый фон"
    study_id = created["id"]
    g1 = client.post(f"/api/biolab/studies/{study_id}/groups", json={"name": "Контроль"}).json()["group"]["id"]
    g2 = client.post(f"/api/biolab/studies/{study_id}/groups", json={"name": "Опыт"}).json()["group"]["id"]
    uploads = [
        (g1, "P1", 1, (70, 142, 66), 0),
        (g1, "P1", 3, (72, 140, 68), 0),
        (g1, "P2", 1, (68, 138, 64), 0),
        (g2, "Q1", 1, (108, 128, 52), 3),
        (g2, "Q2", 1, (102, 120, 48), 4),
    ]
    for group_id, label, day, color, spots in uploads:
        response = client.post(
            f"/api/biolab/studies/{study_id}/observations",
            data={"group_id": group_id, "plant_label": label, "day_index": str(day), "captured_at": "2026-06-01"},
            files={"file": ("leaf.jpg", _leaf(color, spots), "image/jpeg")},
        )
        assert response.status_code == 200
    detail = client.get(f"/api/biolab/studies/{study_id}").json()
    comparison = next(item for item in detail["comparisons"] if item["trait"] == "damage_pct")
    assert comparison["available"] is True
    assert comparison["n_a"] == 2 and comparison["raw_n_a"] == 3
    assert comparison["n_b"] == 2 and comparison["raw_n_b"] == 2
    assert comparison["repeated_measures"] is True
    assert comparison["p_holm"] is not None and comparison["p_holm"] >= comparison["p_value"]
    assert comparison["mann_whitney"]["available"] is True
    assert comparison["verdict"]
    assert detail["method"]["algorithm_version"] == biolab.ALGORITHM_VERSION
    assert detail["method"]["stats_version"] == biolab.STATS_VERSION
    assert detail["groups"][0]["units"] == 2
    stat = detail["groups"][0]["traits"]["damage_pct"]
    assert stat["ci95_low"] is not None and stat["ci95_high"] >= stat["ci95_low"]

    reanalyzed = client.post(f"/api/biolab/studies/{study_id}/reanalyze")
    assert reanalyzed.status_code == 200
    result = reanalyzed.json()["result"]
    assert result["processed"] == 5
    after = client.get(f"/api/biolab/studies/{study_id}").json()
    assert len(after["reanalysis_history"]) == 5
    assert all(obs["algorithm_version"] == biolab.ALGORITHM_VERSION for obs in after["observations"])
    csv_response = client.get(f"/api/biolab/studies/{study_id}/export.csv")
    assert "algorithm_version" in csv_response.text
    pdf = client.get(f"/api/biolab/studies/{study_id}/report.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    # Repeated photos of the only plant in each group are not independent replicates.
    single = client.post("/api/biolab/studies", json={"name": "One plant"}).json()["study"]["id"]
    s1 = client.post(f"/api/biolab/studies/{single}/groups", json={"name": "A"}).json()["group"]["id"]
    s2 = client.post(f"/api/biolab/studies/{single}/groups", json={"name": "B"}).json()["group"]["id"]
    for group_id, day, color in ((s1, 1, (70, 142, 66)), (s1, 2, (70, 142, 66)), (s2, 1, (108, 128, 52)), (s2, 2, (108, 128, 52))):
        client.post(
            f"/api/biolab/studies/{single}/observations",
            data={"group_id": group_id, "plant_label": "only", "day_index": str(day)},
            files={"file": ("leaf.jpg", _leaf(color, 2), "image/jpeg")},
        )
    single_detail = client.get(f"/api/biolab/studies/{single}").json()
    single_comp = next(item for item in single_detail["comparisons"] if item["trait"] == "damage_pct")
    assert single_comp["available"] is False
    assert "независимых" in single_comp["reason"]


def test_field_timeline_for_vegetation_series(tmp_path: Path) -> None:
    project = workspace.create_project("Timeline test", "поле с двумя съёмками")
    field = client.post(
        "/api/agro/fields",
        json={"name": "Timeline field", "crop": "Пшеница", "season": "2026", "area_ha": 12, "project_id": project["id"]},
    ).json()["field"]
    for name, day, color in (("Съёмка 1", "2026-06-01", (70, 142, 66)), ("Съёмка 2", "2026-06-15", (120, 132, 58))):
        series = workspace.create_series(project["id"], name, captured_at=day, mode="vegetation")
        image_path = tmp_path / f"{name}.jpg"
        image_path.write_bytes(_leaf(color, 1))
        analysis = analyze_image(
            image_path,
            source_id=name,
            persist=True,
            vegetation_only=True,
            use_fire_smoke=False,
            use_fire_detector=False,
        )
        item = workspace.add_pending(series["id"], image_path.name, str(image_path), analysis.image_sha256)
        workspace.mark_ready(item["id"], analysis.analysis_id)

    detail = client.get(f"/api/intelligence/fields/{field['field_id']}").json()
    timeline = detail["timeline"]
    assert len(timeline["series"]) == 2
    first, second = timeline["series"]
    assert "change_from_previous" not in first
    change = second["change_from_previous"]
    assert "deltas" in change and "comparable" in change and isinstance(change["warnings"], list)
    assert any("NDVI" in note for note in timeline["notes"])
    csv_response = client.get(detail["reports"]["timeline_csv"])
    assert csv_response.status_code == 200
    assert "vegetation_series" in csv_response.text
    pdf = client.get(detail["reports"]["field_pdf"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_agro_model_uses_field_model_and_calibration() -> None:
    model_dir = ROOT / "models" / "agro" / "plantdoc-mobilenetv3-v2"
    if not (model_dir / "model.onnx").exists():
        return
    selected = client.post("/api/agro/models/select", json={"model": "plantdoc-mobilenetv3-v2"})
    assert selected.status_code == 200
    info = client.get("/api/agro/model").json()
    assert info["available"] is True
    assert info["model"] == "plantdoc-mobilenetv3-v2"
    assert info["calibration"]["temperature"] > 0
    assert info["calibration"]["test"]["accuracy"] > 0.55
    response = client.post(
        "/api/agro/diagnose",
        files={"file": ("leaf.jpg", _leaf((70, 140, 66), 2), "image/jpeg")},
    )
    assert response.status_code == 200
    diagnosis = response.json()["diagnosis"]
    assert 0.0 <= diagnosis["confidence"] <= 1.0
    assert "raw_confidence" in diagnosis
    assert diagnosis["guidance"]["band"] in {"low", "medium", "high"}
    assert diagnosis["guidance"]["calibrated"] is True
    assert diagnosis["calibration"]["temperature"] > 0


def test_dataset_manifest_detects_duplicates_and_verifies(tmp_path: Path) -> None:
    from kardon.core import datasets

    root = tmp_path / "ds"
    for relative, color in (
        ("train/CropA/a.jpg", (60, 140, 60)),
        ("train/CropA/b.jpg", (70, 130, 70)),
        ("train/CropB/c.jpg", (120, 90, 60)),
        ("test/CropA/leak.jpg", (60, 140, 60)),
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (32, 32), color).save(path, "JPEG", quality=95)
    # Make the test image an exact byte copy to create cross-split leakage.
    (root / "test/CropA/leak.jpg").write_bytes((root / "train/CropA/a.jpg").read_bytes())
    manifest = datasets.build_manifest(
        name="Tiny",
        root=root,
        source="unit-test",
        license_name="CC0",
        version="v1",
        include_files=True,
    )
    assert manifest["images"] == 4
    assert manifest["splits"] == {"test": 1, "train": 3}
    assert manifest["classes"] == ["CropA", "CropB"]
    assert manifest["duplicates"]["exact_groups"] == 1
    assert manifest["duplicates"]["cross_split_leakage"] == {"test->train": 1}
    verified = datasets.verify_manifest(manifest, root)
    assert verified["ok"] is True
    (root / "train/CropB/c.jpg").write_bytes((root / "train/CropA/b.jpg").read_bytes())
    assert datasets.verify_manifest(manifest, root)["ok"] is False


def test_vision_preprocess_preserves_aspect_ratio() -> None:
    from kardon.agro.vision import preprocess

    image = Image.new("RGB", (300, 200), (240, 240, 240))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 59, 199), fill=(255, 0, 0))
    tensor = preprocess(image)
    assert tensor.shape == (1, 3, 224, 224)
    # Aspect-preserving resize + center crop excludes the far-left red stripe;
    # the old square resize would have included it.
    # White pixels have nearly equal normalized R and G; a red stripe would give R-G >> 1.
    red_minus_green = tensor[0, 0] - tensor[0, 1]
    assert float(red_minus_green.max()) < 0.5
