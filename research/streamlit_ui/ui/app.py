"""KARDON — точка входа Streamlit."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from research.streamlit_ui.ui import components, theme  # noqa: E402
from research.streamlit_ui.ui.sections import analysis, archive, overview, swarm   # noqa: E402
from research.streamlit_ui.lab_app import render as render_objects  # noqa: E402

PAGES = {
    "Обзор": overview.render,
    "Рой": swarm.render,
    "Анализ": analysis.render,
    "Объекты": lambda: render_objects(standalone=False),
    "Архив": archive.render,
}


def main() -> None:
    st.set_page_config(
        page_title="KARDON",
        page_icon=str(Path(__file__).parent / "static" / "favicon.svg"),
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    theme.inject()
    components.header()

    st.session_state.setdefault("nav", "Обзор")
    nav = st.segmented_control(
        "Раздел", list(PAGES), key="nav", label_visibility="collapsed"
    )
    if nav is None:
        nav = "Обзор"
    PAGES[nav]()
    components.footer()


if __name__ == "__main__":
    main()
