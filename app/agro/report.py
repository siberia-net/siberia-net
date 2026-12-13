"""PDF work order for an approved agro plan.

The document is an internal task sheet, not a legal act. It states the model,
the operator and the synthetic-data caveat explicitly.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.report_templates import ACCENT, INK, LINE, MUTED, SANS, SANS_BOLD, _first

from .contracts import MissionPlan, Sector


class ReportUnavailable(RuntimeError):
    """No Unicode font is available for a readable Russian PDF."""


def _font() -> tuple[str, str]:
    sans = _first(SANS)
    if not sans:
        raise ReportUnavailable('нет Unicode TTF-шрифта для PDF')
    return sans, _first(SANS_BOLD) or sans


def _section(pdf, title: str) -> None:
    if pdf.get_y() > pdf.h - 45:
        pdf.add_page()
    pdf.ln(4)
    pdf.set_font('Sans', 'B', 11)
    pdf.set_text_color(*INK)
    pdf.cell(0, 6, title, new_x='LMARGIN', new_y='NEXT')
    pdf.set_draw_color(*LINE)
    pdf.set_line_width(0.2)
    y = pdf.get_y()
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.ln(2)


def _table_header(pdf) -> None:
    pdf.set_font('Sans', 'B', 8)
    pdf.set_text_color(*MUTED)
    pdf.cell(18, 6, 'Сектор', border='B')
    pdf.cell(52, 6, 'Культура', border='B')
    pdf.cell(22, 6, 'Риск', border='B', align='R')
    pdf.cell(26, 6, 'Объём, л', border='B', align='R')
    pdf.cell(26, 6, 'Борт', border='B')
    pdf.cell(26, 6, 'Приоритет', border='B', align='R', new_x='LMARGIN', new_y='NEXT')
    pdf.set_text_color(*INK)


def build_plan_pdf(
    plan: MissionPlan,
    sectors: Mapping[str, Sector],
) -> bytes:
    try:
        from fpdf import FPDF
    except ImportError as error:
        raise ReportUnavailable('fpdf2 не установлен') from error

    sans, bold = _font()
    pdf = FPDF(unit='mm', format='A4')
    pdf.set_auto_page_break(True, margin=18)
    pdf.set_margins(18, 16, 18)
    pdf.add_font('Sans', '', sans)
    pdf.add_font('Sans', 'B', bold)
    pdf.add_page()

    pdf.set_font('Sans', '', 8)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 5, 'KARDON · офлайн-аналитика', new_x='LMARGIN', new_y='NEXT')
    pdf.set_font('Sans', 'B', 18)
    pdf.set_text_color(*INK)
    pdf.cell(0, 9, 'Задание на обработку секторов', new_x='LMARGIN', new_y='NEXT')
    pdf.set_font('Sans', '', 9)
    pdf.set_text_color(*MUTED)
    pdf.cell(
        0,
        5,
        f'План {plan.plan_id} · утвердил: {plan.approved_by or "не утверждён"}',
        new_x='LMARGIN',
        new_y='NEXT',
    )
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.7)
    y = pdf.get_y() + 2
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.set_y(y + 6)

    _section(pdf, 'Сводка')
    pdf.set_font('Sans', '', 9)
    total_l = sum(task.volume_l for task in plan.treat_tasks)
    lines = [
        ('Секторов в плане', str(len(plan.treat_tasks) + len(plan.scout_tasks))),
        ('Обработка', f'{len(plan.treat_tasks)} задач, {total_l:.1f} л'),
        ('Разведка', f'{len(plan.scout_tasks)} задач (без расхода жидкости)'),
        ('Пропущено', str(len([k for k in plan.skipped if not k.startswith("_")]))),
    ]
    for label, value in lines:
        pdf.set_text_color(*MUTED)
        pdf.cell(52, 6, label)
        pdf.set_text_color(*INK)
        pdf.cell(0, 6, value, new_x='LMARGIN', new_y='NEXT')

    _section(pdf, 'Очередь обработки')
    _table_header(pdf)
    pdf.set_font('Sans', '', 8)
    for task in plan.treat_tasks:
        if pdf.get_y() > pdf.h - 30:
            pdf.add_page()
            _table_header(pdf)
            pdf.set_font('Sans', '', 8)
        sector = sectors.get(task.sector_id)
        priority = 1 if task.risk >= 0.7 else 2 if task.risk >= 0.4 else 3
        pdf.cell(18, 6, task.sector_id)
        pdf.cell(52, 6, (sector.crop if sector else '—')[:28])
        pdf.cell(22, 6, f'{task.risk:.2f}', align='R')
        pdf.cell(26, 6, f'{task.volume_l:.1f}', align='R')
        pdf.cell(26, 6, task.drone_id)
        pdf.cell(
            26,
            6,
            str(priority),
            align='R',
            new_x='LMARGIN',
            new_y='NEXT',
        )

    if plan.scout_tasks:
        _section(pdf, 'Разведка')
        pdf.set_font('Sans', '', 8)
        for task in plan.scout_tasks:
            sector = sectors.get(task.sector_id)
            pdf.cell(18, 6, task.sector_id)
            pdf.cell(52, 6, (sector.crop if sector else '—')[:28])
            pdf.cell(26, 6, task.drone_id)
            pdf.cell(26, 6, f'риск {task.risk:.2f}')
            pdf.cell(30, 6, 'доп. снимок', new_x='LMARGIN', new_y='NEXT')

    _section(pdf, 'Ограничения')
    pdf.set_font('Sans', '', 8)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(
        0,
        5,
        'План построен на синтетическом демо-поле. Модель риска — эвристика '
        'heuristic-v1, не обученный CatBoost. Задание носит аналитический '
        'характер: решение о выезде и обработке принимает специалист. '
        'Аэродрон не получает команд из этого документа.',
        new_x='LMARGIN',
        new_y='NEXT',
    )

    pdf.ln(10)
    pdf.set_draw_color(*LINE)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 70, pdf.get_y())
    pdf.ln(2)
    pdf.set_font('Sans', '', 8)
    pdf.cell(0, 5, 'Подпись специалиста', new_x='LMARGIN', new_y='NEXT')

    return bytes(pdf.output())
