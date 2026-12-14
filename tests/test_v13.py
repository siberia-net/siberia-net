from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from kardon.core import delta
from kardon.core import fts
from kardon.core import pdf_diff
from kardon.core import plugins
from fpdf import FPDF
from kardon.version import __version__


def _pdf(path: Path, lines: list[str]) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=14)
    for line in lines:
        pdf.cell(0, 10, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def test_version_is_consistent_across_packages():
    package = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    desktop = json.loads((ROOT / "desktop" / "package.json").read_text(encoding="utf-8"))
    conf = json.loads((ROOT / "desktop" / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    cargo = (ROOT / "desktop" / "src-tauri" / "Cargo.toml").read_text(encoding="utf-8")
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert package["version"] == desktop["version"] == conf["version"] == __version__
    assert re.search(r'^version = "' + re.escape(__version__) + r'"', cargo, re.MULTILINE)
    assert re.search(r'^version = "' + re.escape(__version__) + r'"', pyproject, re.MULTILINE)
    assert re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", __version__)


def test_wasm_plugin_normalizes_text_inside_sandbox():
    plugins.ensure_examples()
    plugin = plugins.get_plugin("normalize-text")
    assert plugin and plugin["runnable"] and plugin["enabled"]
    result = plugins.run("normalize-text", {"text": "  Привет   мир \r\n\r\n  тест  "})
    assert result["content"] == "Привет мир\nтест"
    assert result["sandbox"] == "wasmtime"
    assert result["output_bytes"] > 0


def test_plugin_install_accepts_only_declarative_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(plugins, "PLUGINS", tmp_path)
    installed = plugins.install(
        {
            "id": "custom-export",
            "name": "Свой экспорт",
            "type": "export",
            "api_version": 1,
            "version": "1.0",
            "entry": "findings_csv",
            "permissions": ["read:findings"],
            "description": "Тестовый декларативный экспорт.",
        }
    )
    assert installed["valid"] and installed["runnable"]
    try:
        plugins.install({"id": "bad", "type": "transform", "api_version": 1})
    except ValueError:
        pass
    else:
        raise AssertionError("WASM install must be rejected from UI")


def test_delta_backup_deduplicates_and_restores(tmp_path):
    data = tmp_path / "data"
    reports = data / "reports" / "RPT-TEST"
    reports.mkdir(parents=True)
    (reports / "kardon-report.json").write_text('{"title": "Тест"}', encoding="utf-8")
    db_path = data / "results.db"
    connection = sqlite3.connect(db_path)
    connection.execute("CREATE TABLE marker(value TEXT)")
    connection.execute("INSERT INTO marker VALUES ('before')")
    connection.commit()
    connection.close()

    first = delta.snapshot(data_dir=data, db_path=db_path, note="first")
    second = delta.snapshot(data_dir=data, db_path=db_path, note="second")
    assert first["id"] != second["id"]
    assert second["reused"] >= 1
    assert first["size_bytes"] > 0

    connection = sqlite3.connect(db_path)
    connection.execute("UPDATE marker SET value='after'")
    connection.commit()
    connection.close()
    (reports / "kardon-report.json").write_text('{"title": "Изменён"}', encoding="utf-8")

    restored = delta.restore(data_dir=data, db_path=db_path, snapshot_id=first["id"])
    assert restored["integrity"] == "ok"
    connection = sqlite3.connect(db_path)
    assert connection.execute("SELECT value FROM marker").fetchone()[0] == "before"
    connection.close()
    assert "Тест" in (reports / "kardon-report.json").read_text(encoding="utf-8")


def test_fts_search_finds_report_text(tmp_path):
    data = tmp_path / "data"
    reports = data / "reports" / "RPT-ALPHA"
    reports.mkdir(parents=True)
    payload = {
        "title": "Майский осмотр",
        "project": "Порламар",
        "generated_at": "2026-05-01T10:00:00+00:00",
        "frames": [
            {
                "source_id": "street.webp",
                "category": "objects",
                "detections": [{"class_name": "car"}],
                "reviews": {"0": {"decision": "confirm", "note": "проверено у дороги"}},
            }
        ],
    }
    (reports / "kardon-report.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    db_path = data / "results.db"
    sqlite3.connect(db_path).close()
    summary = fts.rebuild(data, db_path)
    assert summary["reports"] == 1
    found = fts.search(data, "Порламар")
    assert found and found[0]["kind"] == "report"
    assert "Порламар" in found[0]["title"] or "Порламар" in found[0]["snippet"]


def test_pdf_visual_diff_marks_changed_page(tmp_path):
    left = tmp_path / "left.pdf"
    right = tmp_path / "right.pdf"
    _pdf(left, ["KARDON inspection", "Object: bridge", "Findings: 2"])
    _pdf(right, ["KARDON inspection", "Object: bridge", "Findings: 4"])
    result = pdf_diff.compare(
        left_id="RPT-AAAA",
        right_id="RPT-BBBB",
        left_pdf=left,
        right_pdf=right,
        output_root=tmp_path / "diff",
    )
    assert result["left_pages"] == result["right_pages"] == 1
    assert result["changed_pages"] == 1
    page = result["pages"][0]
    assert page["changed"] is True
    assert page["changed_ratio"] > 0
    assert (tmp_path / "diff" / result["id"] / "diff-1.png").exists()
