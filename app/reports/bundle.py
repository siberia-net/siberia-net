"""Сборка отчёта рабочего пространства: PDF, CSV, JSON и ZIP."""

from __future__ import annotations

import csv
import io
import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from fpdf import FPDF
from PIL import Image

from reports.pdf import (
    ACCENT,
    BORDER,
    CATEGORY_LABEL,
    INK,
    MUTED,
    SANS_BOLD_CANDIDATES,
    SANS_CANDIDATES,
    MONO_BOLD_CANDIDATES,
    MONO_CANDIDATES,
    _ReportPDF,
    _first,
    _fmt_date,
    _kv,
    _section,
)
from schemas import FrameAnalysis

ROOT = Path(__file__).resolve().parents[2]
REPORT_ROOT = ROOT / "data" / "reports"
DECISION_LABEL = {"confirm": "подтверждено", "error": "ошибка", "defer": "отложено"}


def _frames(items: list[dict]) -> list[tuple[FrameAnalysis, dict]]:
    result = []
    for entry in items:
        analysis = entry.get("analysis")
        if analysis is None:
            continue
        item = analysis if isinstance(analysis, FrameAnalysis) else FrameAnalysis.from_dict(analysis)
        result.append((item, entry.get("reviews") or {}))
    return result


def _pdf(
    frames: list[tuple[FrameAnalysis, dict]],
    out: Path,
    title: str,
    project: str,
    note: str,
    comparisons: list[list[str]] | None = None,
) -> None:
    sans = _first(SANS_CANDIDATES)
    if not sans:
        raise RuntimeError("Не найден Unicode TTF-шрифт.")
    pdf = _ReportPDF(unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.add_font("Sans", "", sans)
    pdf.add_font("Sans", "B", _first(SANS_BOLD_CANDIDATES) or sans)
    pdf.add_font("Mono", "", _first(MONO_CANDIDATES) or sans)
    pdf.add_font("Mono", "B", _first(MONO_BOLD_CANDIDATES) or _first(MONO_CANDIDATES) or sans)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(14, 14, 14)

    pdf.add_page()
    pdf.set_font("Mono", "B", 10)
    pdf.set_text_color(*INK)
    pdf.cell(0, 5, "KARDON", new_x="LEFT", new_y="NEXT")
    pdf.set_font("Sans", size=7)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 4, "ENVIRONMENTAL INTELLIGENCE · РАБОЧЕЕ ПРОСТРАНСТВО", new_x="LEFT", new_y="NEXT")
    pdf.set_y(30)
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.8)
    pdf.line(pdf.l_margin, 34, pdf.w - pdf.r_margin, 34)
    pdf.set_line_width(0.2)
    pdf.set_y(42)
    pdf.set_font("Sans", "B", 24)
    pdf.multi_cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font("Sans", size=9)
    pdf.set_text_color(*MUTED)
    if project:
        pdf.cell(0, 5, f"Проект: {project}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, f"Сформирован: {_fmt_date(datetime.now(timezone.utc).isoformat())}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, f"Кадров в отчёте: {len(frames)}", new_x="LMARGIN", new_y="NEXT")
    if note:
        pdf.ln(2)
        pdf.set_text_color(*INK)
        pdf.multi_cell(0, 4.5, note, new_x="LMARGIN", new_y="NEXT")
    total_findings = sum(len(item.detections) for item, _ in frames)
    reviewed = sum(len(reviews) for _, reviews in frames)
    pdf.ln(4)
    _kv(pdf, "Всего находок", str(total_findings))
    _kv(pdf, "Проверено вручную", str(reviewed))
    pdf.ln(3)
    pdf.set_font("Sans", size=7.5)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(
        0, 3.8,
        "Локальный анализ отдельных гражданских фотографий. Уверенность детектора не является "
        "вероятностью присутствия объекта. Отметки проверки сделаны пользователем и хранятся "
        "отдельно от исходного вывода модели.",
        new_x="LMARGIN", new_y="NEXT",
    )

    by_id = {item.analysis_id: item for item, _ in frames}
    max_height = 0.0
    for pair in comparisons or []:
        ids = [entry for entry in pair if entry in by_id]
        if len(ids) != 2:
            continue
        pdf.add_page()
        _section(pdf, "00", "Сравнение осмотров")
        pdf.set_font("Sans", size=7.5)
        pdf.set_text_color(*MUTED)
        pdf.multi_cell(
            0, 4,
            "Кадры показаны рядом. Разные ракурсы и условия съёмки меняют число находок; "
            "это не подтверждает изменение на объекте.",
            new_x="LMARGIN", new_y="NEXT",
        )
        pdf.ln(3)
        y = pdf.get_y()
        left = pdf.l_margin
        right = pdf.l_margin + 90
        max_height = 0.0
        for slot, analysis_id in enumerate(ids):
            item = by_id[analysis_id]
            image = Path(item.image_path)
            width = 84.0
            height = 56.0
            if image.exists():
                try:
                    with Image.open(image) as probe:
                        height = width * probe.height / max(probe.width, 1)
                    pdf.image(str(image), x=(left if slot == 0 else right), y=y, w=width)
                except Exception:
                    height = 8
            else:
                height = 8
            max_height = max(max_height, height)
            caption_y = y + height + 3
            pdf.set_xy(left if slot == 0 else right, caption_y)
            pdf.set_font("Sans", "B", 8)
            pdf.set_text_color(*INK)
            pdf.multi_cell(width, 4, item.source_id or analysis_id, new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Mono", size=6.5)
            pdf.set_text_color(*MUTED)
            pdf.multi_cell(
                width, 3.6,
                f"{_fmt_date(item.created_at)}\n"
                f"находок: {len(item.detections)} · {CATEGORY_LABEL.get(item.category, item.category)}",
                new_x="LMARGIN", new_y="NEXT",
            )
        pdf.set_y(y + max_height + 26)

    for index, (item, reviews) in enumerate(frames, start=1):
        pdf.add_page()
        _section(pdf, f"{index:02d}", f"Кадр · {Path(item.image_path).name}")
        _kv(pdf, "ID анализа", item.analysis_id)
        _kv(pdf, "Источник", item.source_id or "—")
        _kv(pdf, "Дата анализа", _fmt_date(item.created_at))
        _kv(pdf, "Размер", f"{item.width} × {item.height} px")
        _kv(pdf, "Категория", CATEGORY_LABEL.get(item.category, item.category))
        _kv(pdf, "Модель", item.model.model_id)
        _kv(pdf, "Порог", "—" if item.model.threshold is None else f"{item.model.threshold:.2f}")
        image = Path(item.image_path)
        if image.exists():
            try:
                pdf.image(str(image), w=110)
                pdf.ln(3)
            except Exception:
                pdf.set_font("Sans", size=7.5)
                pdf.multi_cell(0, 4, "Изображение недоступно.")
        if item.detections:
            pdf.set_font("Sans", "B", 7.5)
            pdf.set_text_color(*INK)
            for width, label in ((28, "Класс"), (18, "Уверен."), (48, "bbox"), (58, "Проверка")):
                pdf.cell(width, 5.5, label, border="B")
            pdf.ln()
            pdf.set_font("Mono", size=7)
            for number, det in enumerate(item.detections):
                review = reviews.get(str(number)) or {}
                pdf.cell(28, 5, det.class_name, border="B")
                pdf.cell(18, 5, f"{det.confidence:.1%}", border="B")
                pdf.cell(48, 5, f"{det.x1:.0f},{det.y1:.0f}→{det.x2:.0f},{det.y2:.0f}", border="B")
                pdf.cell(58, 5, DECISION_LABEL.get(review.get("decision"), "не проверено"), border="B")
                pdf.ln()
        else:
            pdf.set_font("Sans", size=8)
            pdf.set_text_color(*MUTED)
            pdf.multi_cell(0, 4, "Находок нет. Оригинал сохранён в архиве.", new_x="LMARGIN", new_y="NEXT")

    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out))


def _csv(frames: list[tuple[FrameAnalysis, dict]], out: Path) -> None:
    with out.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow([
            "analysis_id", "source", "created_at", "class", "confidence",
            "x1", "y1", "x2", "y2", "review", "note",
        ])
        for item, reviews in frames:
            for number, det in enumerate(item.detections):
                review = reviews.get(str(number)) or {}
                writer.writerow([
                    item.analysis_id, item.source_id, item.created_at, det.class_name,
                    f"{det.confidence:.4f}", f"{det.x1:.0f}", f"{det.y1:.0f}",
                    f"{det.x2:.0f}", f"{det.y2:.0f}",
                    DECISION_LABEL.get(review.get("decision"), ""), review.get("note", ""),
                ])


def _json(frames: list[tuple[FrameAnalysis, dict]], out: Path, title: str, project: str) -> None:
    payload = {
        "title": title,
        "project": project,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "frames": [
            {**json.loads(item.to_json()), "reviews": reviews}
            for item, reviews in frames
        ],
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def build_bundle(
    items: list[dict],
    report_dir: str | Path,
    *,
    title: str,
    project: str = "",
    note: str = "",
    comparisons: list[list[str]] | None = None,
) -> dict:
    frames = _frames(items)
    if not frames:
        raise ValueError("Не выбрано ни одного готового кадра.")
    target = Path(report_dir)
    target.mkdir(parents=True, exist_ok=True)
    base = "kardon-report"
    pdf_path = target / f"{base}.pdf"
    csv_path = target / f"{base}.csv"
    json_path = target / f"{base}.json"
    zip_path = target / f"{base}.zip"
    _pdf(frames, pdf_path, title, project, note, comparisons)
    _csv(frames, csv_path)
    _json(frames, json_path, title, project)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in (pdf_path, csv_path, json_path):
            archive.write(path, path.name)
        for number, (item, _reviews) in enumerate(frames, start=1):
            image = Path(item.image_path)
            if image.exists():
                suffix = image.suffix.lower() or ".jpg"
                archive.write(image, f"frames/{number:02d}-{item.analysis_id}{suffix}")
    return {
        "title": title,
        "frames": len(frames),
        "findings": sum(len(item.detections) for item, _ in frames),
        "pdf": str(pdf_path),
        "csv": str(csv_path),
        "json": str(json_path),
        "zip": str(zip_path),
    }
