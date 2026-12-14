"""PDF-отчёт KARDON (fpdf2, кириллица, единая визуальная идентичность)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fpdf import FPDF

from kardon.core.schemas import FrameAnalysis

ROOT = Path(__file__).resolve().parents[2]

INK = (29, 35, 39)
MUTED = (110, 120, 122)
ACCENT = (145, 170, 131)
BORDER = (210, 216, 210)
SURFACE = (245, 246, 243)
RED = (178, 58, 58)
AMBER = (190, 145, 70)
GREEN = (74, 122, 78)
GRAY = (140, 148, 148)

SANS_CANDIDATES = (
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)
SANS_BOLD_CANDIDATES = (
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
MONO_CANDIDATES = (
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)
MONO_BOLD_CANDIDATES = (
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
)

CATEGORY_LABEL = {
    "wildfire": "СИГНАЛ WILDFIRE",
    "fire": "ОГОНЬ",
    "smoke": "ДЫМ",
    "fire_and_smoke": "ОГОНЬ И ДЫМ",
    "uncertain": "НЕОПРЕДЕЛЁННЫЙ РЕЗУЛЬТАТ",
    "clear": "СИГНАЛ НЕ ОБНАРУЖЕН",
    "unavailable": "МОДЕЛЬ НЕДОСТУПНА",
    "objects": "ОБЪЕКТЫ · ЛЮДИ И ТРАНСПОРТ",
    "vegetation": "РАСТИТЕЛЬНОСТЬ · RGB-ИНДЕКСЫ",
}
CATEGORY_COLOR = {
    "wildfire": RED,
    "fire": RED,
    "smoke": AMBER,
    "fire_and_smoke": RED,
    "uncertain": AMBER,
    "clear": GREEN,
    "unavailable": GRAY,
    "objects": ACCENT,
    "vegetation": GREEN,
}
STATUS_LABEL = {
    "complete": "завершён",
    "partial": "частичный (без ML)",
    "failed": "ошибка",
}


def _first(paths: tuple[str, ...]) -> str | None:
    for p in paths:
        if Path(p).exists():
            return p
    return None


class _ReportPDF(FPDF):
    def footer(self) -> None:
        self.set_y(-16)
        self.set_draw_color(*BORDER)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.set_y(-13)
        self.set_font("Mono", size=7)
        self.set_text_color(*MUTED)
        self.cell(120, 4, "KARDON · АНАЛИЗ ИЗОБРАЖЕНИЙ", align="L")
        self.cell(0, 4, f"{self.page_no()} / {{nb}}", align="R")
        self.set_y(-8.5)
        self.set_font("Sans", size=6.5)
        self.cell(
            0,
            3,
            "Локальный гражданский анализ. Не является оперативным заключением "
            "и не заменяет наземную проверку.",
            align="L",
        )


def _fmt_date(value: str) -> str:
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    except (ValueError, AttributeError):
        return value or "—"


def _section(pdf: FPDF, number: str, title: str) -> None:
    pdf.ln(4)
    pdf.set_font("Mono", "B", 8)
    pdf.set_text_color(*ACCENT)
    pdf.cell(9, 6, number)
    pdf.set_font("Sans", "B", 9.5)
    pdf.set_text_color(*INK)
    pdf.cell(0, 6, title.upper(), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*BORDER)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2)


def _kv(pdf: FPDF, label: str, value: str, width: float = 46) -> None:
    pdf.set_font("Sans", size=8)
    pdf.set_text_color(*MUTED)
    pdf.cell(width, 5, label)
    pdf.set_font("Mono", size=8)
    pdf.set_text_color(*INK)
    pdf.multi_cell(0, 5, value, new_x="LMARGIN", new_y="NEXT")


def build_report(
    analysis: FrameAnalysis | dict,
    out_path: str | Path,
    *,
    title: str = "Отчёт об анализе изображения",
) -> str:
    item = analysis if isinstance(analysis, FrameAnalysis) else FrameAnalysis.from_dict(analysis)
    sans = _first(SANS_CANDIDATES)
    sans_bold = _first(SANS_BOLD_CANDIDATES) or sans
    mono = _first(MONO_CANDIDATES) or sans
    mono_bold = _first(MONO_BOLD_CANDIDATES) or mono
    if not sans:
        raise RuntimeError("Не найден Unicode TTF-шрифт (Arial/DejaVu).")

    pdf = _ReportPDF(unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.add_font("Sans", "", sans)
    pdf.add_font("Sans", "B", sans_bold)
    pdf.add_font("Mono", "", mono)
    pdf.add_font("Mono", "B", mono_bold)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(14, 14, 14)
    pdf.add_page()

    # Шапка
    pdf.set_font("Mono", "B", 10)
    pdf.set_text_color(*INK)
    pdf.cell(0, 5, "KARDON", new_x="LEFT", new_y="NEXT")
    pdf.set_font("Sans", size=7)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 4, "ENVIRONMENTAL INTELLIGENCE", new_x="LEFT", new_y="NEXT")
    pdf.set_y(14)
    pdf.set_font("Mono", size=7)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 4, f"REPORT {item.analysis_id}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.8)
    pdf.line(pdf.l_margin, 24, pdf.w - pdf.r_margin, 24)
    pdf.set_line_width(0.2)
    pdf.set_y(28)

    pdf.set_font("Sans", "B", 16)
    pdf.set_text_color(*INK)
    pdf.multi_cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Sans", size=8)
    pdf.set_text_color(*MUTED)
    pdf.cell(
        0,
        4,
        "Локальный офлайн-анализ · гражданское экологическое применение",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    _section(pdf, "01", "Паспорт кадра")
    _kv(pdf, "ID отчёта", item.analysis_id)
    _kv(pdf, "Дата анализа", _fmt_date(item.created_at))
    _kv(pdf, "Источник", item.source_id or "—")
    _kv(pdf, "Файл", Path(item.image_path).name)
    _kv(pdf, "Размер", f"{item.width} × {item.height} px")
    _kv(pdf, "sha256", item.image_sha256[:32] + ("…" if len(item.image_sha256) > 32 else ""))
    _kv(pdf, "Статус", STATUS_LABEL.get(item.status, item.status))
    if item.lat is not None and item.lon is not None:
        _kv(pdf, "Координаты", f"{item.lat:.5f}, {item.lon:.5f}")

    _section(pdf, "02", "Результат ML-анализа")
    color = CATEGORY_COLOR.get(item.category, GRAY)
    y = pdf.get_y()
    pdf.set_fill_color(*color)
    pdf.rect(pdf.l_margin, y + 1, 3, 9, style="F")
    pdf.set_x(pdf.l_margin + 6)
    pdf.set_font("Sans", "B", 11)
    pdf.set_text_color(*INK)
    pdf.cell(0, 6, CATEGORY_LABEL.get(item.category, item.category), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(pdf.l_margin + 6)
    pdf.set_font("Sans", size=8)
    pdf.set_text_color(*MUTED)
    if item.category == "objects":
        pdf.cell(0, 4, f"Детекция объектов · найдено рамок: {len(item.detections)}", new_x="LMARGIN", new_y="NEXT")
    elif item.detections:
        pdf.cell(0, 4, f"Классификация кадра · рамки учебного детектора: {len(item.detections)}", new_x="LMARGIN", new_y="NEXT")
    elif item.model.task == "classification":
        pdf.cell(0, 4, "Классификация всего кадра · локализация отсутствует", new_x="LMARGIN", new_y="NEXT")
    elif item.model.task == "detection":
        pdf.cell(0, 4, f"Детекция · найдено объектов: {len(item.detections)}", new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 4, "ML-модель не запускалась", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    if item.confidence is not None:
        pdf.set_font("Mono", "B", 24)
        pdf.set_text_color(*INK)
        pdf.cell(32, 12, f"{item.confidence * 100:.1f}%", new_x="LEFT", new_y="NEXT")
        pdf.set_font("Sans", size=7)
        pdf.set_text_color(*MUTED)
        pdf.cell(
            0,
            4,
            (
                f"уверенность лучшей рамки · порог {item.model.threshold:.2f}"
                if item.category == "objects" and item.model.threshold is not None
                else f"уверенность модели · порог {item.model.threshold:.2f}"
                if item.model.threshold is not None
                else "уверенность модели"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(1)

    _kv(pdf, "Модель", item.model.model_id)
    _kv(pdf, "Версия", f"{item.model.version or '—'} · fp {(item.model.fingerprint or '—')[:12]}")
    _kv(pdf, "Задача", item.model.task)
    _kv(pdf, "Локализация", "bbox" if item.detections else "отсутствует")
    _kv(pdf, "Лицензия", item.model.license)
    uncertainty = item.uncertainty or {}
    if uncertainty:
        _kv(
            pdf,
            "Неопределённость",
            f"{uncertainty.get('score', '—')} ({uncertainty.get('level', '—')}) · эвристика, не калибровка",
        )
    components = item.components or {}
    if components:
        parts = [
            f"{name}: {(components.get(name) or {}).get('status', '—')}"
            for name in ("quality", "classification", "fire_smoke", "localization", "vegetation", "uncertainty", "objects")
        ]
        _kv(pdf, "Компоненты", " · ".join(parts))
    fire_smoke = (components.get("fire_smoke") or {})
    if fire_smoke.get("status") == "ok":
        probs = fire_smoke.get("probabilities") or {}
        prob_text = " · ".join(f"{k}: {float(v):.0%}" for k, v in probs.items())
        _kv(pdf, "Огонь/дым", prob_text)
        _kv(
            pdf,
            "Модель огня/дыма",
            f"{fire_smoke.get('model_id')} · v{fire_smoke.get('version') or '—'} · "
            f"fp {(fire_smoke.get('fingerprint') or '—')[:12]} · "
            f"conf {float(fire_smoke.get('confidence') or 0):.2f}",
        )
    if item.detections:
        pdf.ln(1)
        pdf.set_font("Sans", "B", 8)
        pdf.set_text_color(*INK)
        widths = (30, 24, 64)
        for w, h in zip(widths, ("Класс", "Уверен.", "bbox x1,y1 → x2,y2")):
            pdf.cell(w, 5.5, h, border="B")
        pdf.ln()
        pdf.set_font("Mono", size=7.5)
        for det in item.detections:
            pdf.cell(widths[0], 5, det.class_name, border="B")
            pdf.cell(widths[1], 5, f"{det.confidence:.1%}", border="B")
            pdf.cell(
                widths[2],
                5,
                f"{det.x1:.0f},{det.y1:.0f} → {det.x2:.0f},{det.y2:.0f}",
                border="B",
            )
            pdf.ln()

    image_path = Path(item.image_path)
    annotation = Path(item.annotation_path) if item.annotation_path else None
    if annotation is not None and not annotation.is_absolute():
        annotation = ROOT / annotation
    if image_path.exists() or (annotation and annotation.exists()):
        _section(pdf, "03", "Изображение")
        images = [("Оригинал", image_path)]
        if annotation and annotation.exists():
            images.append(("Результат", annotation))
        width = 82 if len(images) == 2 else 118
        y0 = pdf.get_y()
        for idx, (label, path) in enumerate(images):
            if not path.exists():
                continue
            x = pdf.l_margin + idx * (width + 8)
            pdf.set_xy(x, y0)
            pdf.set_font("Sans", size=7)
            pdf.set_text_color(*MUTED)
            pdf.cell(width, 4, label, new_x="LEFT", new_y="NEXT")
            try:
                pdf.image(str(path), x=x, y=y0 + 5, w=width)
            except Exception:
                pdf.set_font("Sans", size=7.5)
                pdf.set_xy(x, y0 + 5)
                pdf.multi_cell(width, 4, "Изображение недоступно")
        pdf.set_y(y0 + 5 + width * 0.60 + 3)

    veg = item.vegetation or {}
    _section(pdf, "04", "Растительность · индексная оценка RGB")
    rows = [
        ("Доля растительности", veg.get("vegetation_fraction")),
        ("ExG средний", veg.get("exg_mean")),
        ("ExG на растительности", veg.get("exg_mean_on_vegetation")),
        ("VARI средний", veg.get("vari_mean")),
        ("GLI средний", veg.get("gli_mean")),
        ("Доля низкого тонуса", veg.get("low_vigor_fraction")),
        ("Качество кадра", (item.quality or {}).get("score")),
    ]
    semantic = veg.get("semantic") or {}
    if semantic.get("vegetation_fraction") is not None:
        rows.append(("Сегментация DPT, растительность", semantic.get("vegetation_fraction")))
        rows.append(("Модель сегментации", f"{semantic.get('model_id')} · {semantic.get('license')}"))
    pdf.set_font("Sans", size=8)
    for label, value in rows:
        pdf.set_text_color(*MUTED)
        pdf.cell(74, 5, label, border="B")
        pdf.set_text_color(*INK)
        pdf.set_font("Mono", size=8)
        pdf.cell(30, 5, "—" if value is None else str(value), border="B", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Sans", size=8)
    if veg.get("disclaimer"):
        pdf.ln(1.5)
        pdf.set_font("Sans", size=7)
        pdf.set_text_color(*MUTED)
        pdf.multi_cell(0, 3.8, str(veg["disclaimer"]), new_x="LMARGIN", new_y="NEXT")

    _section(pdf, "05", "Ограничения и предупреждения")
    pdf.set_font("Sans", size=7.6)
    pdf.set_text_color(*INK)
    for text in item.limitations or []:
        pdf.multi_cell(0, 3.9, f"— {text}", new_x="LMARGIN", new_y="NEXT")
    for text in item.warnings or []:
        pdf.set_text_color(*MUTED)
        pdf.multi_cell(0, 3.9, f"! {text}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(*INK)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(out_path))
    return str(out_path)
