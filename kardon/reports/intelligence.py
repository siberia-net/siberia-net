"""Professional field, economics, period and BioLab reports (fpdf2 + CSV)."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kardon.core.report_templates import ACCENT, INK, LINE, MUTED, SANS, SANS_BOLD, _first

GREEN = (86, 122, 82)
RED = (171, 76, 58)


class ReportUnavailable(RuntimeError):
    """No Unicode TTF font is available."""


def _font_pair() -> tuple[str, str]:
    sans = _first(SANS)
    if not sans:
        raise ReportUnavailable("Не найден Unicode TTF-шрифт для PDF.")
    return sans, _first(SANS_BOLD) or sans


def _pdf():
    try:
        from fpdf import FPDF
    except ImportError as error:
        raise ReportUnavailable("fpdf2 не установлен.") from error
    sans, bold = _font_pair()

    class Pdf(FPDF):
        def footer(self) -> None:
            self.set_y(-14)
            self.set_draw_color(*LINE)
            self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
            self.set_y(-11)
            self.set_font("Sans", size=7)
            self.set_text_color(*MUTED)
            self.cell(120, 4, "KARDON · локальный агрономический анализ")
            self.cell(0, 4, f"{self.page_no()} / {{nb}}", align="R")

    pdf = Pdf(unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(True, margin=20)
    pdf.set_margins(16, 15, 16)
    pdf.add_font("Sans", "", sans)
    pdf.add_font("Sans", "B", bold)
    pdf.add_page()
    return pdf


def _header(pdf, title: str, subtitle: str = "", org: dict[str, Any] | None = None) -> None:
    org = org or {}
    pdf.set_font("Sans", "B", 9)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 5, "KARDON", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Sans", "B", 20)
    pdf.set_text_color(*INK)
    pdf.multi_cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Sans", size=9)
    pdf.set_text_color(*MUTED)
    meta = [subtitle] if subtitle else []
    if org.get("name"):
        meta.append(str(org["name"]))
    if org.get("unit"):
        meta.append(str(org["unit"]))
    meta.append(f"Сформировано: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}")
    pdf.multi_cell(0, 5, " · ".join(meta), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.8)
    y = pdf.get_y() + 2
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.set_line_width(0.2)
    pdf.set_y(y + 5)


def _section(pdf, title: str) -> None:
    if pdf.get_y() > pdf.h - 45:
        pdf.add_page()
    pdf.ln(3)
    pdf.set_font("Sans", "B", 11)
    pdf.set_text_color(*INK)
    pdf.cell(0, 6, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*LINE)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2)


def _body(pdf, text: str, size: int = 9, color: tuple[int, int, int] = INK) -> None:
    pdf.set_font("Sans", size=size)
    pdf.set_text_color(*color)
    pdf.multi_cell(0, 5, text, new_x="LMARGIN", new_y="NEXT")


def _kv(pdf, label: str, value: object, label_w: float = 58) -> None:
    pdf.set_font("Sans", size=8.5)
    pdf.set_text_color(*MUTED)
    pdf.cell(label_w, 5.5, label)
    pdf.set_font("Sans", size=8.5)
    pdf.set_text_color(*INK)
    pdf.multi_cell(0, 5.5, str(value) if value not in (None, "") else "—", new_x="LMARGIN", new_y="NEXT")


def _simple_table(
    pdf,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float],
    *,
    font_size: float = 7.6,
) -> None:
    """Row-safe table: each cell is a short single line truncated to width."""
    def fit(text: object, width: float) -> str:
        limit = max(4, int(width / (font_size * 0.52)))
        value = str(text if text is not None else "—").replace("\n", " ")
        return value if len(value) <= limit else value[: limit - 1] + "…"

    def draw_header() -> None:
        pdf.set_font("Sans", "B", 7.3)
        pdf.set_text_color(*MUTED)
        pdf.set_fill_color(243, 241, 235)
        for header, width in zip(headers, widths, strict=False):
            pdf.cell(width, 6, fit(header, width), border="B", fill=True)
        pdf.ln(6)
        pdf.set_font("Sans", size=font_size)
        pdf.set_text_color(*INK)

    draw_header()
    for row in rows:
        if pdf.get_y() > pdf.h - 24:
            pdf.add_page()
            draw_header()
        for value, width in zip(row, widths, strict=False):
            pdf.cell(width, 5.6, fit(value, width), border="B")
        pdf.ln(5.6)
    pdf.ln(1)


def _table(
    pdf,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float],
    *,
    font_size: float = 7.6,
) -> None:
    _simple_table(pdf, headers, rows, widths, font_size=font_size)


def _limitations(pdf, items: list[str]) -> None:
    _section(pdf, "Ограничения")
    for item in items:
        _body(pdf, f"• {item}", size=8, color=MUTED)
    pdf.ln(1)


def _signature(pdf) -> None:
    if pdf.get_y() > pdf.h - 35:
        pdf.add_page()
    pdf.ln(8)
    pdf.set_draw_color(*LINE)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 72, pdf.get_y())
    pdf.ln(1.5)
    _body(pdf, "Специалист / ответственный за выводы", size=8, color=MUTED)


CHART_COLORS = [
    (86, 122, 82),
    (194, 142, 56),
    (70, 100, 122),
    (171, 76, 58),
    (117, 84, 143),
    (47, 117, 102),
]


def _chart_bar_rows(
    pdf,
    title: str,
    subtitle: str,
    rows: list[tuple[str, float]],
    unit: str,
    color: tuple[int, int, int] = (86, 122, 82),
) -> None:
    """Light-theme horizontal bar chart drawn with vector PDF primitives."""
    if not rows:
        return
    if pdf.get_y() > 235:
        pdf.add_page()
    pdf.set_font("Sans", "B", size=9)
    pdf.set_text_color(*INK)
    pdf.cell(0, 6, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Sans", size=7.2)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 4.5, subtitle, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)
    label_w, bar_max, value_w = 58.0, 86.0, 28.0
    x0 = pdf.l_margin
    max_value = max(abs(value) for _, value in rows) or 1.0
    row_h = 6.8
    pdf.set_draw_color(*LINE)
    pdf.line(x0, pdf.get_y(), x0 + label_w + bar_max + value_w, pdf.get_y())
    for label, value in rows:
        y = pdf.get_y() + 1.0
        pdf.set_xy(x0, y)
        pdf.set_font("Sans", size=7.2)
        pdf.set_text_color(*INK)
        pdf.cell(label_w - 2, row_h - 1.5, label[:38], align="R")
        bar_x = x0 + label_w
        bar_w = max(0.8, (abs(value) / max_value) * bar_max)
        pdf.set_fill_color(235, 232, 224)
        pdf.rect(bar_x, y + 0.7, bar_max, row_h - 2.6, "F")
        pdf.set_fill_color(*color)
        pdf.rect(bar_x, y + 0.7, bar_w, row_h - 2.6, "F")
        pdf.set_xy(bar_x + bar_max + 2, y)
        pdf.set_font("Sans", "B", size=7.2)
        pdf.set_text_color(*INK)
        pdf.cell(value_w, row_h - 1.5, value_text(value, unit))
        pdf.set_y(pdf.get_y() + row_h)
    pdf.set_draw_color(*LINE)
    pdf.line(x0, pdf.get_y(), x0 + label_w + bar_max + value_w, pdf.get_y())
    pdf.ln(2)


def value_text(value: float, unit: str) -> str:
    text = f"{value:,.0f}".replace(",", " ")
    return f"{text} {unit}".strip()


def _chart_scenarios(pdf, scenarios: list[dict[str, Any]]) -> None:
    if not scenarios:
        return
    if pdf.get_y() > 225:
        pdf.add_page()
    pdf.set_font("Sans", "B", size=9)
    pdf.set_text_color(*INK)
    pdf.cell(0, 6, "Сценарии: потенциальные и предотвратимые потери, ₽", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Sans", size=7.2)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 4.5, "Светлая тема экспорта · источник: экономическое ядро KARDON; сценарный расчёт по допущениям", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)
    x0 = pdf.l_margin
    label_w, bar_max, value_w = 34.0, 112.0, 30.0
    max_value = max(
        max(float(s.get("potential_loss_rub") or 0), float(s.get("prevented_loss_rub") or 0)) for s in scenarios
    ) or 1.0
    y = pdf.get_y()
    for index, scenario in enumerate(scenarios):
        pdf.set_xy(x0, y)
        pdf.set_font("Sans", size=7.2)
        pdf.set_text_color(*INK)
        pdf.cell(label_w - 2, 6, str(scenario.get("label") or "")[:22], align="R")
        potential = float(scenario.get("potential_loss_rub") or 0)
        prevented = float(scenario.get("prevented_loss_rub") or 0)
        pdf.set_fill_color(*CHART_COLORS[3])
        pdf.rect(x0 + label_w, y + 0.5, max(0.8, potential / max_value * bar_max), 2.3, "F")
        pdf.set_fill_color(*CHART_COLORS[0])
        pdf.rect(x0 + label_w, y + 3.1, max(0.8, prevented / max_value * bar_max), 2.3, "F")
        pdf.set_xy(x0 + label_w + bar_max + 2, y + 1.2)
        pdf.set_font("Sans", size=6.8)
        pdf.set_text_color(*INK)
        pdf.cell(value_w, 4, value_text(potential, "₽"))
        y += 7.2
    pdf.set_y(y)
    pdf.set_draw_color(*LINE)
    pdf.line(x0, pdf.get_y(), x0 + label_w + bar_max + value_w, pdf.get_y())
    legend_y = pdf.get_y() + 2
    pdf.set_fill_color(*CHART_COLORS[3])
    pdf.rect(x0, legend_y + 1, 4, 2.2, "F")
    pdf.set_xy(x0 + 5.5, legend_y)
    pdf.set_font("Sans", size=6.8)
    pdf.set_text_color(*MUTED)
    pdf.cell(30, 4, "Потенциальные")
    pdf.set_fill_color(*CHART_COLORS[0])
    pdf.rect(x0 + 42, legend_y + 1, 4, 2.2, "F")
    pdf.set_xy(x0 + 47.5, legend_y)
    pdf.cell(30, 4, "Предотвратимые")
    pdf.set_y(legend_y + 5)
    pdf.ln(1.5)


def _chart_biolab_dynamics(pdf, dynamics: list[dict[str, Any]], trait: str = "damage_pct") -> None:
    series: list[tuple[str, list[tuple[int, float]]]] = []
    days: set[int] = set()
    values: list[float] = []
    for entry in dynamics:
        points: list[tuple[int, float]] = []
        for point in entry.get("points") or []:
            value = (point.get("means") or {}).get(trait)
            if isinstance(value, (int, float)):
                points.append((int(point.get("day_index") or 0), float(value)))
                days.add(int(point.get("day_index") or 0))
                values.append(float(value))
        if points:
            series.append((str(entry.get("group_name") or "—"), points))
    if not series or len(days) < 1:
        return
    if pdf.get_y() > 205:
        pdf.add_page()
    pdf.set_font("Sans", "B", size=9)
    pdf.set_text_color(*INK)
    pdf.cell(0, 6, "Динамика повреждений по дням, %", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Sans", size=7.2)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 4.5, "Средние по независимым растениям · светло-серая тема экспорта", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)
    x0 = pdf.l_margin + 9
    top = pdf.get_y() + 2
    plot_w, plot_h = 112.0, 46.0
    y_max = max(values or [1.0]) * 1.15 or 1.0
    day_list = sorted(days)
    d_min, d_max = day_list[0], day_list[-1]
    def px(day: int) -> float:
        if d_max == d_min:
            return x0 + plot_w / 2
        return x0 + (day - d_min) / (d_max - d_min) * plot_w
    def py(value: float) -> float:
        return top + (1 - value / y_max) * plot_h
    pdf.set_draw_color(*LINE)
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = py(y_max * tick)
        pdf.line(x0, y, x0 + plot_w, y)
        pdf.set_font("Sans", size=6.2)
        pdf.set_text_color(*MUTED)
        pdf.set_xy(x0 - 9, y - 1.6)
        pdf.cell(8, 3.5, f"{y_max * tick:.1f}", align="R")
    pdf.set_text_color(*INK)
    for day in day_list:
        pdf.set_xy(px(day) - 6, top + plot_h + 1.5)
        pdf.set_font("Sans", size=6.2)
        pdf.cell(12, 3.5, f"д {day}", align="C")
    pdf.set_draw_color(*LINE)
    pdf.line(x0, top + plot_h, x0 + plot_w, top + plot_h)
    pdf.line(x0, top, x0, top + plot_h)
    for index, (name, points) in enumerate(series):
        color = CHART_COLORS[index % len(CHART_COLORS)]
        pdf.set_draw_color(*color)
        pdf.set_fill_color(*color)
        pdf.set_line_width(0.7)
        ordered = sorted(points)
        for (day_a, value_a), (day_b, value_b) in zip(ordered, ordered[1:]):
            pdf.line(px(day_a), py(value_a), px(day_b), py(value_b))
        for day, value in ordered:
            pdf.circle(px(day), py(value), 1.0, "F")
        legend_x = x0 + plot_w + 6
        legend_y = top + index * 5.2
        pdf.rect(legend_x, legend_y + 1.1, 3.4, 2.0, "F")
        pdf.set_xy(legend_x + 4.8, legend_y)
        pdf.set_font("Sans", size=6.6)
        pdf.set_text_color(*INK)
        pdf.cell(34, 4, name[:24])
    pdf.set_line_width(0.2)
    pdf.set_y(top + plot_h + 9)
    pdf.set_font("Sans", size=6.8)
    pdf.set_text_color(*MUTED)
    pdf.cell(
        0,
        4,
        "Источник: BioLab, средние по растениям; повторные снимки одного растения усреднены. "
        "Наблюдательные данные, не причинный эффект.",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(1)


def _pct(value: object) -> str:
    if not isinstance(value, (int, float)):
        return "—"
    return f"{round(float(value) * 100)}%"


def _money(value: object) -> str:
    if not isinstance(value, (int, float)):
        return "—"
    return f"{float(value):,.0f} ₽".replace(",", " ")


def build_field_report_pdf(detail: dict[str, Any], org: dict[str, Any] | None = None) -> bytes:
    field = detail["field"]
    observations = detail.get("observations") or []
    confirmed = [
        o for o in observations if o.get("review_status") in ("confirmed", "corrected")
    ]
    pending = [
        o for o in observations
        if o.get("review_status") in ("pending", "deferred", "needs_survey")
    ]
    rejected = [o for o in observations if o.get("review_status") == "rejected"]
    econ = detail.get("economics") or {}
    pdf = _pdf()
    _header(
        pdf,
        "Отчёт по полю",
        f"{field.get('name', '')} · {field.get('crop') or 'культура не указана'} · "
        f"{field.get('season') or 'сезон не указан'} · {field.get('area_ha')} га",
        org,
    )

    _section(pdf, "1. Резюме")
    if confirmed:
        conclusion = (
            f"Подтверждено специалистом наблюдений: {len(confirmed)}. "
            f"Ожидают проверки: {len(pending)}. Отклонено: {len(rejected)}."
        )
    elif observations:
        conclusion = (
            f"Подтверждённых наблюдений пока нет. Сохранено предположений модели: {len(observations)}; "
            "их нельзя использовать как установленные факты без проверки специалистом."
        )
    else:
        conclusion = "Сохранённых наблюдений по полю пока нет — данных недостаточно для выводов."
    _body(pdf, conclusion)
    latest: dict[str, Any] | None = next(
        (
            o for o in observations if o.get("review_status") in ("confirmed", "corrected")
        ),
        None,
    )
    if latest:
        _kv(
            pdf,
            "Последнее подтверждённое",
            f"{latest.get('corrected_disease') or latest.get('disease')} · "
            f"{str(latest.get('reviewed_at') or latest.get('created_at'))[:10]} · "
            f"{latest.get('reviewer') or 'специалист не указан'}",
        )

    _section(pdf, "2. Сведения о поле")
    _kv(pdf, "Поле", f"{field.get('name')} ({field.get('field_id')})")
    _kv(pdf, "Культура / сезон", f"{field.get('crop') or '—'} / {field.get('season') or '—'}")
    _kv(pdf, "Площадь", f"{field.get('area_ha')} га")
    if field.get("soil"):
        _kv(pdf, "Почва", field.get("soil"))
    if field.get("notes"):
        _kv(pdf, "Заметки", field.get("notes"))

    _section(pdf, f"3. Подтверждённые результаты ({len(confirmed)})")
    if not confirmed:
        _body(pdf, "Нет подтверждённых результатов.", size=8.5, color=MUTED)
    else:
        rows = []
        for item in confirmed[:80]:
            corrected = item.get("review_status") == "corrected"
            rows.append(
                [
                    str(item.get("reviewed_at") or item.get("created_at") or "")[:10],
                    f"{item.get('corrected_crop') or item.get('crop')} · {item.get('corrected_disease') or item.get('disease')}",
                    "исправлено" if corrected else "подтверждено",
                    str(item.get("reviewer") or "—"),
                    str(item.get("review_note") or "—"),
                ]
            )
        _simple_table(
            pdf,
            ["Дата", "Культура · признак", "Статус", "Проверил", "Комментарий"],
            rows,
            [22, 58, 25, 27, 36],
            font_size=7.4,
        )

    _section(pdf, f"4. Требуют проверки — предположения модели ({len(pending)})")
    if not pending:
        _body(pdf, "Очередь проверки по полю пуста.", size=8.5, color=MUTED)
    else:
        rows = []
        for item in pending[:100]:
            rows.append(
                [
                    str(item.get("created_at") or "")[:10],
                    f"{item.get('crop')} · {item.get('disease')}",
                    _pct(item.get("confidence")),
                    str(item.get("model") or "—"),
                    str((item.get("evidence") or {}).get("label") or "—"),
                ]
            )
        _simple_table(
            pdf,
            ["Дата", "Предположение модели", "Уверен.", "Модель", "Доказательный статус"],
            rows,
            [22, 62, 17, 39, 32],
            font_size=7.4,
        )

    _section(pdf, "5. Экономика: измеренные данные и предположения")
    measured = econ.get("measured") or {}
    survey = econ.get("survey_cost") or {}
    efficiency = econ.get("efficiency") or {}
    _kv(
        pdf,
        "Измерено",
        f"площадь {measured.get('area_ha', field.get('area_ha'))} га · обследований {measured.get('surveys', 0)} · "
        f"наблюдений {measured.get('observations_total', len(observations))} · "
        f"подтверждено {measured.get('observations_confirmed', len(confirmed))}",
    )
    _kv(
        pdf,
        "Расчётная стоимость",
        f"{_money(survey.get('total_rub'))} · {_money(survey.get('per_ha_rub'))}/га · "
        f"труд {_money(survey.get('labor_rub'))}, транспорт {_money(survey.get('travel_rub'))}",
    )
    _kv(
        pdf,
        "Разница по сценарию (до минус после)",
        f"{efficiency.get('saved_hours', 0)} ч · {_money(efficiency.get('saved_rub'))} "
        "при указанных допущениях",
    )
    scenarios = econ.get("loss_scenarios") or []
    if scenarios:
        _body(
            pdf,
            "Сценарии потенциальных потерь без мониторинга: "
            + "; ".join(
                f"{s.get('label')} {s.get('loss_pct')}% — {_money(s.get('potential_loss_rub'))} "
                f"(предотвратимо при допущении {s.get('response_effectiveness_pct')}%: {_money(s.get('prevented_loss_rub'))})"
                for s in scenarios
            ),
            size=8,
        )
    _body(pdf, "Ставки, часы, урожайность, цена и проценты потерь — редактируемые предположения; это не гарантия окупаемости.", size=7.6, color=MUTED)

    timeline = detail.get("timeline") or {}
    changes = timeline.get("confirmed_changes") or []
    series = timeline.get("series") or []
    if changes or series:
        _section(pdf, "6. Динамика наблюдений и съёмок")
        if changes:
            _body(pdf, "Подтверждённые изменения:", size=8.5)
            for change in changes[:8]:
                _body(pdf, f"— {change.get('date') or '—'}: {change.get('text')}", size=8)
        if series:
            rows = []
            for item in series[:16]:
                means = item.get("means") or {}
                fraction = means.get("vegetation_fraction")
                delta_info = item.get("change_from_previous") or {}
                delta = (delta_info.get("deltas") or {}).get("vegetation_fraction")
                conditions = "сопоставимо" if delta_info.get("comparable") else "; ".join(delta_info.get("warnings") or ["нет предыдущей съёмки"]).replace("средняя яркость", "яркость").replace("контраст кадров", "контраст").replace("съёмки сделаны", "съёмки")
                rows.append(
                    [
                        str(item.get("date") or "—"),
                        str(item.get("name") or "—"),
                        str(item.get("frames") or 0),
                        str(round(float(fraction) * 100, 1)) if isinstance(fraction, (int, float)) else "—",
                        f"{delta * 100:+.1f}" if isinstance(delta, (int, float)) else "—",
                        (conditions or "—")[:42],
                    ]
                )
            _simple_table(
                pdf,
                ["Дата", "Съёмка", "Кадров", "Растит., %", "Δ, п.п.", "Сопоставимость условий"],
                rows,
                [20, 40, 15, 22, 18, 53],
                font_size=7.2,
            )
            _body(
                pdf,
                "RGB-индексы ExG/VARI/GLI не являются NDVI или мультиспектральными измерениями; "
                "сравнение показано только для оценки динамики и не устанавливает причины изменений.",
                size=7.4,
                color=MUTED,
            )
        _section(pdf, "7. Исходные данные и проверяемость")
    else:
        _section(pdf, "6. Исходные данные и проверяемость")
    hashes = [o.get("image_sha256") for o in observations if o.get("image_sha256")]
    models = sorted({str(o.get("model") or "") for o in observations if o.get("model")})
    _kv(pdf, "Снимков с SHA-256", str(len(hashes)))
    _kv(pdf, "Модели", ", ".join(models) if models else "—")
    _kv(pdf, "Отклонено специалистом", str(len(rejected)))
    _limitations(pdf, detail.get("limitations") or [
        "Модель может ошибаться; агрономическое решение принимает специалист.",
        "Неподтверждённые записи являются предположениями модели и отделены от подтверждённых результатов.",
        "Демонстрационные данные являются синтетическими и не относятся к реальному хозяйству.",
    ])
    _signature(pdf)
    return bytes(pdf.output())


def field_report_csv(detail: dict[str, Any]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow([
        "observation_id", "created_at", "crop_model", "disease_model", "confidence",
        "review_status", "corrected_crop", "corrected_disease", "evidence_state",
        "evidence_label", "reviewer", "reviewed_at", "review_note", "model",
        "image_sha256", "source_quality", "priority_or_note",
    ])
    for item in detail.get("observations") or []:
        evidence = item.get("evidence") or {}
        writer.writerow([
            item.get("id"),
            item.get("created_at"),
            item.get("crop"),
            item.get("disease"),
            item.get("confidence"),
            item.get("review_status"),
            item.get("corrected_crop") or "",
            item.get("corrected_disease") or "",
            evidence.get("state") or "",
            evidence.get("label") or "",
            item.get("reviewer") or "",
            item.get("reviewed_at") or "",
            item.get("review_note") or "",
            item.get("model") or "",
            item.get("image_sha256") or "",
            (evidence.get("source_quality") or {}).get("level") or "",
            " ".join(evidence.get("reasons") or []),
        ])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def build_economics_pdf(econ: dict[str, Any], org: dict[str, Any] | None = None) -> bytes:
    field = econ.get("field") or {}
    measured = econ.get("measured") or {}
    survey = econ.get("survey_cost") or {}
    efficiency = econ.get("efficiency") or {}
    plan = econ.get("plan_vs_actual") or {}
    pdf = _pdf()
    _header(
        pdf,
        "Экономический отчёт по полю",
        f"{field.get('name')} · {field.get('area_ha')} га · {field.get('crop') or 'культура не указана'}",
        org,
    )
    _section(pdf, "1. Измеренные исходные данные")
    _table(
        pdf,
        ["Показатель", "Значение", "Тип данных"],
        [
            ["Площадь поля", f"{measured.get('area_ha')} га", "измерено (паспорт поля)"],
            ["Обследований", str(measured.get("surveys", 0)), "измерено (серии/даты)"],
            ["Наблюдений растений", str(measured.get("observations_total", 0)), "измерено (журнал)"],
            ["Подтверждено специалистом", str(measured.get("observations_confirmed", 0)), "измерено (проверки)"],
            ["Исправлено специалистом", str(measured.get("observations_corrected", 0)), "измерено (проверки)"],
            ["Записей обслуживания техники", str(measured.get("service_records", 0)), "измерено (журнал ТО)"],
            ["Стоимость обслуживания техники", _money(measured.get("service_cost_total")), "измерено (журнал ТО, всё хозяйство)"],
        ],
        [72, 42, 64],
    )

    _section(pdf, "2. Стоимость обследования и анализа")
    _table(
        pdf,
        ["Компонент", "Сумма, ₽", "На гектар, ₽"],
        [
            ["Полевые часы и дорога", _money(survey.get("labor_rub")), _money(None)],
            ["Транспорт", _money(survey.get("travel_rub")), _money(None)],
            ["Обработка данных", _money(survey.get("processing_rub")), _money(None)],
            ["Стоимость KARDON на поле", _money(survey.get("kardon_rub")), _money(None)],
            ["Итого", _money(survey.get("total_rub")), _money(survey.get("per_ha_rub"))],
        ],
        [78, 48, 52],
    )
    _kv(pdf, "Базовый ручной сценарий", f"{_money((econ.get('baseline') or {}).get('total_rub'))} · {(econ.get('baseline') or {}).get('per_ha_rub')} ₽/га")
    _kv(pdf, "Разница по сценарию (до минус после)", f"{efficiency.get('saved_hours', 0)} ч за период · {_money(efficiency.get('saved_rub'))}")
    per_survey = econ.get("per_survey") or {}
    _kv(
        pdf,
        "Базовый процесс на 1 обследование",
        f"{per_survey.get('before_hours', 0)} ч · {_money(per_survey.get('before_cost_rub'))}",
    )
    _kv(
        pdf,
        "С KARDON на 1 обследование",
        f"{per_survey.get('after_hours', 0)} ч · {_money(per_survey.get('after_cost_rub'))} "
        f"(плюс стоимость KARDON на поле {_money(per_survey.get('field_software_cost_rub'))})",
    )
    if not measured.get("surveys"):
        _body(
            pdf,
            "Обследований в журнале нет — итог по полю не рассчитан; показан справочный расчёт на одно обследование.",
            color=MUTED,
        )
    _chart_bar_rows(
        pdf,
        "Структура стоимости обследований, ₽",
        "Светлая тема экспорта · статьи рассчитаны по допущениям пользователя",
        [
            ("Полевые часы", float(survey.get("field_labor_rub") or survey.get("labor_rub") or 0)),
            ("Дорога (время)", float(survey.get("travel_labor_rub") or 0)),
            ("Транспорт", float(survey.get("travel_rub") or 0)),
            ("Обработка в KARDON", float(survey.get("processing_rub") or 0)),
            ("Стоимость KARDON", float(survey.get("kardon_rub") or 0)),
            ("Итого", float(survey.get("total_rub") or 0)),
        ],
        "₽",
    )

    _section(pdf, "3. План и факт")
    if plan.get("available"):
        _body(
            pdf,
            f"Плановый бюджет: {_money(plan.get('planned_cost_rub'))}. "
            f"Расчётный факт: {_money(plan.get('actual_cost_rub'))}. "
            f"Отклонение: {_money(plan.get('delta_rub'))}.",
        )
    else:
        _body(pdf, "Плановый бюджет не задан — сравнение план/факт недоступно.", color=MUTED)

    _section(pdf, "4. Сценарии потенциальных потерь")
    rows = []
    for scenario in econ.get("loss_scenarios") or []:
        rows.append([
            str(scenario.get("label")),
            f"{scenario.get('loss_pct')}%",
            _money(scenario.get("potential_loss_rub")),
            _money(scenario.get("prevented_loss_rub")),
            f"{scenario.get('response_effectiveness_pct')}%",
        ])
    _table(
        pdf,
        ["Сценарий", "Потери, %", "Потенциальные потери", "Предотвратимо (допущение)", "Эффективность реакции"],
        rows,
        [28, 22, 42, 48, 38],
    )
    _chart_scenarios(pdf, econ.get("loss_scenarios") or [])

    _section(pdf, "5. Допущения (редактируемые)")
    labels = econ.get("assumption_labels") or {}
    rows = []
    for key, value in (econ.get("assumptions") or {}).items():
        rows.append([str(labels.get(key, key)), str(value), "предположение"])
    _table(pdf, ["Параметр", "Значение", "Тип данных"], rows, [100, 38, 40], font_size=7.3)
    _limitations(pdf, econ.get("limitations") or [])
    _signature(pdf)
    return bytes(pdf.output())


def economics_csv(econ: dict[str, Any]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["section", "metric", "value", "unit", "kind"])
    field = econ.get("field") or {}
    writer.writerow(["field", "field_id", field.get("field_id", ""), "", "measured"])
    writer.writerow(["field", "name", field.get("name", ""), "", "measured"])
    writer.writerow(["field", "area_ha", field.get("area_ha", ""), "ha", "measured"])
    for key, value in (econ.get("measured") or {}).items():
        writer.writerow(["measured", key, value, "", "measured"])
    for key, value in (econ.get("survey_cost") or {}).items():
        writer.writerow(["survey_cost", key, value, "rub", "calculated_from_assumptions"])
    for key, value in (econ.get("baseline") or {}).items():
        writer.writerow(["baseline", key, value, "rub/h", "calculated_from_assumptions"])
    for key, value in (econ.get("efficiency") or {}).items():
        writer.writerow(["efficiency", key, value, "", "calculated_from_assumptions"])
    for key, value in (econ.get("per_survey") or {}).items():
        unit = "h" if "hours" in key else "rub"
        writer.writerow(["per_survey", key, value, unit, "calculated_from_assumptions"])
    for key, value in (econ.get("plan_vs_actual") or {}).items():
        writer.writerow(["plan_vs_actual", key, value, "rub", "calculated_from_assumptions"])
    for scenario in econ.get("loss_scenarios") or []:
        for key, value in scenario.items():
            writer.writerow(["scenario", f"{scenario.get('id')}.{key}", value, "rub/%", "assumption"])
    for key, value in (econ.get("assumptions") or {}).items():
        writer.writerow(["assumption", key, value, "", "editable_assumption"])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def build_period_report_pdf(
    date_from: str,
    date_to: str,
    fields: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    econ: dict[str, Any],
    org: dict[str, Any] | None = None,
) -> bytes:
    pdf = _pdf()
    _header(pdf, "Отчёт за период", f"{date_from or 'начало'} — {date_to or 'сегодня'}", org)
    confirmed = [o for o in observations if o.get("review_status") in ("confirmed", "corrected")]
    pending = [o for o in observations if o.get("review_status") in ("pending", "deferred", "needs_survey")]
    totals = econ.get("totals") or {}
    _section(pdf, "1. Резюме")
    _body(
        pdf,
        f"Полей в паспортах: {len(fields)}. Наблюдений за период: {len(observations)}; "
        f"подтверждено: {len(confirmed)}; ожидают проверки: {len(pending)}. "
        f"Площадь: {totals.get('area_ha', 0)} га. Расчётная стоимость обследований: "
        f"{_money(totals.get('survey_cost_rub'))} ({_money(totals.get('cost_per_ha_rub'))}/га).",
    )
    _section(pdf, "2. Поля")
    rows = [
        [
            str(f.get("name") or f.get("field_id")),
            str(f.get("crop") or "—"),
            str(f.get("season") or "—"),
            str(f.get("area_ha") or "—"),
            str((f.get("project_id") or "—")),
        ]
        for f in fields
    ]
    if rows:
        _table(pdf, ["Поле", "Культура", "Сезон", "Площадь, га", "Связанный проект"], rows, [52, 32, 22, 26, 46], font_size=7.5)
    else:
        _body(pdf, "Полей пока нет.", color=MUTED)
    _section(pdf, f"3. Подтверждённые наблюдения за период ({len(confirmed)})")
    if confirmed:
        rows = [
            [
                str(o.get("reviewed_at") or o.get("created_at") or "")[:10],
                str(o.get("corrected_crop") or o.get("crop") or ""),
                str(o.get("corrected_disease") or o.get("disease") or ""),
                str(o.get("reviewer") or "—"),
                "исправлено" if o.get("review_status") == "corrected" else "подтверждено",
            ]
            for o in confirmed[:120]
        ]
        _table(pdf, ["Дата", "Культура", "Признак", "Проверил", "Статус"], rows, [24, 34, 58, 30, 28], font_size=7.4)
    else:
        _body(pdf, "Подтверждённых наблюдений за период нет — выводы ограничены.", color=MUTED)
    _section(pdf, "4. Экономика и ограничения")
    scenarios = econ.get("loss_scenarios") or []
    if scenarios:
        _body(
            pdf,
            "Сценарии потенциальных потерь по всем полям: "
            + "; ".join(f"{s.get('label')}: {_money(s.get('potential_loss_rub'))} (предотвратимо {_money(s.get('prevented_loss_rub'))})" for s in scenarios),
            size=8.5,
        )
    _limitations(pdf, econ.get("limitations") or [])
    _signature(pdf)
    return bytes(pdf.output())


def build_biolab_pdf(detail: dict[str, Any]) -> bytes:
    study = detail["study"]
    groups = detail.get("groups") or []
    observations = detail.get("observations") or []
    comparisons = detail.get("comparisons") or []
    pdf = _pdf()
    _header(pdf, "Отчёт BioLab", f"{study.get('name')} · {study.get('crop') or 'культура не указана'}")
    _section(pdf, "1. Исследование")
    _kv(pdf, "Название", study.get("name"))
    _kv(pdf, "Культура", study.get("crop") or "—")
    _kv(pdf, "Гипотеза / вопрос", study.get("hypothesis") or "—")
    _kv(pdf, "Условия измерения", study.get("conditions") or "—")
    design = study.get("design") or {}
    design_labels = detail.get("design_labels") or {}
    for key, value in design.items():
        _kv(pdf, f"Дизайн · {design_labels.get(key, key)}", value)
    calibration_summary = detail.get("calibration_summary") or {}
    if calibration_summary:
        _kv(
            pdf,
            "Контроль калибровки",
            f"{calibration_summary.get('status', '—')}: {calibration_summary.get('calibrated_photos', 0)} из "
            f"{calibration_summary.get('total_photos', 0)} снимков; px/см: "
            f"{', '.join(str(v) for v in calibration_summary.get('values_px_per_cm') or []) or '—'}",
        )
    _kv(pdf, "Заметки", study.get("notes") or "—")
    method = detail.get("method") or {}
    units_total = sum(int(group.get("units") or 0) for group in groups)
    _kv(pdf, "Данные", f"групп: {len(groups)} · растений: {units_total} · снимков: {len(observations)}")
    if method:
        _kv(pdf, "Версия метода", f"{method.get('algorithm_version', '—')} · статистика {method.get('stats_version', '—')}")
        _kv(pdf, "Единица сравнения", method.get("independent_unit") or "—")
    _kv(pdf, "Протокол", "kardon.biolab-protocol/1 (JSON доступен в карточке исследования)")
    _section(pdf, "2. Группы и средние значения")
    if groups:
        rows = []
        for group in groups:
            traits = group.get("traits") or {}
            def t(key: str, stat: str = "mean") -> str:
                value = (traits.get(key) or {}).get(stat)
                return str(value) if value is not None else "—"
            rows.append([
                str(group.get("name")),
                str(group.get("n")),
                t("damage_pct"),
                t("chlorosis_pct"),
                t("necrosis_pct"),
                t("green_pct"),
                t("visible_plant_area_pct"),
                t("leaf_area_cm2"),
            ])
        _table(
            pdf,
            ["Группа", "n", "Поврежд., %", "Хлороз, %", "Некроз, %", "Зелёные, %", "Площадь, %", "Площадь, см²"],
            rows,
            [28, 8, 21, 20, 20, 21, 22, 22],
            font_size=7.3,
        )
    else:
        _body(pdf, "Группы ещё не добавлены.", color=MUTED)
    _section(pdf, "3. Сравнение групп (Welch, Mann–Whitney, поправка Холма)")
    available = [c for c in comparisons if c.get("available")]
    if available:
        rows = []
        for comp in sorted(available, key=lambda c: float(c.get("p_holm") or c.get("p_value") or 1))[:24]:
            mann = comp.get("mann_whitney") or {}
            ci_low, ci_high = comp.get("diff_ci95_low"), comp.get("diff_ci95_high")
            diff_text = (
                f"{comp.get('diff')} [{ci_low}; {ci_high}]"
                if ci_low is not None and ci_high is not None
                else str(comp.get("diff"))
            )
            rows.append([
                f"{comp.get('group_a_name')} ↔ {comp.get('group_b_name')}",
                str(comp.get("label")),
                f"{comp.get('n_a')} / {comp.get('n_b')}",
                diff_text,
                str(comp.get("p_value")),
                str(comp.get("p_holm") if comp.get("p_holm") is not None else "—"),
                str(comp.get("cohens_d")),
                str(comp.get("hedges_g", "—")),
                str(mann.get("p_value") if mann.get("available") else "—"),
            ])
        _table(
            pdf,
            ["Группы", "Признак", "n A/B", "Разность [95% ДИ]", "p Welch", "p Холм", "d", "g", "p MW"],
            rows,
            [26, 33, 11, 32, 17, 17, 13, 13, 15],
            font_size=6.6,
        )
        _body(
            pdf,
            "n — число независимых растений (повторные снимки с одной меткой усреднены). "
            "95% ДИ разности — по t-критическому Уэлча; g Хеджеса — поправка d Коэна на малую выборку. "
            "p Холм — поправка на множественные сравнения внутри признака. "
            "Различия наблюдательные и не доказывают причинный эффект.",
            size=7.5,
            color=MUTED,
        )
    else:
        _body(pdf, "Недостаточно данных для сравнения: нужно минимум по 2 независимых растения в группах.", color=MUTED)
    _section(pdf, "4. Динамика по дням")
    dynamics = detail.get("dynamics") or []
    if any(dyn.get("points") for dyn in dynamics):
        for dyn in dynamics:
            if not dyn.get("points"):
                continue
            _body(pdf, f"{dyn.get('group_name')}: " + "; ".join(
                f"день {p.get('day_index')} (n={p.get('n')}): повреждения "
                f"{(p.get('means') or {}).get('damage_pct', '—')}%"
                for p in dyn["points"]
            ), size=8)
    else:
        _body(pdf, "Временные точки не добавлены.", color=MUTED)
    _chart_biolab_dynamics(pdf, dynamics)
    _section(pdf, "5. Метод и ограничения")
    _body(
        pdf,
        "Относительные признаки видимого изображения: ExG-маска зелёного, жёлтые и бурые "
        "пиксели листовой маски, форма по рамке и периметру. Фон оценивается по краям кадра; "
        "на сложном фоне и без калибровки результаты ориентировочные. "
        f"Метод: {method.get('algorithm_version', 'biolab-pixels-1')}, "
        f"статистика: {method.get('stats_version', 'biolab-stats-3')}. "
        "Повторные снимки одного растения объединяются; p-value скорректированы поправкой Холма. "
        "Выводы не доказывают причинный эффект.",
        size=8,
    )
    _limitations(pdf, detail.get("limitations") or [])
    _signature(pdf)
    return bytes(pdf.output())


def write_simple_csv(path: Path, headers: list[str], rows: list[list[object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)
