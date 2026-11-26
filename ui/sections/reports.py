"""Отчёты: выбор записи, предпросмотр, PDF SIBERIA / NET."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

import storage
from ui import components
from ui.theme import CATEGORY_RU, STATUS_RU


def render() -> None:
    items = storage.query(limit=200)
    components.section("01", "Документы", "PDF · локальная генерация")
    if not items:
        components.empty("Архив пуст. Сначала выполните анализ изображения.")
        return

    by_id = {item.analysis_id: item for item in items}
    c1, c2 = st.columns([3, 1])
    chosen = c1.selectbox(
        "Запись для отчёта",
        list(by_id),
        format_func=lambda x: (
            f"{x} · {by_id[x].created_at.replace('T', ' ')[:16]} · "
            f"{CATEGORY_RU.get(by_id[x].category)}"
        ),
    )
    item = by_id[chosen]
    pdf_error = None
    pdf_data: bytes | None = None
    try:
        pdf_data = components.pdf_bytes(item)
    except Exception as exc:
        pdf_error = str(exc)
    c2.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if pdf_data:
        c2.download_button(
            "Скачать PDF",
            data=pdf_data,
            file_name=f"{item.analysis_id}.pdf",
            mime="application/pdf",
            type="primary",
            key=f"report_dl_{item.analysis_id}",
            use_container_width=True,
        )
    if pdf_error:
        st.error(f"PDF не сформирован: {pdf_error}")
    elif pdf_data:
        st.caption(f"{len(pdf_data) / 1024:.0f} КБ · A4 · кириллица · статус {STATUS_RU.get(item.status)}")

    components.section("02", "Предпросмотр", "только подтверждённые поля")
    left, right = st.columns([1.45, 1])
    with left:
        st.markdown(
            f"""
<div class="sn-report-preview">
  <div class="rid">REPORT {item.analysis_id}</div>
  <div style="font-size:15px;font-weight:600;margin:6px 0 2px">Отчёт гражданского анализа изображения</div>
  <div class="sn-meta">{item.created_at} · источник {item.source_id or "—"}</div>
  <hr style="margin:10px 0">
  <div class="sn-meta">
    Категория: <b>{CATEGORY_RU.get(item.category)}</b><br>
    Уверенность: <b>{components.confidence_text(item)}</b><br>
    Неопределённость: <b>{(item.uncertainty or {}).get('score', '—')}</b> ({(item.uncertainty or {}).get('level', '—')})<br>
    Модель: <span class="sn-mono">{item.model.model_id}</span><br>
    Версия: <span class="sn-mono">{item.model.version or "—"}</span> · fp {(item.model.fingerprint or "—")[:12]}<br>
    Задача: {item.model.task} · локализация {"bbox" if item.model.localization == "bbox" else "отсутствует"}<br>
    Лицензия модели: {item.model.license}<br>
    Файл: <span class="sn-mono">{Path(item.image_path).name}</span><br>
    sha256: <span class="sn-mono">{item.image_sha256[:24]}…</span>
  </div>
</div>
""",
            unsafe_allow_html=True,
        )
        st.caption(
            "Координаты попадают в отчёт только если оператор указал их вручную. "
            "Метрики качества и обнаружения не выдумываются."
        )
    with right:
        st.caption("ИЗОБРАЖЕНИЕ · ОРИГИНАЛ")
        if Path(item.image_path).exists():
            st.image(item.image_path, use_container_width=True)
        else:
            components.empty("Файл изображения недоступен")

    components.section("03", "Ограничения источника", f"{len(item.limitations)} пунктов")
    with st.expander("Показать ограничения и предупреждения", expanded=False):
        for text in item.limitations:
            st.markdown(f"- {text}")
        for text in item.warnings:
            st.markdown(f'<span class="sn-meta">! {text}</span>', unsafe_allow_html=True)

    components.section("04", "Состав PDF", "A4 · 5 разделов")
    st.caption(
        "Паспорт кадра · результат ML · изображение · растительность · ограничения. "
        "Подпись SIBERIA / NET, ID отчёта, версия и лицензия модели."
    )
