from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from fpdf import FPDF
from PIL import Image, ImageDraw

from kardon.core import annotation_io
from kardon.core import documents
from kardon.core import hybrid_search
from kardon.core import model_registry
from kardon.core import report_templates
from kardon.api.server import app


def _pdf(path: Path, lines: list[str]) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=13)
    for line in lines:
        pdf.cell(0, 9, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def _scan(path: Path) -> None:
    image = Image.new("RGB", (640, 320), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 40), "SMOKE 47 ROAD", fill="black")
    draw.text((30, 90), "Date 08.12.2026", fill="black")
    image.save(path)


# --- documents ---------------------------------------------------------------


def test_pdf_ingest_uses_text_layer(tmp_path):
    source = tmp_path / "act.pdf"
    _pdf(source, ["Act 47", "Date: 08.12.2026", "The road is clear near the northern checkpoint."])
    data = tmp_path / "data"
    document = documents.ingest(data, source, title="Акт 47")
    assert document["pages"] == 1
    assert document["text_chars"] > 10
    assert document["content"][0]["status"] == "text"
    assert "08.12.2026" in document["meta"]["fields"]["dates"]


def test_image_ingest_marks_page_for_ocr(tmp_path):
    source = tmp_path / "scan.png"
    _scan(source)
    data = tmp_path / "data"
    document = documents.ingest(data, source, title="Скан")
    assert document["kind"] == "image"
    assert document["content"][0]["status"] == "pending"
    assert document["meta"]["pending_pages"] == 1


def test_ingest_can_recognize_on_upload(tmp_path, monkeypatch):
    source = tmp_path / "scan.png"
    _scan(source)
    data = tmp_path / "data"
    monkeypatch.setattr(documents, "ocr_engine", lambda engine="auto": ("ollama", "fake-ocr"))
    monkeypatch.setattr(documents, "_ollama_text", lambda path, model: ("SMOKE 47", None))
    document = documents.ingest(data, source, title="Скан", run_ocr=True, ocr_limit=1)
    assert document["ocr_pages"] == 1
    assert document["text_chars"] == len("SMOKE 47")
    assert document["content"][0]["status"] == "done"


def test_ocr_runs_with_local_engine_mock(tmp_path, monkeypatch):
    source = tmp_path / "scan.png"
    _scan(source)
    data = tmp_path / "data"
    document = documents.ingest(data, source, title="Скан")
    monkeypatch.setattr(documents, "ocr_engine", lambda engine="auto": ("ollama", "fake-ocr"))
    monkeypatch.setattr(
        documents, "_ollama_text", lambda path, model: ("SMOKE 47 у дороги\nDate 08.12.2026", None)
    )
    result = documents.ocr_pages(data, document["id"], limit=1)
    assert result["processed"] == 1
    assert result["remaining"] == 0
    detail = documents.get_document(data, document["id"])
    assert "SMOKE" in detail["text"]
    hits = documents.search_documents(data, "SMOKE")
    assert hits and hits[0]["doc_id"] == document["id"]


def test_ocr_reports_unavailable_engine(tmp_path, monkeypatch):
    source = tmp_path / "scan.png"
    _scan(source)
    data = tmp_path / "data"
    document = documents.ingest(data, source, title="Скан")
    monkeypatch.setattr(documents, "ocr_engine", lambda engine="auto": ("none", "нет движка"))
    result = documents.ocr_pages(data, document["id"], limit=1)
    assert result["processed"] == 0
    assert result["results"][0]["status"] == "unavailable"
    assert result["remaining"] == 1


def test_ocr_engine_prefers_cyrillic_rapidocr(monkeypatch):
    monkeypatch.setattr(documents, "rapidocr_available", lambda: True)
    monkeypatch.setattr(documents, "rapidocr_cyrillic", lambda: (Path("model.onnx"), Path("keys.txt")))
    assert documents.ocr_engine("auto") == ("rapidocr", "PP-OCRv5 Cyrillic")


def test_ocr_engine_uses_ollama_when_cyrillic_model_missing(monkeypatch):
    monkeypatch.setattr(documents, "rapidocr_available", lambda: True)
    monkeypatch.setattr(documents, "rapidocr_cyrillic", lambda: None)
    monkeypatch.setattr(documents, "ollama_models", lambda: ["glm-ocr:q8_0"])
    assert documents.ocr_engine("auto")[0] == "ollama"


# --- hybrid search -----------------------------------------------------------


def test_reciprocal_rank_fusion_rewards_agreement():
    first = [{"doc_id": "a"}, {"doc_id": "b"}]
    second = [{"doc_id": "b"}, {"doc_id": "c"}]
    fused = hybrid_search.reciprocal_rank_fusion([first, second])
    assert fused[0]["doc_id"] == "b"
    assert {item["doc_id"] for item in fused} == {"a", "b", "c"}


def _fake_embed(data_dir, texts: list[str], **_: object) -> list[list[float]]:
    vectors = []
    for text in texts:
        seed = sum(ord(char) for char in text) % 7 + 1
        vectors.append([float(seed) / 10, 0.5, 0.25, 0.125, 0.0, 0.0, 0.0, 0.0])
    return vectors


def test_semantic_index_and_search_with_fake_embedding(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setattr(hybrid_search, "embed_texts", _fake_embed)
    result = hybrid_search.index(
        data,
        [
            {"doc_id": "r1", "kind": "report", "title": "Трава", "text": "деградация травяного покрова", "url": "/r1"},
            {"doc_id": "r2", "kind": "report", "title": "Дорога", "text": "повреждение дорожного полотна", "url": "/r2"},
        ],
    )
    assert result["indexed"] == 2 and result["mode"] == "semantic"
    found = hybrid_search.search(data, "трава")
    assert found["mode"] == "semantic"
    assert found["results"]


def test_semantic_search_degrades_without_model(tmp_path, monkeypatch):
    data = tmp_path / "data"

    def unavailable(*_args, **_kwargs):
        raise hybrid_search.EmbeddingUnavailable("Ollama не запущен")

    monkeypatch.setattr(hybrid_search, "embed_texts", unavailable)
    result = hybrid_search.index(data, [{"doc_id": "r1", "title": "t", "text": "текст"}])
    assert result["mode"] == "lexical" and result["degraded"]
    found = hybrid_search.search(data, "текст")
    assert found["mode"] == "lexical"


def test_hybrid_combine_returns_fused_scores(tmp_path, monkeypatch):
    data = tmp_path / "data"
    monkeypatch.setattr(hybrid_search, "embed_texts", _fake_embed)
    hybrid_search.index(data, [{"doc_id": "r1", "title": "Трава", "text": "трава у дороги", "url": "/r1"}])
    combined = hybrid_search.combine(data, "трава", [{"doc_id": "r1", "title": "Трава", "snippet": "трава"}])
    assert combined["mode"] == "hybrid"
    assert combined["results"][0]["fused_score"] > 0


# --- annotation interop ------------------------------------------------------


PAYLOAD = {
    "version": 1,
    "width": 1000,
    "height": 500,
    "shapes": [
        {"id": "a", "type": "rect", "x": 0.1, "y": 0.2, "w": 0.3, "h": 0.1, "label": "smoke"},
        {"id": "b", "type": "text", "x": 0.4, "y": 0.5, "text": "задымление", "font": 24},
    ],
}


def test_coco_roundtrip_keeps_rectangles():
    files = annotation_io.export_payload("coco", PAYLOAD, image_name="frame.jpg")
    coco = json.loads(files["annotations.coco.json"])
    assert coco["annotations"][0]["bbox"] == [100.0, 100.0, 300.0, 50.0]
    restored = annotation_io.import_payload("coco", files["annotations.coco.json"])
    assert restored["rects"] == 1
    assert restored["payload"]["shapes"][0]["label"] == "smoke"


def test_yolo_roundtrip_keeps_classes():
    files = annotation_io.export_payload("yolo", PAYLOAD, image_name="frame.jpg")
    assert "0 " in files["labels/frame.txt"]
    restored = annotation_io.import_payload("yolo", files["labels/frame.txt"], width=1000, height=500)
    shape = restored["payload"]["shapes"][0]
    assert abs(shape["x"] - 0.1) < 1e-6 and abs(shape["y"] - 0.2) < 1e-6


def test_cvat_roundtrip_reads_boxes():
    files = annotation_io.export_payload("cvat", PAYLOAD, image_name="frame.jpg")
    assert "<box" in files["annotations.xml"]
    restored = annotation_io.import_payload("cvat", files["annotations.xml"])
    assert restored["rects"] == 1


def test_label_studio_roundtrip_keeps_text():
    files = annotation_io.export_payload("label-studio", PAYLOAD, image_name="frame.jpg")
    restored = annotation_io.import_payload("label-studio", files["label-studio.json"])
    assert restored["rects"] == 1
    assert restored["texts"] == 1


def test_unknown_format_is_rejected():
    with pytest.raises(ValueError):
        annotation_io.export_payload("xml-v2", PAYLOAD)


# --- report templates --------------------------------------------------------


def test_report_template_renders_pdf_without_typst(tmp_path, monkeypatch):
    monkeypatch.setattr(report_templates, "typst_binary", lambda: None)
    context = {
        "title": "Отчёт по скану",
        "subtitle": "1 стр.",
        "meta": {"Файл": "scan.pdf", "Страниц": "1"},
        "sections": [{"title": "Сводка", "text": "Задымление у дороги."}],
        "text": "Задымление у дороги. Дата 08.12.2026.",
        "findings": [{"label": "дым", "confidence": "0.82", "note": "правый край"}],
    }
    result = report_templates.render("doc-expert", context, tmp_path)
    pdf = Path(result["pdf"])
    assert result["engine"] == "fpdf"
    assert pdf.exists() and pdf.stat().st_size > 1000
    assert pdf.read_bytes().startswith(b"%PDF")
    assert Path(result["typst"]).exists()


def test_report_template_generates_typst_source(tmp_path):
    source = report_templates.build_typst(
        report_templates.get_template("doc-standard"),
        {"title": "Отчёт #1", "sections": [{"title": "Сводка", "text": "Текст *с* разметкой"}]},
    )
    assert "#text" in source and "Отчёт \\#1" in source


def test_context_from_document_includes_fields():
    document = {
        "id": "DOC-1",
        "title": "Акт",
        "filename": "act.pdf",
        "pages": 2,
        "text_chars": 120,
        "sha256": "a" * 64,
        "engine": "pdf-text",
        "meta": {"fields": {"dates": ["08.12.2026"], "numbers": ["47"]}},
        "text": "Акт 47 от 08.12.2026",
    }
    context = report_templates.context_from_document(document)
    assert context["meta"]["Dates"] == "08.12.2026"
    assert "Акт 47" in context["sections"][0]["text"]


# --- model registry ----------------------------------------------------------


def test_model_catalog_verifies_checksum_and_plans_provider(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    weights = models / "test.onnx"
    weights.write_bytes(b"onnx-weights" * 100)
    import hashlib

    digest = hashlib.sha256(weights.read_bytes()).hexdigest()
    (models / "registry.json").write_text(
        json.dumps(
            {
                "models": [
                    {
                        "model_id": "local/test",
                        "architecture": "test",
                        "task": "classification",
                        "weights_file": "models/test.onnx",
                        "weights_sha256": digest,
                        "weights_license": "Apache-2.0",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    catalog = model_registry.catalog(models, data_dir=tmp_path / "data", verify=True)
    item = catalog["models"][0]
    assert item["integrity"] == "ok" and item["exists"]
    assert catalog["counts"]["ok"] == 1
    plan = model_registry.plan(models, "local/test", vram_mb=8192)
    assert plan["provider"] == "cuda" and plan["ok"]
    weights.write_bytes(b"tampered")
    checked = model_registry.verify(models, "local/test", data_dir=tmp_path / "data")
    assert checked["ok"] is False and checked["status"] == "mismatch"


# --- API ---------------------------------------------------------------------


def test_api_documents_and_capabilities(tmp_path, monkeypatch):
    import kardon.api.intelligence_api as intelligence_api

    monkeypatch.setattr(intelligence_api, "DATA", tmp_path / "data")
    monkeypatch.setattr(intelligence_api, "MODELS", tmp_path / "models")
    monkeypatch.setattr(documents, "ollama_models", lambda: [])
    client = TestClient(app)

    source = tmp_path / "act.pdf"
    _pdf(source, ["Act 47", "Date: 08.12.2026", "The road is clear near the northern checkpoint."])
    with source.open("rb") as handle:
        response = client.post(
            "/api/documents",
            files={"file": ("act.pdf", handle, "application/pdf")},
            data={"title": "Акт"},
        )
    assert response.status_code == 200
    document = response.json()
    assert document["id"].startswith("DOC-")

    listing = client.get("/api/documents").json()["documents"]
    assert len(listing) == 1
    page = client.get(f"/api/documents/{document['id']}/pages/0")
    assert page.status_code == 200 and page.headers["content-type"] == "image/png"

    report = client.post(f"/api/documents/{document['id']}/report?template_id=doc-standard")
    assert report.status_code == 200
    assert report.json()["engine"] in {"fpdf", "typst"}
    pdf = client.get(report.json()["pdf"])
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    capabilities = client.get("/api/capabilities").json()
    assert capabilities["documents"] == 1
    assert "coco" in capabilities["interop"]


def test_api_interop_import_rejects_broken_json():
    client = TestClient(app)
    response = client.post(
        "/api/interop/import",
        json={"format": "coco", "data": "{not json", "width": 100, "height": 100},
    )
    assert response.status_code == 400
