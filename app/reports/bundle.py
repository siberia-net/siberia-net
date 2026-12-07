"""Сборка отчёта рабочего пространства: PDF, CSV, JSON и ZIP."""

from __future__ import annotations

import csv
import io
import json
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont, ImageOps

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


BOX_COLORS = {
    "person": "#a8c39a",
    "car": "#e0b563",
    "truck": "#d98a75",
    "bus": "#8fb3cb",
    "motorcycle": "#c9a46a",
    "bicycle": "#b79cc9",
}


def _label_font(size: int) -> ImageFont.ImageFont:
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_boxes(picture: Image.Image, analysis: FrameAnalysis) -> None:
    if analysis.category != "objects" or not analysis.detections:
        return
    draw = ImageDraw.Draw(picture)
    scale_x = picture.width / max(analysis.width, 1)
    scale_y = picture.height / max(analysis.height, 1)
    line = max(4, picture.width // 300)
    font = _label_font(max(18, picture.width // 50))
    for detection in analysis.detections:
        x1 = max(0, detection.x1 * scale_x)
        y1 = max(0, detection.y1 * scale_y)
        x2 = min(picture.width, detection.x2 * scale_x)
        y2 = min(picture.height, detection.y2 * scale_y)
        color = BOX_COLORS.get(detection.class_name, "#ffffff")
        draw.rectangle((x1, y1, x2, y2), outline=color, width=line)
        label = f"{detection.class_name} {detection.confidence * 100:.0f}%"
        text_box = draw.textbbox((0, 0), label, font=font)
        text_w = text_box[2] - text_box[0] + 14
        text_h = text_box[3] - text_box[1] + 8
        ty = y1 - text_h if y1 - text_h > 0 else y1
        draw.rectangle((x1, ty, x1 + text_w, ty + text_h), fill=color)
        draw.text((x1 + 6, ty + 3), label, fill="#171319", font=font)


def _pdf_copy(
    image: Path,
    tmp: Path,
    analysis: FrameAnalysis | None = None,
    max_side: int = 1600,
    quality: int = 82,
) -> Path:
    if not image.exists():
        return image
    try:
        with Image.open(image) as src:
            picture = ImageOps.exif_transpose(src).convert("RGB")
            if analysis is not None:
                _draw_boxes(picture, analysis)
            picture.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            target = tmp / f"{image.stem}-{max_side}.jpg"
            picture.save(target, "JPEG", quality=quality, optimize=True)
            return target
    except Exception:
        return image


def _pdf(
    frames: list[tuple[FrameAnalysis, dict]],
    out: Path,
    title: str,
    project: str,
    note: str,
    comparisons: list[list[str]] | None = None,
    sections: list[str] | None = None,
    organization: dict | None = None,
    logo: Path | None = None,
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
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="kardon-pdf-", dir=str(out.parent)))

    pdf.add_page()
    pdf.set_font("Mono", "B", 10)
    pdf.set_text_color(*INK)
    pdf.cell(0, 5, "KARDON", new_x="LEFT", new_y="NEXT")
    pdf.set_font("Sans", size=7)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 4, "ENVIRONMENTAL INTELLIGENCE · ГРАЖДАНСКИЙ АНАЛИЗ", new_x="LEFT", new_y="NEXT")
    if organization and (organization.get("name") or organization.get("unit")):
        pdf.set_y(14)
        if logo and Path(logo).exists():
            try:
                pdf.image(str(logo), x=pdf.w - pdf.r_margin - 22, y=10, w=22)
            except Exception:  # noqa: BLE001 - отчёт остаётся пригодным без логотипа
                pass
        pdf.set_font("Sans", "B", 8)
        pdf.set_text_color(*INK)
        pdf.cell(0, 4, organization.get("name", ""), align="R", new_x="LMARGIN", new_y="NEXT")
        if organization.get("unit"):
            pdf.set_font("Sans", size=6.5)
            pdf.set_text_color(*MUTED)
            pdf.cell(0, 3.5, organization["unit"], align="R", new_x="LMARGIN", new_y="NEXT")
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
    if organization and organization.get("footer"):
        pdf.ln(2)
        pdf.set_font("Sans", size=7)
        pdf.set_text_color(*INK)
        pdf.multi_cell(0, 3.8, organization["footer"], new_x="LMARGIN", new_y="NEXT")

    by_id = {item.analysis_id: item for item, _ in frames}
    max_height = 0.0
    for pair in (comparisons or []) if not sections or "comparison" in sections else []:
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
            image = _pdf_copy(Path(item.image_path), tmp, item)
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

    frame_list = frames if not sections or "frames" in sections else []
    for index, (item, reviews) in enumerate(frame_list, start=1):
        pdf.add_page()
        _section(pdf, f"{index:02d}", f"Кадр · {Path(item.image_path).name}")
        _kv(pdf, "ID анализа", item.analysis_id)
        _kv(pdf, "Источник", item.source_id or "—")
        _kv(pdf, "Дата анализа", _fmt_date(item.created_at))
        _kv(pdf, "Размер", f"{item.width} × {item.height} px")
        _kv(pdf, "Категория", CATEGORY_LABEL.get(item.category, item.category))
        _kv(pdf, "Модель", item.model.model_id)
        _kv(pdf, "Порог", "—" if item.model.threshold is None else f"{item.model.threshold:.2f}")
        image = _pdf_copy(Path(item.image_path), tmp, item)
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

    if sections is None or "passport" in sections:
        pdf.add_page()
        _section(pdf, "P", "Паспорт кадров и ограничения")
        pdf.set_font("Sans", size=8)
        pdf.set_text_color(*MUTED)
        pdf.multi_cell(
            0, 4,
            "Паспорт фиксирует модель, порог, SHA-256 исходника, качество кадра и решения "
            "проверки. PDF подписывается отдельным файлом .sig; изменившийся PDF не пройдёт "
            "проверку подписи.",
            new_x="LMARGIN", new_y="NEXT",
        )
        pdf.ln(3)
        for item, reviews in frames:
            _kv(pdf, "Кадр", item.analysis_id)
            _kv(pdf, "SHA-256", item.image_sha256[:32] + "…")
            _kv(pdf, "Модель", f"{item.model.model_id} · {item.model.runtime}")
            if item.lat is not None and item.lon is not None:
                _kv(pdf, "Координаты", f"{item.lat:.5f}, {item.lon:.5f}")
            _kv(pdf, "Порог", "—" if item.model.threshold is None else f"{item.model.threshold:.2f}")
            quality = (getattr(item, "components", None) or {}).get("quality")
            if quality:
                _kv(pdf, "Качество", f"{quality.get('score', '—')} · {quality.get('status', '—')}")
            _kv(pdf, "Проверено", f"{len(reviews)} из {len(item.detections)} находок")
            for line in (item.limitations or [])[:2]:
                pdf.set_font("Sans", size=6.5)
                pdf.set_text_color(*MUTED)
                pdf.multi_cell(0, 3.4, "• " + line, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)

    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out))
    shutil.rmtree(tmp, ignore_errors=True)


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
    sections: list[str] | None = None,
    organization: dict | None = None,
    logo: Path | None = None,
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
    _pdf(frames, pdf_path, title, project, note, comparisons, sections, organization, logo)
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
