"""Демонстрационная карта экологических материалов (просмотр, не маршруты)."""

from __future__ import annotations

import folium
from folium.plugins import Draw
from streamlit_folium import st_folium

from ui.demo import MARKERS, STATUS_META
from ui.theme import ACCENT, AMBER, GREEN, RED

COLORS = {"active": GREEN, "charging": AMBER, "failed": RED, "compromised": RED}

MAP_CSS = f"""
<style>
.sib-marker {{
  width: 11px; height: 11px; border-radius: 50%;
  border: 2px solid rgba(21,25,28,.85);
  box-shadow: 0 0 0 3px rgba(21,25,28,.35);
}}
.sib-label {{
  font-family: 'IBM Plex Mono', Consolas, monospace; font-size: 9px;
  color: {ACCENT}; background: rgba(21,25,28,.78); border: 1px solid #343D41;
  padding: 1px 4px; border-radius: 2px; white-space: nowrap;
}}
.leaflet-control-attribution {{ font-size: 8px !important; background: rgba(21,25,28,.7) !important; color: #919D9F !important; }}
.leaflet-control-attribution a {{ color: #91AA83 !important; }}
</style>
"""


def build_map() -> folium.Map:
    m = folium.Map(
        location=[57.1, 83.6],
        zoom_start=6,
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
    )
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles © Esri — Esri, Maxar, Earthstar Geographics, GIS User Community",
        name="Спутник (Esri)",
        show=True,
        max_zoom=18,
    ).add_to(m)
    folium.TileLayer(
        tiles="OpenStreetMap",
        attr="© OpenStreetMap contributors",
        name="OpenStreetMap",
        show=False,
        max_zoom=19,
    ).add_to(m)

    for marker in MARKERS:
        label, _ = STATUS_META[marker["status"]]
        color = COLORS.get(marker["status"], "#7C8788")
        icon = folium.DivIcon(
            icon_size=(13, 13),
            icon_anchor=(6, 6),
            html=(
                f'<div class="sib-marker" style="background:{color}"></div>'
            ),
        )
        popup = folium.Popup(
            (
                f"<div style='font-family:monospace;font-size:11px;min-width:160px'>"
                f"<b>{marker['id']}</b> · {marker['area']}<br>"
                f"состояние: {label}<br>заряд: {marker['battery']}%<br>"
                f"<span style='color:#8a8f8f'>DEMO · синтетические данные</span></div>"
            ),
            max_width=240,
        )
        folium.Marker(
            location=[marker["lat"], marker["lon"]],
            icon=icon,
            tooltip=f"{marker['id']} · {label}",
            popup=popup,
        ).add_to(m)

    Draw(
        export=False,
        position="topleft",
        draw_options={
            "polyline": False,
            "polygon": False,
            "circle": False,
            "circlemarker": False,
            "marker": False,
            "rectangle": True,
        },
        edit_options={"edit": False, "remove": True},
    ).add_to(m)
    folium.LayerControl(collapsed=False, position="topright").add_to(m)
    m.get_root().html.add_child(folium.Element(MAP_CSS))
    return m


def render_map(key: str = "overview_map", height: int = 470) -> dict:
    m = build_map()
    return st_folium(
        m,
        height=height,
        use_container_width=True,
        key=key,
        returned_objects=["last_active_drawing"],
    )


def selection_bounds(result: dict | None) -> tuple[float, float, float, float] | None:
    if not result:
        return None
    drawing = result.get("last_active_drawing")
    if not drawing:
        return None
    geometry = drawing.get("geometry") or {}
    coords = geometry.get("coordinates") or []
    try:
        points = coords[0] if geometry.get("type") == "Polygon" else coords
        lons = [float(p[0]) for p in points]
        lats = [float(p[1]) for p in points]
        return min(lats), min(lons), max(lats), max(lons)
    except (IndexError, TypeError, ValueError):
        return None
