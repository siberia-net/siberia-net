"""Визуальный язык SIBERIA / NET: палитра и точечная настройка нативных элементов."""

from __future__ import annotations

import streamlit as st

BG = "#15191C"
SURFACE = "#1D2327"
ELEVATED = "#252C30"
BORDER = "#343D41"
TEXT = "#E4E7E5"
MUTED = "#919D9F"
ACCENT = "#91AA83"
GREEN = "#7FA37A"
AMBER = "#C9A45B"
RED = "#C06A5E"
GRAY = "#7C8788"

CATEGORY_RU = {
    "wildfire": "Wildfire",
    "fire": "Огонь",
    "smoke": "Дым",
    "fire_and_smoke": "Огонь + дым",
    "uncertain": "Неопределённо",
    "clear": "Чисто",
    "unavailable": "Нет модели",
}
STATUS_RU = {"complete": "Завершён", "partial": "Частичный", "failed": "Ошибка"}
CATEGORY_TONE = {
    "wildfire": "red",
    "fire": "red",
    "smoke": "amber",
    "fire_and_smoke": "red",
    "uncertain": "amber",
    "clear": "green",
    "unavailable": "gray",
}
STATUS_TONE = {"complete": "green", "partial": "amber", "failed": "red"}

CSS = f"""
<style>
:root {{
  --sn-bg: {BG};
  --sn-surface: {SURFACE};
  --sn-elevated: {ELEVATED};
  --sn-border: {BORDER};
  --sn-text: {TEXT};
  --sn-muted: {MUTED};
  --sn-accent: {ACCENT};
  --sn-green: {GREEN};
  --sn-amber: {AMBER};
  --sn-red: {RED};
  --sn-gray: {GRAY};
}}

[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], [data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"], #MainMenu, footer {{ display: none !important; }}

[data-testid="stAppViewContainer"] {{ background: var(--sn-bg); }}
[data-testid="stMain"] {{ background: var(--sn-bg); }}
.block-container {{ padding: .6rem 2.4rem 3.5rem; max-width: 1580px; }}

html, body, .stMarkdown, button, input, textarea, select {{
  font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
}}
[data-testid="stIconMaterial"] {{
  font-family: "Material Symbols Rounded", sans-serif !important;
  font-weight: normal !important;
}}
h1, h2, h3, h4 {{ letter-spacing: -0.012em; color: var(--sn-text); }}
p, li, label, span {{ color: var(--sn-text); }}
small {{ color: var(--sn-muted); }}

code, pre, .sn-mono {{
  font-family: "IBM Plex Mono", Consolas, monospace !important;
  font-feature-settings: "tnum" 1;
}}

/* ---------- header ---------- */
.sn-header {{
  display: flex; align-items: flex-end; justify-content: space-between;
  border-bottom: 1px solid var(--sn-border); padding: 6px 0 12px; margin-bottom: 14px;
}}
.sn-wordmark {{
  font-family: "IBM Plex Mono", Consolas, monospace; font-size: 17px; font-weight: 500;
  letter-spacing: .16em; color: var(--sn-text); line-height: 1.1;
}}
.sn-wordmark em {{ color: var(--sn-accent); font-style: normal; }}
.sn-sub {{
  font-size: 10px; letter-spacing: .18em; text-transform: uppercase;
  color: var(--sn-muted); margin-top: 4px;
}}
.sn-chips {{ display: flex; gap: 6px; flex-wrap: wrap; }}
.sn-chip {{
  font-family: "IBM Plex Mono", Consolas, monospace; font-size: 9.5px; letter-spacing: .09em;
  text-transform: uppercase; color: var(--sn-muted); border: 1px solid var(--sn-border);
  border-radius: 3px; padding: 3px 7px; background: transparent;
}}
.sn-chip.ok {{ color: var(--sn-green); border-color: rgba(127,163,122,.45); }}
.sn-chip.warn {{ color: var(--sn-amber); border-color: rgba(201,164,91,.45); }}

/* ---------- navigation ---------- */
[data-testid="stSegmentedControl"] {{ margin-bottom: 4px; }}
[data-testid="stSegmentedControl"] button {{
  font-family: "IBM Plex Mono", Consolas, monospace; font-size: 10.5px;
  letter-spacing: .08em; text-transform: uppercase; border-radius: 3px;
  border: 1px solid transparent; color: var(--sn-muted); padding: 5px 14px;
}}
[data-testid="stSegmentedControl"] button[aria-checked="true"],
[data-testid="stSegmentedControl"] button[data-selected="true"] {{
  color: var(--sn-text); border-color: var(--sn-border); background: var(--sn-surface);
  box-shadow: inset 0 -2px 0 var(--sn-accent);
}}

/* ---------- section ---------- */
.sn-section {{ display: flex; align-items: baseline; gap: 10px; margin: 18px 0 10px; }}
.sn-section .idx {{
  font-family: "IBM Plex Mono", Consolas, monospace; font-size: 10px;
  color: var(--sn-accent); letter-spacing: .08em;
}}
.sn-section .name {{
  font-size: 12px; letter-spacing: .13em; text-transform: uppercase; color: var(--sn-text);
  font-weight: 600;
}}
.sn-section .note {{ font-size: 11.5px; color: var(--sn-muted); margin-left: auto; }}

/* ---------- kpi ---------- */
.sn-kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 6px 0 4px; }}
.sn-kpi {{ background: var(--sn-surface); border: 1px solid var(--sn-border); border-radius: 5px; padding: 10px 13px 9px; }}
.sn-kpi .label {{ font-size: 10px; letter-spacing: .09em; text-transform: uppercase; color: var(--sn-muted); }}
.sn-kpi .value {{
  font-family: "IBM Plex Mono", Consolas, monospace; font-size: 24px; line-height: 1.25;
  color: var(--sn-text); margin-top: 3px; font-variant-numeric: tabular-nums;
}}
.sn-kpi .value.small {{ font-size: 15px; padding-top: 6px; }}
.sn-kpi .note {{ font-size: 10.5px; color: var(--sn-muted); margin-top: 2px; }}

/* ---------- badges ---------- */
.sn-badge {{
  display: inline-flex; align-items: center; gap: 5px; font-family: "IBM Plex Mono", Consolas, monospace;
  font-size: 9.5px; letter-spacing: .07em; text-transform: uppercase;
  padding: 2px 6px; border-radius: 3px; border: 1px solid var(--sn-border); color: var(--sn-muted);
}}
.sn-badge.red {{ color: var(--sn-red); border-color: rgba(192,106,94,.5); background: rgba(192,106,94,.08); }}
.sn-badge.green {{ color: var(--sn-green); border-color: rgba(127,163,122,.5); background: rgba(127,163,122,.08); }}
.sn-badge.amber {{ color: var(--sn-amber); border-color: rgba(201,164,91,.5); background: rgba(201,164,91,.08); }}
.sn-badge.gray {{ color: var(--sn-gray); border-color: rgba(124,135,136,.45); background: rgba(124,135,136,.06); }}
.sn-dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}
.sn-dot.green {{ background: var(--sn-green); }}
.sn-dot.amber {{ background: var(--sn-amber); }}
.sn-dot.red {{ background: var(--sn-red); }}
.sn-dot.gray {{ background: var(--sn-gray); }}

/* ---------- demo panel ---------- */
.sn-panel {{ border: 1px solid var(--sn-border); background: var(--sn-surface); border-radius: 5px; padding: 0; overflow: hidden; }}
.sn-panel-head {{
  display: flex; align-items: center; justify-content: space-between;
  padding: 9px 12px; border-bottom: 1px solid var(--sn-border);
  font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--sn-muted);
}}
.sn-state {{ display: grid; grid-template-columns: 16px 1fr 54px 62px; gap: 8px; align-items: center; padding: 8px 12px; border-bottom: 1px solid rgba(52,61,65,.6); }}
.sn-state:last-child {{ border-bottom: 0; }}
.sn-state .id {{ font-family: "IBM Plex Mono", Consolas, monospace; font-size: 10.5px; color: var(--sn-text); }}
.sn-state .area {{ font-size: 10.5px; color: var(--sn-muted); }}
.sn-state .bat {{ font-family: "IBM Plex Mono", Consolas, monospace; font-size: 10.5px; color: var(--sn-muted); text-align: right; }}
.sn-bar {{ height: 3px; background: rgba(145,157,159,.18); border-radius: 2px; margin-top: 3px; overflow: hidden; }}
.sn-bar span {{ display: block; height: 100%; background: var(--sn-accent); }}
.sn-bar.low span {{ background: var(--sn-amber); }}

/* ---------- misc ---------- */
.sn-meta {{ font-size: 11px; color: var(--sn-muted); }}
.sn-empty {{
  border: 1px dashed var(--sn-border); border-radius: 5px; padding: 26px 20px; text-align: center;
  color: var(--sn-muted); font-size: 12px; background: rgba(29,35,39,.45);
}}
.sn-verdict {{
  border: 1px solid var(--sn-border); border-left: 3px solid var(--sn-gray);
  background: var(--sn-surface); border-radius: 4px; padding: 12px 14px; margin: 6px 0 12px;
}}
.sn-verdict.red {{ border-left-color: var(--sn-red); }}
.sn-verdict.amber {{ border-left-color: var(--sn-amber); }}
.sn-verdict.green {{ border-left-color: var(--sn-green); }}
.sn-verdict-title {{ font-size: 19px; font-weight: 600; color: var(--sn-text); letter-spacing: -0.01em; }}
.sn-verdict-sub {{ font-size: 12.5px; color: var(--sn-muted); margin-top: 3px; }}
.sn-verdict-meta {{ font-family: "IBM Plex Mono", Consolas, monospace; font-size: 10.5px; color: var(--sn-muted); margin-top: 7px; }}
.sn-prob {{ display: grid; grid-template-columns: 92px 1fr 42px; gap: 10px; align-items: center; margin: 5px 0; font-size: 12px; }}
.sn-prob span {{ color: var(--sn-muted); }}
.sn-prob b {{ font-family: "IBM Plex Mono", Consolas, monospace; font-weight: 400; text-align: right; }}
.sn-prob-track {{ height: 4px; background: rgba(145,157,159,.18); border-radius: 2px; overflow: hidden; }}
.sn-prob-track i {{ display: block; height: 100%; background: var(--sn-accent); }}
.sn-prob-track i.red {{ background: var(--sn-red); }}
.sn-prob-track i.amber {{ background: var(--sn-amber); }}
.sn-prob-track i.green {{ background: var(--sn-green); }}
.sn-summary {{
  border-top: 1px solid var(--sn-border); border-bottom: 1px solid var(--sn-border);
  padding: 7px 0; margin: 2px 0 10px; font-size: 12px; color: var(--sn-muted);
}}
.sn-summary b {{ color: var(--sn-text); font-weight: 500; }}
.sn-legend {{ display: flex; gap: 16px; flex-wrap: wrap; font-size: 10.5px; color: var(--sn-muted); margin-top: 6px; }}
.sn-legend span {{ display: inline-flex; align-items: center; gap: 5px; }}
.sn-footer {{
  border-top: 1px solid var(--sn-border); margin-top: 26px; padding-top: 10px;
  display: flex; justify-content: space-between; color: var(--sn-muted); font-size: 10px;
  letter-spacing: .05em;
}}
.sn-report-preview {{ border: 1px solid var(--sn-border); border-radius: 5px; padding: 14px; background: var(--sn-surface); }}
.sn-report-preview .rid {{ font-family: "IBM Plex Mono", Consolas, monospace; font-size: 10px; color: var(--sn-muted); }}

/* ---------- native widgets ---------- */
.stButton > button, .stDownloadButton > button {{
  border-radius: 4px; border: 1px solid var(--sn-border); background: var(--sn-surface);
  color: var(--sn-text); font-size: 12px; font-weight: 500; min-height: 34px;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{ border-color: var(--sn-accent); color: var(--sn-text); }}
.stButton > button[kind="primary"] {{ background: var(--sn-accent); border-color: var(--sn-accent); color: #101413; }}
.stButton > button[kind="primary"]:hover {{ background: #A3BA96; border-color: #A3BA96; color: #101413; }}
[data-testid="stFileUploaderDropzone"] {{
  background: var(--sn-surface); border: 1px dashed var(--sn-border); border-radius: 5px; padding: 18px;
}}
[data-testid="stFileUploaderDropzone"] button {{ background: var(--sn-elevated); border: 1px solid var(--sn-border); }}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{
  background: var(--sn-surface) !important; border-color: var(--sn-border) !important; border-radius: 4px !important;
}}
[data-testid="stDataFrame"] {{ border: 1px solid var(--sn-border); border-radius: 4px; }}
[data-testid="stExpander"] details {{ border: 1px solid var(--sn-border); border-radius: 4px; background: var(--sn-surface); }}
[data-testid="stSlider"] [role="slider"] {{ background: var(--sn-accent); }}
[data-testid="stDialog"] > div {{ background: var(--sn-surface); border: 1px solid var(--sn-border); }}
[data-testid="stAlert"] {{ border-radius: 4px; }}
hr {{ border-color: var(--sn-border); }}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
