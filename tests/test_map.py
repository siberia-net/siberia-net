from __future__ import annotations

import folium

from research.streamlit_ui.ui import mapview


def test_map_has_five_demo_markers_and_two_layers() -> None:
    m = mapview.build_map()
    markers = [c for c in m._children.values() if isinstance(c, folium.Marker)]
    layers = [c for c in m._children.values() if isinstance(c, folium.raster_layers.TileLayer)]
    assert len(markers) == 5
    assert len(layers) == 2
    names = {c.layer_name for c in layers}
    assert "Спутник (Esri)" in names
    assert "OpenStreetMap" in names


def test_selection_bounds() -> None:
    result = {
        "last_active_drawing": {
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[84.0, 56.0], [86.0, 56.0], [86.0, 58.0], [84.0, 58.0], [84.0, 56.0]]],
            }
        }
    }
    bounds = mapview.selection_bounds(result)
    assert bounds == (56.0, 84.0, 58.0, 86.0)
    assert mapview.selection_bounds(None) is None
