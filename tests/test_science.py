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
    assert high["needs_review"] is True and high["specialist_review_required"] is True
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
    assert comparison["repeated_plants_a"] == 1
    assert comparison["diff_ci95_low"] <= comparison["diff"] <= comparison["diff_ci95_high"]
    assert "hedges_g" in comparison
    assert comparison["p_holm"] is not None and comparison["p_holm"] >= comparison["p_value"]
    assert comparison["mann_whitney"]["available"] is True
    assert "95% ДИ" in comparison["verdict"]
    assert detail["method"]["algorithm_version"] == biolab.ALGORITHM_VERSION
    assert detail["method"]["stats_version"] == biolab.STATS_VERSION
    assert detail["groups"][0]["units"] == 2
    assert detail["groups"][0]["repeated_plants"] == 1
    stat = detail["groups"][0]["traits"]["damage_pct"]
    assert stat["ci95_low"] is not None and stat["ci95_high"] >= stat["ci95_low"]
    assert "unit_values" in stat and len(stat["unit_values"]) == 2
    assert detail["correlations"]["n_units"] == 4
    assert detail["correlations"]["matrix"][0][0] == 1.0
    assert detail["pca"]["available"] is True
    assert len(detail["pca"]["explained"]) >= 2
    assert detail["dynamics"][0]["points"][0]["ci"]["damage_pct"][1] >= detail["dynamics"][0]["points"][0]["ci"]["damage_pct"][0]
    observation_id = detail["observations"][0]["id"]
    overlay = client.get(f"/api/biolab/observations/{observation_id}/overlay")
    assert overlay.status_code == 200 and overlay.content.startswith(b"\x89PNG")
    assert detail["calibration_summary"]["status"] == "none"
    protocol = client.get(f"/api/biolab/studies/{study_id}/protocol.json")
    assert protocol.status_code == 200
    assert protocol.json()["protocol"]["schema"] == "kardon.biolab-protocol/1"

    updated = client.patch(
        f"/api/biolab/studies/{study_id}",
        json={
            "conditions": "Теплица, 22 °C",
            "design": {"replicate_scheme": "2 группы × 2 растения", "lighting": "рассеянный свет"},
        },
    )
    assert updated.status_code == 200
    assert updated.json()["study"]["design"]["replicate_scheme"] == "2 группы × 2 растения"
    refreshed = client.get(f"/api/biolab/studies/{study_id}").json()
    assert refreshed["study"]["conditions"] == "Теплица, 22 °C"
    assert refreshed["method"]["study_conditions"] == "Теплица, 22 °C"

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
    model_dir = ROOT / "models" / "agro" / "plantdoc-efficientnet-b0-clean"
    if not (model_dir / "model.onnx").exists():
        return
    selected = client.post("/api/agro/models/select", json={"model": "plantdoc-efficientnet-b0-clean"})
    assert selected.status_code == 200
    info = client.get("/api/agro/model").json()
    assert info["available"] is True
    assert info["model"] == "plantdoc-efficientnet-b0-clean"
    assert info["calibration"]["temperature"] > 0
    assert info["calibration"]["test"]["accuracy"] > 0.55
    assert info["calibration"]["test"]["risk_coverage"]
    assert info["calibration"]["test"]["band_accuracy"]
    assert info["metrics"]["manifest"] == "plantdoc-clean"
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
    assert diagnosis["guidance"]["specialist_review_required"] is True
    assert diagnosis["guidance"]["needs_review"] is True
    assert diagnosis["calibration"]["temperature"] > 0
    evidence_payload = client.get("/api/intelligence/evidence/model/plantdoc-efficientnet-b0-clean")
    assert evidence_payload.status_code == 200
    body = evidence_payload.json()
    assert body["domain"]["clean_protocol"] is True
    assert body["risk_coverage"]["risk_coverage"]
    assert body["thresholds"]["note"]
    observation = client.get(f"/api/agro/observations/{response.json()['observation_id']}").json()
    assessment = observation["evidence"]["assessment"]
    assert assessment["specialist_review_required"] is True
    assert assessment["confidence"]["calibrated"] is True
    assert assessment["provenance"]["model_id"] == "plantdoc-efficientnet-b0-clean"
    assert assessment["applicability"]["domain"]["kind"] == "field_leaf"
    assert assessment["review"]["history_entries"] >= 0


def test_clean_plantdoc_manifest_is_group_disjoint() -> None:
    import json
    from collections import defaultdict

    from kardon.core import datasets, evidence_core

    manifest_path = ROOT / "ml" / "datasets" / "plantdoc-clean.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["schema"] == "kardon.dataset-manifest/1"
        assert manifest["name"] == "plantdoc-clean"
        assert manifest["images"] == sum(manifest["splits"].values())
        assert set(manifest["splits"]) == {"train", "val", "test"}
        assert manifest["audit"]["deduplication"]["label_conflict_groups"] == 35
        assert manifest["audit"]["deduplication"]["extra_copies_by_threshold"]["8"] == 80
        assert manifest["audit"]["summary"]["cross_split_duplicate_groups"] == 0
        groups: dict[str, set[str]] = defaultdict(set)
        classes: dict[str, set[str]] = defaultdict(set)
        for item in manifest["files"]:
            groups[item["group"]].add(item["split"])
            classes[item["group"]].add(item["class"])
        assert all(len(splits) == 1 for splits in groups.values())
        assert all(len(names) == 1 for names in classes.values())
        assert manifest["class_by_split"]["Apple Scab Leaf"]["test"] >= 10

    # Synthetic near-duplicates: Hamming distance small -> one group. A group
    # with conflicting labels must be excluded, and no split may share a group.
    def spread_hash(index: int) -> int:
        return (index * 0x9E3779B97F4A7C15) & ((1 << 64) - 1)

    base = spread_hash(0)
    files = []
    for index in range(18):
        files.append({
            "path": f"train/A/{index}.jpg",
            "class": "A",
            "split": "train",
            "sha256": f"a{index:064d}",
            "dhash": f"{spread_hash(index):016x}",
        })
    files[0]["dhash"] = f"{base:016x}"
    files[1]["dhash"] = f"{base ^ 1:016x}"  # Hamming 1 from file 0
    files[2]["class"] = "B"  # conflict inside the same near-duplicate group
    files[2]["dhash"] = f"{base ^ 2:016x}"
    files[2]["sha256"] = "c" + "2" * 63
    for index in range(3, 18):
        files.append({
            "path": f"train/B/{index}.jpg",
            "class": "B",
            "split": "train",
            "sha256": "b" + f"{index:063d}",
            "dhash": f"{spread_hash(index + 50):016x}",
        })
    groups = datasets.perceptual_groups(files, threshold=8)
    assert any({0, 1, 2}.issubset(set(group)) for group in groups)
    split = datasets.build_group_disjoint_split(files, threshold=8, test_share=0.2, val_share=0.15)
    assert split["summary"]["label_conflict_groups"] == 1
    assert split["summary"]["cross_split_duplicate_groups"] == 0
    assert {item["reason"] for item in split["excluded"]} == {"label_conflict"}
    assert 0 not in split["assignments"] and 1 not in split["assignments"] and 2 not in split["assignments"]
    assigned_splits = set(split["assignments"].values())
    assert {"train", "val", "test"}.issubset(assigned_splits)

    assessment = evidence_core.assess_prediction(
        model_id="plantdoc-efficientnet-b0-clean",
        confidence=0.9,
        quality={"status": "soft", "usable": True, "advice": "Кадр размыт."},
        field_context=True,
    )
    assert assessment["state"] == "model_assumption"
    assert assessment["specialist_review_required"] is True
    assert assessment["applicability"]["status"] == "limited"
    assert any("Качество" in reason or "размыт" in reason for reason in assessment["applicability"]["reasons"])


def test_economics_sensitivity_grid_and_clean_plantvillage_protocol() -> None:
    import json

    field = client.post("/api/agro/fields", json={"name": "Sensitivity field", "area_ha": 10}).json()
    field_id = field.get("field_id") or (field.get("field") or {}).get("field_id")
    assert field_id
    grid = client.get(
        f"/api/intelligence/economics/{field_id}/sensitivity",
        params={"x": "travel_cost_rub_per_survey", "y": "field_hours_per_survey", "metric": "survey_cost", "steps": 5},
    )
    assert grid.status_code == 200
    payload = grid.json()
    assert len(payload["x"]["values"]) == 5 and len(payload["metric"]["values"]) == 5
    assert all(len(row) == 5 for row in payload["metric"]["values"])
    assert payload["min"] <= payload["max"]
    bad = client.get(
        f"/api/intelligence/economics/{field_id}/sensitivity",
        params={"x": "travel_cost_rub_per_survey", "y": "travel_cost_rub_per_survey"},
    )
    assert bad.status_code == 422

    manifest_path = ROOT / "ml" / "datasets" / "plantvillage-clean.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["name"] == "plantvillage-clean"
        assert manifest["images"] == sum(manifest["splits"].values())
        assert manifest["splits"] == {"train": 28963, "val": 6820, "test": 8949}
        assert manifest["audit"]["deduplication"]["label_conflict_groups"] == 1025
        assert manifest["audit"]["split"]["cross_split_duplicate_groups"] == 0
        groups: dict[str, set[str]] = {}
        classes: dict[str, set[str]] = {}
        for item in manifest["files"]:
            groups.setdefault(item["group"], set()).add(item["split"])
            classes.setdefault(item["group"], set()).add(item["class"])
        assert all(len(values) == 1 for values in groups.values())
        assert all(len(values) == 1 for values in classes.values())
        model_metrics = ROOT / "models" / "agro" / "plantvillage-mobilenetv3" / "metrics.json"
        if model_metrics.exists():
            metrics = json.loads(model_metrics.read_text(encoding="utf-8"))
            assert metrics["manifest"] == "plantvillage-clean"
            assert metrics["test_accuracy"] > 0.95
            calibration = json.loads((model_metrics.parent / "calibration.json").read_text(encoding="utf-8"))
            assert calibration["temperature"] > 0
            assert calibration["test"]["reliability"]


def test_model_pack_manifest_verifies_and_detects_tampering(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from kardon.core import model_pack

    components = [
        {
            "id": "demo/component",
            "title": "Demo",
            "kind": "agro",
            "role": "test",
            "version": "1.0",
            "runtime": "onnxruntime",
            "license": "MIT",
            "provenance": "unit test",
            "features": ["demo"],
            "files": ["demo/model.onnx", "demo/config.json"],
        }
    ]
    monkeypatch.setattr(model_pack, "REQUIRED_COMPONENTS", components)
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "model.onnx").write_bytes(b"demo-model-bytes")
    (tmp_path / "demo" / "config.json").write_text('{"ok": true}', encoding="utf-8")
    manifest = model_pack.build_manifest(tmp_path)
    (tmp_path / model_pack.MANIFEST_NAME).write_text(__import__("json").dumps(manifest), encoding="utf-8")
    assert model_pack.verify_pack(tmp_path, use_cache=False)["ok"] is True
    (tmp_path / "demo" / "model.onnx").write_bytes(b"tampered")
    broken = model_pack.verify_pack(tmp_path, use_cache=False)
    assert broken["ok"] is False
    assert broken["mismatches"]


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
