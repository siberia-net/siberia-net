"""Визуальная система Kardon: палитра, типографика и настройка Streamlit."""

from __future__ import annotations

import streamlit as st

from kardon.version import __version__

APP_NAME = "KARDON"
APP_VERSION = __version__

BG = "#101315"
SURFACE = "#171C20"
ELEVATED = "#1E252A"
BORDER = "#2B353A"
TEXT = "#E7EAE9"
MUTED = "#A8B3B6"
ACCENT = "#8FB3D9"
ACCENT_STRONG = "#A9C9E8"
GREEN = "#8FB08A"
AMBER = "#D6A75C"
RED = "#D9796B"
GRAY = "#8A9598"

CATEGORY_RU = {
    "wildfire": "Пожар",
    "fire": "Огонь",
    "smoke": "Дым",
    "fire_and_smoke": "Огонь и дым",
    "uncertain": "Нужна проверка",
    "clear": "Без признаков",
    "unavailable": "Нет данных",
}
STATUS_RU = {"complete": "Готово", "partial": "Частично", "failed": "Ошибка"}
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
  --kd-bg: {BG};
  --kd-surface: {SURFACE};
  --kd-elevated: {ELEVATED};
  --kd-border: {BORDER};
  --kd-text: {TEXT};
  --kd-muted: {MUTED};
  --kd-accent: {ACCENT};
  --kd-accent-strong: {ACCENT_STRONG};
  --kd-green: {GREEN};
  --kd-amber: {AMBER};
  --kd-red: {RED};
  --kd-gray: {GRAY};
}}

[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], [data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"], #MainMenu, footer {{ display: none !important; }}

[data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: var(--kd-bg); }}
.block-container {{ padding: 1rem 2.2rem 3.2rem; max-width: 1440px; }}

html, body, .stMarkdown, button, input, textarea, select {{
  font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
  font-size: 14px;
}}
[data-testid="stIconMaterial"] {{
  font-family: "Material Symbols Rounded", sans-serif !important;
  font-weight: normal !important;
}}
h1, h2, h3, h4 {{ color: var(--kd-text); letter-spacing: -0.01em; }}
p, li, label, span {{ color: var(--kd-text); }}
small {{ color: var(--kd-muted); }}
code, pre, .kd-mono {{
  font-family: "IBM Plex Mono", Consolas, monospace !important;
  font-variant-numeric: tabular-nums;
}}
a {{ color: var(--kd-accent); }}

/* header */
.kd-header {{
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  border-bottom: 1px solid var(--kd-border); padding: 4px 0 12px; margin-bottom: 8px;
}}
.kd-brand {{ display: flex; align-items: baseline; gap: 12px; }}
.kd-wordmark {{
  font-size: 19px; font-weight: 600; letter-spacing: .09em; color: var(--kd-text);
  line-height: 1; text-transform: uppercase;
}}
.kd-sub {{ font-size: 12px; color: var(--kd-muted); letter-spacing: .01em; }}
.kd-header-meta {{ font-size: 12px; color: var(--kd-muted); display: flex; align-items: center; gap: 7px; }}

/* navigation */
[data-testid="stButtonGroup"] {{ margin-bottom: 16px; }}
[data-testid="stButtonGroup"] [role="radiogroup"] {{
  border-bottom: 1px solid var(--kd-border); gap: 24px !important;
  background: transparent !important; border-radius: 0 !important; padding: 0 !important;
}}
[data-testid="stButtonGroup"] button[role="radio"] {{
  font-size: 13.5px; font-weight: 500; letter-spacing: 0;
  color: var(--kd-muted); background: transparent !important; border: 0 !important;
  border-bottom: 2px solid transparent !important; border-radius: 0 !important;
  padding: 8px 2px 9px !important; min-height: 38px; box-shadow: none !important;
}}
[data-testid="stButtonGroup"] button[role="radio"]:hover {{ color: var(--kd-text); }}
[data-testid="stButtonGroup"] button[role="radio"][aria-checked="true"],
[data-testid="stButtonGroup"] button[role="radio"][data-selected="true"] {{
  color: var(--kd-text); background: transparent !important;
  border-bottom-color: var(--kd-accent) !important; box-shadow: none !important;
}}

/* section */
.kd-section {{ display: flex; align-items: baseline; gap: 12px; margin: 26px 0 12px; }}
.kd-section .idx {{ display: none; }}
.kd-section .name {{ font-size: 15px; font-weight: 600; color: var(--kd-text); }}
.kd-section .note {{ font-size: 12px; color: var(--kd-muted); margin-left: auto; }}

/* summary and empty */
.kd-summary {{ font-size: 12.5px; color: var(--kd-muted); margin: 2px 0 6px; }}
.kd-summary b {{ color: var(--kd-text); font-weight: 500; }}
.kd-meta {{ font-size: 12px; color: var(--kd-muted); }}
.kd-empty {{
  border: 1px solid var(--kd-border); border-radius: 5px; padding: 22px 18px;
  color: var(--kd-muted); font-size: 13px; background: var(--kd-surface);
}}
.kd-empty b {{ color: var(--kd-text); font-weight: 500; }}

/* badges */
.kd-badge {{
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 11px; line-height: 1.2; padding: 2px 7px; border-radius: 3px;
  border: 1px solid var(--kd-border); color: var(--kd-muted); white-space: nowrap;
}}
.kd-badge.red {{ color: var(--kd-red); border-color: rgba(217,121,107,.55); background: rgba(217,121,107,.08); }}
.kd-badge.green {{ color: var(--kd-green); border-color: rgba(143,176,138,.5); background: rgba(143,176,138,.08); }}
.kd-badge.amber {{ color: var(--kd-amber); border-color: rgba(214,167,92,.5); background: rgba(214,167,92,.08); }}
.kd-badge.gray {{ color: var(--kd-gray); border-color: rgba(138,149,152,.45); }}
.kd-dot {{ width: 6px; height: 6px; border-radius: 50%; display: inline-block; }}
.kd-dot.green {{ background: var(--kd-green); }}
.kd-dot.amber {{ background: var(--kd-amber); }}
.kd-dot.red {{ background: var(--kd-red); }}
.kd-dot.gray {{ background: var(--kd-gray); }}

/* demo map panel */
.kd-panel {{ border: 1px solid var(--kd-border); background: var(--kd-surface); border-radius: 5px; overflow: hidden; }}
.kd-panel-head {{
  display: flex; align-items: center; justify-content: space-between; padding: 9px 12px;
  border-bottom: 1px solid var(--kd-border); font-size: 12px; color: var(--kd-muted);
}}
.kd-state {{ display: grid; grid-template-columns: 14px 1fr 64px; gap: 8px; align-items: center; padding: 8px 12px; border-bottom: 1px solid var(--kd-border); }}
.kd-state:last-child {{ border-bottom: 0; }}
.kd-state .id {{ font-family: "IBM Plex Mono", Consolas, monospace; font-size: 12px; color: var(--kd-text); }}
.kd-state .area {{ font-size: 12px; color: var(--kd-muted); }}
.kd-state .bat {{ font-family: "IBM Plex Mono", Consolas, monospace; font-size: 12px; color: var(--kd-muted); text-align: right; }}
.kd-bar {{ height: 3px; background: rgba(168,179,182,.18); border-radius: 2px; margin-top: 3px; overflow: hidden; }}
.kd-bar span {{ display: block; height: 100%; background: var(--kd-accent); }}
.kd-bar.low span {{ background: var(--kd-amber); }}

/* result */
.kd-verdict {{
  border-left: 2px solid var(--kd-gray); padding: 2px 0 2px 14px; margin: 4px 0 14px;
}}
.kd-verdict.red {{ border-left-color: var(--kd-red); }}
.kd-verdict.amber {{ border-left-color: var(--kd-amber); }}
.kd-verdict.green {{ border-left-color: var(--kd-green); }}
.kd-verdict-title {{ font-size: 18px; font-weight: 600; line-height: 1.25; color: var(--kd-text); }}
.kd-verdict-sub {{ font-size: 13px; color: var(--kd-muted); margin-top: 4px; }}
.kd-verdict-meta {{ font-size: 12px; color: var(--kd-muted); margin-top: 8px; }}
.kd-prob {{ display: grid; grid-template-columns: 104px 1fr 44px; gap: 10px; align-items: center; margin: 6px 0; font-size: 13px; }}
.kd-prob span {{ color: var(--kd-muted); }}
.kd-prob b {{ font-family: "IBM Plex Mono", Consolas, monospace; font-weight: 400; text-align: right; font-size: 12px; }}
.kd-prob-track {{ height: 4px; background: rgba(168,179,182,.18); border-radius: 2px; overflow: hidden; }}
.kd-prob-track i {{ display: block; height: 100%; background: var(--kd-accent); }}
.kd-prob-track i.red {{ background: var(--kd-red); }}
.kd-prob-track i.amber {{ background: var(--kd-amber); }}
.kd-prob-track i.green {{ background: var(--kd-green); }}
.kd-legend {{ display: flex; gap: 16px; flex-wrap: wrap; font-size: 12px; color: var(--kd-muted); margin-top: 6px; }}
.kd-legend span {{ display: inline-flex; align-items: center; gap: 5px; }}
.kd-footer {{
  border-top: 1px solid var(--kd-border); margin-top: 30px; padding-top: 10px;
  display: flex; justify-content: space-between; gap: 16px; color: var(--kd-muted); font-size: 12px;
}}

/* native widgets */
.stButton > button, .stDownloadButton > button {{
  border-radius: 4px; border: 1px solid var(--kd-border); background: var(--kd-surface);
  color: var(--kd-text); font-size: 13px; font-weight: 500; min-height: 38px;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{ border-color: var(--kd-accent); color: var(--kd-text); }}
.stButton > button[kind="primary"] {{ background: var(--kd-accent); border-color: var(--kd-accent); color: #0D1114; }}
.stButton > button[kind="primary"] p, .stButton > button[kind="primary"] span, .stDownloadButton > button[kind="primary"] p, .stDownloadButton > button[kind="primary"] span {{ color: #0D1114 !important; }}
.stButton > button[kind="primary"]:hover {{ background: var(--kd-accent-strong); border-color: var(--kd-accent-strong); color: #0D1114; }}
[data-testid="stFileUploaderDropzone"] {{
  background: var(--kd-surface); border: 1px dashed var(--kd-border); border-radius: 5px; padding: 18px;
}}
[data-testid="stFileUploaderDropzone"] button {{ background: var(--kd-elevated); border: 1px solid var(--kd-border); }}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{
  background: var(--kd-surface) !important; border-color: var(--kd-border) !important; border-radius: 4px !important;
}}
[data-testid="stDataFrame"] {{ border: 1px solid var(--kd-border); border-radius: 4px; }}
[data-testid="stExpander"] details {{ border: 1px solid var(--kd-border); border-radius: 4px; background: var(--kd-surface); }}
[data-testid="stExpander"] summary {{ font-size: 13px; }}
[data-testid="stSlider"] [role="slider"] {{ background: var(--kd-accent); }}
[data-testid="stDialog"] > div {{ background: var(--kd-surface); border: 1px solid var(--kd-border); }}
[data-testid="stAlert"] {{ border-radius: 4px; }}
hr {{ border-color: var(--kd-border); }}

@media (max-width: 740px) {{
  .block-container {{ padding: .8rem .9rem 2.4rem; }}
  .kd-header {{ align-items: flex-start; }}
  .kd-sub, .kd-header-meta {{ font-size: 11px; }}
  .kd-header-meta span:last-child {{ display: none; }}
  .kd-wordmark {{ font-size: 17px; }}
  [data-testid="stSegmentedControl"] > div {{ gap: 16px !important; }}
  [data-testid="stSegmentedControl"] button {{ font-size: 13px; padding: 7px 1px 8px !important; }}
  .kd-section {{ margin-top: 20px; }}
  .kd-section .note {{ display: none; }}
  .kd-verdict-title {{ font-size: 17px; }}
  .kd-prob {{ grid-template-columns: 86px 1fr 40px; gap: 8px; }}
  .kd-footer {{ flex-direction: column; gap: 4px; }}
}}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
