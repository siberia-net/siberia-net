"""Синтетические DEMO-состояния. Не являются телеметрией."""

from __future__ import annotations

import streamlit as st

STATUS_META = {
    "active": ("Активен", "green"),
    "charging": ("Зарядка", "amber"),
    "failed": ("Отказ", "red"),
    "compromised": ("Компрометация", "red"),
}

# Пять демонстрационных точек на юге Сибири. Координаты условные.
MARKERS = [
    {"id": "SIB-01", "area": "Томь · лес", "lat": 56.488, "lon": 84.948, "status": "active", "battery": 87},
    {"id": "SIB-02", "area": "Асино · поле", "lat": 56.842, "lon": 86.231, "status": "charging", "battery": 42},
    {"id": "SIB-03", "area": "Колпашево · лес", "lat": 58.313, "lon": 82.908, "status": "failed", "battery": 12},
    {"id": "SIB-04", "area": "Бакчар · смешанный", "lat": 57.012, "lon": 79.672, "status": "compromised", "battery": 63},
    {"id": "SIB-05", "area": "Парабель · лес", "lat": 58.695, "lon": 81.512, "status": "active", "battery": 74},
]


def panel() -> None:
    rows = []
    for m in MARKERS:
        label, tone = STATUS_META[m["status"]]
        low = " low" if m["battery"] < 35 else ""
        rows.append(
            f'<div class="sn-state">'
            f'<span class="sn-dot {tone}"></span>'
            f'<div><div class="id">{m["id"]}</div><div class="area">{m["area"]}</div></div>'
            f'<span class="sn-badge {tone}">{label}</span>'
            f'<div><div class="bat">{m["battery"]}%</div>'
            f'<div class="sn-bar{low}"><span style="width:{m["battery"]}%"></span></div></div>'
            f"</div>"
        )
    st.markdown(
        '<div class="sn-panel"><div class="sn-panel-head">'
        "<span>Демонстрационные состояния</span>"
        '<span class="sn-badge amber">DEMO</span></div>'
        + "".join(rows)
        + "</div>",
        unsafe_allow_html=True,
    )
    st.caption(
        "Синтетические визуальные состояния интерфейса. Не телеметрия, не реальные "
        "аппараты, не команды на полёт."
    )
