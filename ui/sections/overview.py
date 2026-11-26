"""Обзор: карта, DEMO-состояния, последние результаты."""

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

    components.section("01", "Оперативная картина", "DEMO / СИМУЛЯЦИЯ")
    components.kpis(
        [
            {"label": "Анализов в архиве", "value": stats["analyses"], "note": "results.db"},
            {"label": "Сигнал wildfire", "value": stats["wildfire"], "note": "категория wildfire"},
            {
                "label": "Средняя уверенность",
                "value": f"{(stats['avg_confidence'] or 0) * 100:.1f}%" if stats["avg_confidence"] is not None else "—",
                "note": "по всем анализам",
            },
            {
                "label": "ML-модель",
                "value": "ONNX · CPU" if model_ok else "недоступна",
                "small": True,
                "note": "PyroVision RexNet1.0x · Apache-2.0" if model_ok else "запустите fetch_model.py",
            },
        ]
    )

    left, right = st.columns([2.35, 1], gap="medium")
    with left:
        result = mapview.render_map("overview_map", height=432)
        st.markdown(
            '<div class="sn-legend">'
            '<span><i class="sn-dot green"></i> active</span>'
            '<span><i class="sn-dot amber"></i> charging</span>'
            '<span><i class="sn-dot red"></i> failed / compromised</span>'
            '<span class="sn-badge amber">DEMO MAP</span>'
            "</div>",
            unsafe_allow_html=True,
        )
        bounds = mapview.selection_bounds(result)
        if bounds:
            lat1, lon1, lat2, lon2 = bounds
            st.caption(
                f"Выбранная область просмотра: {lat1:.4f}…{lat2:.4f} N, "
                f"{lon1:.4f}…{lon2:.4f} E. Это не маршрут и не команда аппарату."
            )
        else:
            st.caption(
                "Инструмент «прямоугольник» выбирает область просмотра экологических "
                "материалов. Маршруты не задаются."
            )
    with right:
        demo.panel()

    components.section("02", "Последние результаты", "реальный inference")
    items = storage.query(limit=8)
    if not items:
        components.empty("Архив пуст. Откройте раздел «Анализ изображений» и загрузите кадр.")
        if st.button("Перейти к анализу", type="primary"):
            st.session_state["nav"] = "Анализ изображений"
            st.rerun()
        return

    rows = components.table_rows(items)
    df = pd.DataFrame(rows)
    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Confidence": st.column_config.ProgressColumn(
                "Confidence", min_value=0, max_value=100, format="%.1f%%"
            ),
            "ID": st.column_config.TextColumn("ID", width="medium"),
            "Время (UTC)": st.column_config.TextColumn("Время (UTC)", width="small"),
        },
    )
    if st.button("Открыть архив"):
        st.session_state["nav"] = "Архив"
        st.rerun()

    last = items[0]
    st.caption(
        f"Последний анализ: {last.analysis_id} · {CATEGORY_RU.get(last.category)} · "
        f"{STATUS_RU.get(last.status)} · {last.created_at}"
    )
