"""Civilian analytical PDF report (fpdf2, Unicode/Cyrillic)."""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

FONT_CANDIDATES = (
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)
BOLD_CANDIDATES = (
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)


def _first_existing(paths: tuple[str, ...]) -> str | None:
    for p in paths:
        if Path(p).exists():
            return p
    return None


class _Report(FPDF):
    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Report", size=8)
        self.set_text_color(120)
        self.cell(
            0,
            6,
            "Сеть Сибирь · гражданский офлайн-анализ изображений · не для управления БПЛА",
            align="C",
        )


def build_report(result: dict, out_path: str | Path) -> str:
    font = _first_existing(FONT_CANDIDATES)
    bold = _first_existing(BOLD_CANDIDATES)
    pdf = _Report(unit="mm", format="A4")
    if font:
        pdf.add_font("Report", "", font)
        pdf.add_font("Report", "B", bold or font)
    else:  # pragma: no cover - expected only on systems without any TTF font
        raise RuntimeError(
            "No Unicode TTF font found. Set a font path or install DejaVuSans/Arial."
        )

    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_font("Report", "B", 17)
    pdf.cell(0, 10, "Отчёт гражданского анализа изображения", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Report", size=9)
    pdf.set_text_color(110)
    pdf.cell(0, 5, f"ID анализа: {result.get('analysis_id', '')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, f"Время (UTC): {result.get('created_at', '')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, f"Источник кадра: {result.get('source_id', '')}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_text_color(0)
    pdf.set_font("Report", "B", 12)
    pdf.cell(0, 7, "1. Кадр", new_x="LMARGIN", new_y="NEXT")
    image = result.get("annotation_path") or result.get("image_path")
    if image and Path(image).exists():
        try:
            pdf.image(str(image), w=150)
        except Exception:
            pdf.set_font("Report", size=9)
            pdf.multi_cell(0, 5, f"Изображение недоступно: {image}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Report", size=9)
    pdf.multi_cell(
        0,
        5,
        new_x="LMARGIN",
        new_y="NEXT",
        text=f"Файл: {Path(str(result.get('image_path', ''))).name} · "
        f"{result.get('width', '?')}×{result.get('height', '?')} px · "
        f"sha256: {str(result.get('image_sha256', ''))[:16]}…",
    )
    pdf.ln(3)

    pdf.set_font("Report", "B", 12)
    pdf.cell(0, 7, "2. ML-оценка wildfire (классификация кадра)", new_x="LMARGIN", new_y="NEXT")
    clf = result.get("classification") or {}
    pdf.set_font("Report", size=9)
    if clf:
        prob = clf.get("probability")
        label = {
            "wildfire": "обнаружен сигнал wildfire",
            "clear": "сигнал не обнаружен",
        }.get(str(clf.get("label")), str(clf.get("label")))
        pdf.cell(80, 5.5, "Вероятность wildfire", border="B")
        pdf.cell(60, 5.5, f"{float(prob):.1%}" if prob is not None else "—", border="B")
        pdf.ln()
        pdf.cell(80, 5.5, "Порог решения", border="B")
        pdf.cell(60, 5.5, f"{float(clf.get('threshold', 0)):.2f}", border="B")
        pdf.ln()
        pdf.cell(80, 5.5, "Интерпретация", border="B")
        pdf.cell(60, 5.5, label, border="B")
        pdf.ln()
        pdf.multi_cell(
            0,
            5,
            "Модель классифицирует весь кадр и не локализует очаг; огонь и дым не разделяются. "
            "Вероятность ниже порога не исключает пожар.",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        if clf.get("model_id"):
            pdf.set_font("Report", size=8)
            pdf.multi_cell(
                0,
                4,
                f"Модель: {clf['model_id']} · лицензия {clf.get('license', '—')} · ONNX CPU",
                new_x="LMARGIN",
                new_y="NEXT",
            )
    else:
        pdf.multi_cell(
            0,
            5,
            "ML-модель недоступна; выполнена только индексная оценка растительности.",
            new_x="LMARGIN",
            new_y="NEXT",
        )
    pdf.ln(3)

    dets = result.get("detections") or []
    if dets:
        pdf.set_font("Report", "B", 12)
        pdf.cell(
            0, 7, "2b. Экспериментальные bbox-детекции", new_x="LMARGIN", new_y="NEXT"
        )
        pdf.set_font("Report", "B", 9)
        widths = (28, 22, 30, 30, 30)
        headers = ("Класс", "Уверен.", "x1", "y1", "x2 / y2")
        for w, h in zip(widths, headers):
            pdf.cell(w, 6, h, border=1)
        pdf.ln()
        pdf.set_font("Report", size=9)
        for d in dets:
            pdf.cell(widths[0], 6, str(d.get("class_name", "")), border=1)
            pdf.cell(widths[1], 6, f"{float(d.get('confidence', 0)):.1%}", border=1)
            pdf.cell(widths[2], 6, f"{float(d.get('x1', 0)):.0f}", border=1)
            pdf.cell(widths[3], 6, f"{float(d.get('y1', 0)):.0f}", border=1)
            pdf.cell(
                widths[4],
                6,
                f"{float(d.get('x2', 0)):.0f} / {float(d.get('y2', 0)):.0f}",
                border=1,
            )
            pdf.ln()
    pdf.ln(3)

    pdf.set_font("Report", "B", 12)
    pdf.cell(0, 7, "3. Растительность (индексная оценка RGB)", new_x="LMARGIN", new_y="NEXT")
    veg = result.get("vegetation") or {}
    pdf.set_font("Report", size=9)
    rows = [
        ("Доля растительности", veg.get("vegetation_fraction")),
        ("ExG средний", veg.get("exg_mean")),
        ("ExG на растительности", veg.get("exg_mean_on_vegetation")),
        ("VARI средний", veg.get("vari_mean")),
        ("GLI средний", veg.get("gli_mean")),
        ("Доля низкого тонуса", veg.get("low_vigor_fraction")),
    ]
    for label, value in rows:
        pdf.cell(80, 5.5, label, border="B")
        pdf.cell(60, 5.5, "—" if value is None else str(value), border="B")
        pdf.ln()
    quality = result.get("quality") or {}
    if quality:
        pdf.ln(1)
        pdf.multi_cell(
            0,
            5,
            new_x="LMARGIN",
            new_y="NEXT",
            text=f"Качество кадра (эвристика): {quality.get('score', '—')} · "
            f"яркость {quality.get('brightness', '—')} · "
            f"контраст {quality.get('contrast', '—')} · "
            f"резкость {quality.get('sharpness', '—')}",
        )
    pdf.ln(3)

    pdf.set_font("Report", "B", 12)
    pdf.cell(0, 7, "4. Ограничения и предупреждения", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Report", size=8.5)
    for item in result.get("limitations") or []:
        pdf.multi_cell(0, 4.6, f"• {item}", new_x="LMARGIN", new_y="NEXT")
    for item in result.get("warnings") or []:
        pdf.multi_cell(0, 4.6, f"! {item}", new_x="LMARGIN", new_y="NEXT")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out_path))
    return str(out_path)
