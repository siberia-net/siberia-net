"""SIBERIA / NET — точка входа Streamlit."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from ui import components, theme  # noqa: E402
from ui.sections import analysis, archive, overview, reports  # noqa: E402
from lab.app import render as render_objects  # noqa: E402

PAGES = {
    "Обзор": overview.render,
    "Анализ изображений": analysis.render,
    "Архив": archive.render,
    "Отчёты": reports.render,
    "Обнаружение объектов": lambda: render_objects(standalone=False),
}


def main() -> None:
    st.set_page_config(
        page_title="SIBERIA / NET",
        page_icon=str(ROOT / "ui" / "static" / "favicon.svg"),
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    theme.inject()
    components.header()

    st.session_state.setdefault("nav", "Обзор")
    nav = st.segmented_control(
        "Раздел",
        list(PAGES),
        key="nav",
        label_visibility="collapsed",
    )
    if nav is None:
        nav = "Обзор"
    PAGES[nav]()
    components.footer()


if __name__ == "__main__":
    main()
