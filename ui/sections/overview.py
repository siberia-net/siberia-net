"""Обзор: карта, демонстрационные состояния, последние результаты."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import storage
from ui import components, demo, mapview
from ui.theme import CATEGORY_RU, STATUS_RU
from vision.classifier import default_model_path


def render() -> None:
    stats = storage.stats()
    model_ok = default_model_path().exists()
    uncertain = stats["by_category"].get("uncertain", 0)
    st.markdown(
        f'<div class="sn-summary">В архиве <b>{stats["analyses"]}</b> анализов · '
        f'<b>{uncertain}</b> требуют проверки · '
        f'{"ML-модель доступна" if model_ok else "ML-модель недоступна"}</div>',
        unsafe_allow_html=True,
    )

    components.section("01", "Карта наблюдений", "демонстрационные данные")
    left, right = st.columns([2.35, 1], gap="medium")
    with left:
        result = mapview.render_map("overview_map", height=430)
        st.markdown(
            '<div class="sn-legend">'
            '<span><i class="sn-dot green"></i> активен</span>'
            '<span><i class="sn-dot amber"></i> зарядка</span>'
            '<span><i class="sn-dot red"></i> отказ / компрометация</span>'
            '<span class="sn-badge amber">ДЕМО</span>'
            "</div>",
            unsafe_allow_html=True,
        )
        bounds = mapview.selection_bounds(result)
        if bounds:
            lat1, lon1, lat2, lon2 = bounds
            st.caption(
                f"Выбранная область: {lat1:.3f}…{lat2:.3f} N, {lon1:.3f}…{lon2:.3f} E. "
                "Это просмотр материалов, не маршрут."
            )
        else:
            st.caption("Прямоугольником можно выбрать область просмотра. Маршруты не задаются.")
    with right:
        demo.panel()

    components.section("02", "Последние результаты", "реальный анализ")
    items = storage.query(limit=6)
    if not items:
        components.empty("Пока нет анализов. Откройте раздел «Анализ» и загрузите фотографию.")
        if st.button("Перейти к анализу", type="primary"):
            st.session_state["nav"] = "Анализ"
            st.rerun()
        return

    df = pd.DataFrame(components.table_rows(items))
    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Уверенность": st.column_config.ProgressColumn(
                "Уверенность", min_value=0, max_value=100, format="%.0f%%"
            ),
            "Дата": st.column_config.TextColumn("Дата", width="small"),
            "Фото": st.column_config.TextColumn("Фото", width="medium"),
        },
    )
    if st.button("Открыть архив"):
        st.session_state["nav"] = "Архив"
        st.rerun()
    last = items[0]
    st.caption(
        f"Последний анализ: {CATEGORY_RU.get(last.category)} · "
        f"{STATUS_RU.get(last.status)} · {last.created_at.replace('T', ' ')[:16]}"
    )
