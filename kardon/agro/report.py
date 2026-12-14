"""PDF work order for an approved agro plan.

The document is an internal task sheet, not a legal act. It states the model,
the operator and the synthetic-data caveat explicitly.
"""

from __future__ import annotations

from collections.abc import Mapping

from kardon.core.report_templates import ACCENT, INK, LINE, MUTED, SANS, SANS_BOLD, _first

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


def build_field_pdf(
    field: dict[str, object],
    observations: list[dict[str, object]],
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
    pdf.cell(0, 9, 'Паспорт поля', new_x='LMARGIN', new_y='NEXT')
    pdf.set_font('Sans', '', 9)
    pdf.set_text_color(*MUTED)
    pdf.cell(
        0, 5, f'{field.get("name", "")} · {field.get("field_id", "")}',
        new_x='LMARGIN', new_y='NEXT',
    )
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.7)
    y = pdf.get_y() + 2
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.set_y(y + 6)

    _section(pdf, 'Сведения')
    pdf.set_font('Sans', '', 9)
    rows = [
        ('Культура', field.get('crop') or '—'),
        ('Сезон', field.get('season') or '—'),
        ('Площадь', f'{field.get("area_ha", 0)} га'),
        ('Почва', field.get('soil') or '—'),
        ('Заметки', field.get('notes') or '—'),
    ]
    for label, value in rows:
        pdf.set_text_color(*MUTED)
        pdf.cell(40, 6, label)
        pdf.set_text_color(*INK)
        pdf.multi_cell(0, 6, str(value), new_x='LMARGIN', new_y='NEXT')

    _section(pdf, 'Наблюдения')
    if not observations:
        pdf.set_font('Sans', '', 9)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 6, 'Пока нет сохранённых наблюдений.', new_x='LMARGIN', new_y='NEXT')
    else:
        pdf.set_font('Sans', 'B', 8)
        pdf.set_text_color(*MUTED)
        pdf.cell(24, 6, 'Дата', border='B')
        pdf.cell(64, 6, 'Культура / болезнь', border='B')
        pdf.cell(24, 6, 'Уверен.', border='B', align='R')
        pdf.cell(30, 6, 'Сектор', border='B')
        pdf.cell(0, 6, 'Модель', border='B', new_x='LMARGIN', new_y='NEXT')
        pdf.set_text_color(*INK)
        pdf.set_font('Sans', '', 8)
        for item in observations:
            if pdf.get_y() > pdf.h - 30:
                pdf.add_page()
            pdf.cell(24, 6, str(item.get('created_at', ''))[:10])
            pdf.cell(64, 6, f'{item.get("crop", "")} · {item.get("disease", "")}'[:40])
            pdf.cell(
                24, 6,
                f'{round(float(item.get("confidence", 0)) * 100)}%',
                align='R',
            )
            pdf.cell(30, 6, str(item.get('sector_id', '')))
            pdf.cell(0, 6, str(item.get('model', '')), new_x='LMARGIN', new_y='NEXT')

    _section(pdf, 'Ограничения')
    pdf.set_font('Sans', '', 8)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(
        0, 5,
        'Документ собран из сохранённых записей KARDON. Модель может ошибаться; '
        'агрономические решения принимает специалист. Данные демо-поля являются '
        'синтетическими.',
        new_x='LMARGIN', new_y='NEXT',
    )

    pdf.ln(10)
    pdf.set_draw_color(*LINE)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 70, pdf.get_y())
    pdf.ln(2)
    pdf.set_font('Sans', '', 8)
    pdf.cell(0, 5, 'Подпись специалиста', new_x='LMARGIN', new_y='NEXT')
    return bytes(pdf.output())


def build_farm_pdf(
    fields: list[dict[str, object]],
    observations: list[dict[str, object]],
    plans: list[dict[str, object]],
    equipment: list[dict[str, object]],
    service: list[dict[str, object]],
) -> bytes:
    """Сводка хозяйства: поля, наблюдения, планы, техника и работы."""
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
    pdf.cell(0, 9, 'Сводка хозяйства', new_x='LMARGIN', new_y='NEXT')
    pdf.set_font('Sans', '', 9)
    pdf.set_text_color(*MUTED)
    pdf.cell(
        0, 5,
        'Собрано из записей приложения на дату формирования',
        new_x='LMARGIN', new_y='NEXT',
    )
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.7)
    y = pdf.get_y() + 2
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.set_y(y + 6)

    area = sum(float(field.get('area_ha') or 0) for field in fields)
    review = sum(1 for item in observations if item.get('needs_review'))
    confirmed = sum(
        1 for item in observations if item.get('review_status') == 'confirmed'
    )
    last_plan = plans[0] if plans else None
    total_cost = sum(float(item.get('cost') or 0) for item in service)

    _section(pdf, 'Сводка')
    pdf.set_font('Sans', '', 9)
    rows = [
        ('Полей', f'{len(fields)} · {area:.1f} га'),
        ('Наблюдений', f'{len(observations)} · требуют проверки: {review} · подтверждено: {confirmed}'),
        ('Планов', str(len(plans))),
        ('Техники', str(len(equipment))),
        ('Стоимость работ', f'{total_cost:,.0f}'.replace(',', ' ') + ' ₽'),
    ]
    if last_plan:
        rows.append((
            'Последний план',
            f'{last_plan.get("plan_id", "")} · {last_plan.get("state", "")}',
        ))
    for label, value in rows:
        pdf.set_text_color(*MUTED)
        pdf.cell(46, 6, label)
        pdf.set_text_color(*INK)
        pdf.multi_cell(0, 6, str(value), new_x='LMARGIN', new_y='NEXT')

    _section(pdf, 'Поля')
    if not fields:
        pdf.set_font('Sans', '', 9)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 6, 'Полей нет.', new_x='LMARGIN', new_y='NEXT')
    else:
        pdf.set_font('Sans', 'B', 8)
        pdf.set_text_color(*MUTED)
        pdf.cell(70, 6, 'Поле', border='B')
        pdf.cell(46, 6, 'Культура', border='B')
        pdf.cell(20, 6, 'Сезон', border='B')
        pdf.cell(0, 6, 'Площадь, га', border='B', align='R', new_x='LMARGIN', new_y='NEXT')
        pdf.set_font('Sans', '', 8)
        pdf.set_text_color(*INK)
        for field in fields:
            if pdf.get_y() > pdf.h - 30:
                pdf.add_page()
            pdf.cell(70, 6, str(field.get('name', ''))[:44])
            pdf.cell(46, 6, str(field.get('crop', ''))[:28])
            pdf.cell(20, 6, str(field.get('season', '')))
            pdf.cell(
                0, 6, f'{float(field.get("area_ha") or 0):g}',
                align='R', new_x='LMARGIN', new_y='NEXT',
            )

    _section(pdf, 'Техника')
    if not equipment:
        pdf.set_font('Sans', '', 9)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 6, 'Техники нет.', new_x='LMARGIN', new_y='NEXT')
    else:
        pdf.set_font('Sans', 'B', 8)
        pdf.set_text_color(*MUTED)
        pdf.cell(70, 6, 'Название', border='B')
        pdf.cell(34, 6, 'Тип', border='B')
        pdf.cell(24, 6, 'Моточасы', border='B', align='R')
        pdf.cell(0, 6, 'Следующее ТО', border='B', new_x='LMARGIN', new_y='NEXT')
        pdf.set_font('Sans', '', 8)
        pdf.set_text_color(*INK)
        for item in equipment:
            if pdf.get_y() > pdf.h - 30:
                pdf.add_page()
            pdf.cell(70, 6, str(item.get('name', ''))[:44])
            pdf.cell(34, 6, str(item.get('kind', ''))[:20])
            pdf.cell(24, 6, f'{float(item.get("hours") or 0):g}', align='R')
            pdf.cell(
                0, 6,
                f'{item.get("next_service") or "—"} · {item.get("status") or ""}',
                new_x='LMARGIN', new_y='NEXT',
            )

    _section(pdf, 'Ограничения')
    pdf.set_font('Sans', '', 8)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(
        0, 5,
        'Сводка описывает только сохранённые в KARDON записи. Она не заменяет '
        'бухгалтерскую отчётность, акты выполненных работ и заключения '
        'специалистов. Диагнозы модели требуют подтверждения агронома.',
        new_x='LMARGIN', new_y='NEXT',
    )

    pdf.ln(10)
    pdf.set_draw_color(*LINE)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 70, pdf.get_y())
    pdf.ln(2)
    pdf.set_font('Sans', '', 8)
    pdf.cell(0, 5, 'Подпись руководителя', new_x='LMARGIN', new_y='NEXT')
    return bytes(pdf.output())


def build_service_pdf(
    equipment: Mapping[str, object],
    items: list[dict[str, object]],
) -> bytes:
    """Сервисный отчёт по одной единице техники."""
    try:
        from fpdf import FPDF
    except ImportError as error:
        raise ReportUnavailable('fpdf2 не установлен') from error

    kinds = {'maintenance': 'ТО', 'repair': 'Ремонт', 'inspection': 'Осмотр'}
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
    pdf.cell(0, 9, 'Сервисный отчёт', new_x='LMARGIN', new_y='NEXT')
    pdf.set_font('Sans', '', 9)
    pdf.set_text_color(*MUTED)
    pdf.cell(
        0, 5,
        f'{equipment.get("name", "")} · {equipment.get("equipment_id", "")}',
        new_x='LMARGIN', new_y='NEXT',
    )
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.7)
    y = pdf.get_y() + 2
    pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
    pdf.set_y(y + 6)

    _section(pdf, 'Сведения')
    pdf.set_font('Sans', '', 9)
    rows = [
        ('Тип', equipment.get('kind') or '—'),
        ('Серийный номер', equipment.get('serial') or '—'),
        ('Год выпуска', equipment.get('year') or '—'),
        ('Моточасы', f'{equipment.get("hours", 0)} ч'),
        ('Статус', equipment.get('status') or '—'),
        ('Следующее ТО', equipment.get('next_service') or '—'),
    ]
    for label, value in rows:
        pdf.set_text_color(*MUTED)
        pdf.cell(46, 6, label)
        pdf.set_text_color(*INK)
        pdf.multi_cell(0, 6, str(value), new_x='LMARGIN', new_y='NEXT')

    _section(pdf, 'Журнал работ')
    if not items:
        pdf.set_font('Sans', '', 9)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 6, 'Записей о работах нет.', new_x='LMARGIN', new_y='NEXT')
    else:
        pdf.set_font('Sans', 'B', 8)
        pdf.set_text_color(*MUTED)
        pdf.cell(22, 6, 'Дата', border='B')
        pdf.cell(24, 6, 'Вид', border='B')
        pdf.cell(86, 6, 'Работы', border='B')
        pdf.cell(18, 6, 'Часы', border='B', align='R')
        pdf.cell(0, 6, 'Стоимость, ₽', border='B', align='R', new_x='LMARGIN', new_y='NEXT')
        pdf.set_text_color(*INK)
        pdf.set_font('Sans', '', 8)
        for item in items:
            if pdf.get_y() > pdf.h - 30:
                pdf.add_page()
            pdf.cell(22, 6, str(item.get('performed_at', ''))[:10])
            pdf.cell(24, 6, kinds.get(str(item.get('kind')), str(item.get('kind'))))
            pdf.cell(86, 6, str(item.get('description', ''))[:52])
            pdf.cell(18, 6, f'{item.get("hours", 0):g}', align='R')
            pdf.cell(
                0, 6, f'{item.get("cost", 0):,.0f}'.replace(',', ' '),
                align='R', new_x='LMARGIN', new_y='NEXT',
            )

    _section(pdf, 'Итоги')
    pdf.set_font('Sans', '', 9)
    total_hours = sum(float(item.get('hours') or 0) for item in items)
    total_cost = sum(float(item.get('cost') or 0) for item in items)
    totals = [
        ('Записей', str(len(items))),
        ('Моточасы по работам', f'{total_hours:g} ч'),
        ('Стоимость работ', f'{total_cost:,.0f}'.replace(',', ' ') + ' ₽'),
    ]
    for label, value in totals:
        pdf.set_text_color(*MUTED)
        pdf.cell(52, 6, label)
        pdf.set_text_color(*INK)
        pdf.cell(0, 6, value, new_x='LMARGIN', new_y='NEXT')

    _section(pdf, 'Ограничения')
    pdf.set_font('Sans', '', 8)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(
        0, 5,
        'Отчёт собран из записей KARDON. Работы и суммы вносит ответственный '
        'сотрудник; документ не заменяет акт выполненных работ и не является '
        'заключением о техническом состоянии.',
        new_x='LMARGIN', new_y='NEXT',
    )

    pdf.ln(10)
    pdf.set_draw_color(*LINE)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 70, pdf.get_y())
    pdf.ln(2)
    pdf.set_font('Sans', '', 8)
    pdf.cell(0, 5, 'Подпись ответственного', new_x='LMARGIN', new_y='NEXT')
    return bytes(pdf.output())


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
