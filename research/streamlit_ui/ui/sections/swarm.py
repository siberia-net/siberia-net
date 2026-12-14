from __future__ import annotations

import folium
from folium.plugins import Draw
import streamlit as st
from streamlit_folium import st_folium

from research.swarm.mission_runner import MissionRunner
from research.streamlit_ui.ui import components
from research.streamlit_ui.ui.mapview import MAP_CSS, selection_bounds
from research.streamlit_ui.ui.theme import ACCENT, AMBER, GREEN, RED

STATUS_COLORS = {
    'active': GREEN,
    'charging': AMBER,
    'failed': '#7C8788',
    'compromised': RED,
}

STATUS_LABELS = {
    'active': 'В работе',
    'charging': 'На базе / зарядка',
    'failed': 'Отказ',
    'compromised': 'Изолирован (атака)',
}


def _get_runner() -> MissionRunner:
    if 'swarm_runner' not in st.session_state:
        st.session_state['swarm_runner'] = MissionRunner()
    return st.session_state['swarm_runner']


def _build_swarm_map(runner: MissionRunner) -> folium.Map:
    lats = [p[0] for p in runner.zone]
    lons = [p[1] for p in runner.zone]
    center = [(min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2]

    m = folium.Map(
        location=center,
        zoom_start=12,
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
    )
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        attr='Tiles © Esri',
        name='Спутник (Esri)',
        show=True,
        max_zoom=18,
        max_native_zoom = 14,
    ).add_to(m)
    folium.TileLayer(
        tiles='OpenStreetMap',
        attr='© OpenStreetMap contributors',
        name='OpenStreetMap',
        show=False,
        max_zoom=19,
    ).add_to(m)

    folium.Polygon(
        locations=[[p[0], p[1]] for p in runner.zone],
        color=ACCENT,
        weight=2,
        dash_array='6',
        fill=True,
        fill_opacity=0.08,
        tooltip='Бортовой геофенс',
    ).add_to(m)

    for d in runner.engine.drones:
        color = STATUS_COLORS.get(d.status, '#7C8788')
        if d.route:
            path = [[d.x, d.y]] + [[p[0], p[1]] for p in d.route]
            folium.PolyLine(
                locations=path,
                color=color,
                weight=2,
                opacity=0.65,
            ).add_to(m)

        icon = folium.DivIcon(
            icon_size=(14, 14),
            icon_anchor=(7, 7),
            html=f'<div class="sib-marker" style="background:{color}"></div>',
        )
        status_text = STATUS_LABELS.get(d.status, d.status)
        popup = folium.Popup(
            f'<div style="font-family:monospace;font-size:11px;min-width:160px">'
            f'<b>{d.drone_id}</b><br>'
            f'Статус: {status_text}<br>'
            f'Заряд: {d.battery:.1f}%<br>'
            f'Точек осталось: {len(d.route)}</div>',
            max_width=240,
        )
        folium.Marker(
            location=[d.x, d.y],
            icon=icon,
            tooltip=f'{d.drone_id} · {d.battery:.0f}%',
            popup=popup,
        ).add_to(m)

    for item in runner.findings:
        conf_pct = int(item['confidence'] * 100)
        label = item['label']
        drone_id = item['drone_id']
        tick = item['tick']
        folium.CircleMarker(
            location=[item['lat'], item['lon']],
            radius=6,
            color=RED,
            fill=True,
            fill_color=AMBER,
            fill_opacity=0.9,
            tooltip=f'{label} ({conf_pct}%)',
            popup=f'<b>{label}</b><br>Дрон: {drone_id}<br>Тик: {tick}',
        ).add_to(m)

    Draw(
        export=False,
        position='topleft',
        draw_options={
            'polyline': False,
            'polygon': False,
            'circle': False,
            'circlemarker': False,
            'marker': False,
            'rectangle': True,
        },
        edit_options={'edit': False, 'remove': True},
    ).add_to(m)
    folium.LayerControl(collapsed=False, position='topright').add_to(m)
    m.get_root().html.add_child(folium.Element(MAP_CSS))
    return m


def render() -> None:
    runner = _get_runner()
    metrics = runner.get_metrics()

    components.section(
        '01',
        'Управление роем и Zero Trust',
        'Динамическая маршрутизация, автоподмена при отказах и защита от кибератак',
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric('Покрытие зоны', f"{metrics['coverage']}%", f"Тик {metrics['tick']}")
    c2.metric('Активные дроны', f"{metrics['active']} / {metrics['total_drones']}")
    c3.metric('Средний заряд', f"{metrics['avg_battery']}%")
    c4.metric('Отражено атак', metrics['incidents'], f"Находок: {metrics['findings']}")

    with st.expander('Параметры миссии и пресеты демо', expanded=False):
        cfg1, cfg2, cfg3 = st.columns([1, 1, 1.5])
        n_drones = cfg1.slider('Число дронов', 3, 10, runner.n_drones, key='swarm_n_drones')
        mode_choice = cfg2.selectbox(
            'Детектор находок',
            ['mock', 'vision'],
            index=0 if runner.mode == 'mock' else 1,
            format_func=lambda v: 'Mock (быстро, без GPU)' if v == 'mock' else 'Kardon Vision (папка кадров)',
            key='swarm_mode',
        )
        frames_path = cfg3.text_input(
            'Папка кадров для Vision',
            value=str(runner.frames_dir) if runner.frames_dir else 'data',
            key='swarm_frames_dir',
        )
        if st.button('Применить параметры и перезапустить', use_container_width=True):
            runner.reset(n_drones=n_drones, mode=mode_choice, frames_dir=frames_path)
            st.rerun()

        st.markdown('**Быстрые сценарии (1 клик для демо)**')
        p1, p2, p3 = st.columns(3)
        if p1.button('Сценарий 1: Штатный облёт', use_container_width=True):
            runner.run_preset('patrol')
            st.rerun()
        if p2.button('Сценарий 2: Отказ и подмена', use_container_width=True):
            runner.run_preset('failure')
            st.rerun()
        if p3.button('Сценарий 3: Кибератака', use_container_width=True):
            runner.run_preset('attack')
            st.rerun()

    ctrl1, ctrl2, ctrl3, ctrl4, ctrl5 = st.columns([1, 1, 1, 1.3, 1.3])
    if ctrl1.button('Шаг +1', use_container_width=True):
        runner.step(1)
        st.rerun()
    if ctrl2.button('Шаг +5', use_container_width=True, type='primary'):
        runner.step(5)
        st.rerun()
    if ctrl3.button('Сброс', use_container_width=True):
        runner.reset()
        st.rerun()
    ctrl5.download_button(
        'Отчёт JSON',
        data=runner.export_report().encode('utf-8'),
        file_name=f"kardon_swarm_tick_{metrics['tick']}.json",
        mime='application/json',
        use_container_width=True,
    )

    map_col, side_col = st.columns([2.2, 1])

    with map_col:
        map_result = st_folium(
            _build_swarm_map(runner),
            height=480,
            use_container_width=True,
            key='swarm_live_map',
            returned_objects=['last_active_drawing'],
        )
        bounds = selection_bounds(map_result)
        if bounds is not None:
            min_lat, min_lon, max_lat, max_lon = bounds
            if ctrl4.button('Зона с карты', use_container_width=True):
                new_zone = [
                    (min_lat, min_lon),
                    (max_lat, min_lon),
                    (max_lat, max_lon),
                    (min_lat, max_lon),
                ]
                runner.reset(zone=new_zone)
                st.rerun()

    with side_col:
        st.markdown('**Симуляция ЧП и кибератак**')
        drone_ids = [d.drone_id for d in runner.engine.drones]
        target = st.selectbox('Целевой дрон', drone_ids, key='swarm_target_drone')

        if st.button('1. Вывести дрон из строя', use_container_width=True):
            runner.trigger_failure(target)
            st.rerun()
        if st.button('2. Подмена GPS (спуфинг)', use_container_width=True):
            runner.trigger_gps_spoof(target)
            st.rerun()
        if st.button('3. Угон за геофенс', use_container_width=True):
            runner.trigger_geofence_attack(target)
            st.rerun()

        st.divider()
        st.markdown('**Журнал аудита (AuditLog)**')
        if metrics['audit_valid']:
            st.success('Цепочка хэшей подтверждена')
        else:
            st.error('Обнаружена подделка журнала!')

        if st.button('Подменить запись в логе', use_container_width=True):
            runner.tamper_audit_log()
            st.rerun()

        recent = list(reversed(runner.engine.audit.entries[-8:]))
        if recent:
            for entry in recent:
                details = entry.get('payload') or entry.get('details') or entry.get('data')
                if details is None:
                    details = {
                        k: v for k, v in entry.items()
                        if k not in ('tick', 'event', 'hash', 'prev_hash')
                    }
                st.caption(f"Тик {entry.get('tick', 0)} · `{entry.get('event', '')}` · {details}")

    st.divider()
    tab_drones, tab_findings = st.tabs(['Телеметрия парка', f'Находки ({len(runner.findings)})'])
    with tab_drones:
        rows = [
            {
                'Дрон': d.drone_id,
                'Статус': STATUS_LABELS.get(d.status, d.status),
                'Заряд, %': round(d.battery, 1),
                'Широта': round(d.x, 5),
                'Долгота': round(d.y, 5),
                'Точек в маршруте': len(d.route),
            }
            for d in runner.engine.drones
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)

    with tab_findings:
        if runner.findings:
            st.dataframe(runner.findings, use_container_width=True, hide_index=True)
        else:
            components.empty('Нажмите «Шаг +5» или запустите сценарий, чтобы увидеть находки')