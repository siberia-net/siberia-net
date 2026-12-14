"""Обзор: быстрый старт и последние анализы."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from kardon.core import storage
from research.streamlit_ui.ui import components, mapview
from kardon.vision.classifier import default_model_path


def render() -> None:
    stats = storage.stats()
    items = storage.query(limit=8)
    model_ok = default_model_path().exists()
    uncertain = stats["by_category"].get("uncertain", 0)

    if not model_ok:
        st.warning("ML-модель не загружена. Доступна только индексная оценка растительности.")

    components.section(
        "01",
        "Последние анализы",
        f"сохранено: {stats['analyses']} · требуют проверки: {uncertain}",
    )

    left, right = st.columns([4, 1])
    with left:
        st.markdown(
            '<div class="kd-summary">Загрузите фотографию, чтобы получить заключение, '
            "рамки огня и дыма и отчёт.</div>",
            unsafe_allow_html=True,
        )
    with right:
        if st.button("Новый анализ", type="primary", width="stretch"):
            st.session_state["nav"] = "Анализ"
            st.rerun()

    if not items:
        components.empty(
            "<b>Пока нет анализов.</b> Откройте раздел «Анализ» и загрузите фотографию."
        )
    else:
        df = pd.DataFrame(components.table_rows(items)).set_index("Дата")
        st.table(df)
        if st.button("Открыть архив"):
            st.session_state["nav"] = "Архив"
            st.rerun()

    with st.expander("Демо-карта", expanded=False):
        st.caption("Иллюстрация карты. Не используется в анализе фотографий и не является наблюдением.")
        if st.checkbox("Показать карту", key="show_demo_map"):
            mapview.render_map("overview_map", height=380)
            st.caption("Подложка карты загружается из интернета. Метки демонстрационные.")
