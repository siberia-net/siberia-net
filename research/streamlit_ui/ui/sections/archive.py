"""Архив: поиск, фильтр по заключению, просмотр и скачивание."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from kardon.core import storage
from research.streamlit_ui.ui import components
from research.streamlit_ui.ui.theme import CATEGORY_RU

CATEGORY_OPTIONS = [
    "Все",
    "fire",
    "smoke",
    "fire_and_smoke",
    "uncertain",
    "clear",
    "wildfire",
]
SORT_OPTIONS = {
    "Сначала новые": "newest",
    "Сначала старые": "oldest",
    "По уверенности": "confidence",
}


def render() -> None:
    components.section("01", "Поиск", "по сохранённым анализам")
    c1, c2, c3 = st.columns([2, 1.2, 1.2])
    search = c1.text_input("Фото или источник", "")
    category = c2.selectbox(
        "Заключение",
        CATEGORY_OPTIONS,
        format_func=lambda x: "Все" if x == "Все" else CATEGORY_RU.get(x, x),
    )
    sort_label = c3.selectbox("Сортировка", list(SORT_OPTIONS))

    items = storage.query(
        category=None if category == "Все" else category,
        search=search.strip() or None,
        sort=SORT_OPTIONS[sort_label],
        limit=500,
    )

    components.section("02", "Записи", f"{len(items)} найдено")
    if not items:
        components.empty("По выбранным условиям ничего не найдено.")
        return

    df = pd.DataFrame(components.table_rows(items))
    st.dataframe(
        df,
        hide_index=True,
        width="stretch",
        column_config={
            "Уверенность": st.column_config.ProgressColumn(
                "Уверенность", min_value=0, max_value=100, format="%.0f%%"
            ),
            "Дата": st.column_config.TextColumn("Дата", width="small"),
        },
    )
    st.download_button(
        "Скачать таблицу CSV",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name="KARDON-archive.csv",
        mime="text/csv",
        key="archive_csv",
    )

    components.section("03", "Просмотр", "выберите запись")
    by_id = {item.analysis_id: item for item in items}
    chosen = st.selectbox(
        "Запись",
        list(by_id),
        format_func=lambda x: (
            f"{by_id[x].created_at.replace('T', ' ')[:16]} · "
            f"{CATEGORY_RU.get(by_id[x].category)} · "
            f"{Path(by_id[x].image_path).name}"
        ),
        key="archive_open",
    )
    components.analysis_detail(by_id[chosen], key=f"archive_{chosen}")
