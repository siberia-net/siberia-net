"""Архив: фильтрация, сортировка, просмотр, экспорт."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import storage
from schemas import FrameAnalysis
from ui import components
from ui.theme import CATEGORY_RU, STATUS_RU

CATEGORY_OPTIONS = ["Все", "wildfire", "clear", "unavailable"]
STATUS_OPTIONS = ["Все", "complete", "partial", "failed"]
SORT_OPTIONS = {
    "Сначала новые": "newest",
    "Сначала старые": "oldest",
    "По уверенности": "confidence",
    "По источнику": "source",
}


def render() -> None:
    components.section("01", "Фильтры", "данные из results.db")
    c1, c2, c3, c4 = st.columns([1.6, 1, 1, 1])
    search = c1.text_input("Поиск по ID, источнику или файлу", "")
    category = c2.selectbox(
        "Категория",
        CATEGORY_OPTIONS,
        format_func=lambda x: "Все" if x == "Все" else CATEGORY_RU.get(x, x),
    )
    status = c3.selectbox(
        "Статус",
        STATUS_OPTIONS,
        format_func=lambda x: "Все" if x == "Все" else STATUS_RU.get(x, x),
    )
    sort_label = c4.selectbox("Сортировка", list(SORT_OPTIONS))

    items = storage.query(
        category=None if category == "Все" else category,
        status=None if status == "Все" else status,
        search=search.strip() or None,
        sort=SORT_OPTIONS[sort_label],
        limit=500,
    )

    components.section("02", "Записи", f"{len(items)} найдено")
    if not items:
        components.empty("По выбранным фильтрам записей нет.")
        return

    df = pd.DataFrame(components.table_rows(items))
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
            "Модель": st.column_config.TextColumn("Модель", width="medium"),
        },
    )

    csv = df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Экспорт CSV",
        data=csv,
        file_name="siberia-net-archive.csv",
        mime="text/csv",
        key="archive_csv",
    )

    components.section("03", "Просмотр записи", "выбор из отфильтрованных")
    by_id = {item.analysis_id: item for item in items}
    chosen = st.selectbox(
        "Открыть запись",
        list(by_id),
        format_func=lambda x: (
            f"{x} · {by_id[x].created_at.replace('T', ' ')[:19]} · "
            f"{CATEGORY_RU.get(by_id[x].category)} · {by_id[x].source_id}"
        ),
        key="archive_open",
    )
    components.analysis_detail(by_id[chosen], key=f"archive_{chosen}")
