from __future__ import annotations

import json
from pathlib import Path

from kardon.agro.exchange import ExchangePacket
from kardon.agro.one_c import OneCConfig, build_payload, load_config, validate_payload


class _Plan:
    plan_id = 'plan-1'
    approved_by = 'агроном'


def _packet() -> ExchangePacket:
    return ExchangePacket(
        plan_id='plan-1',
        sha256='abc',
        rows=[
            {
                'sector_id': 'F001',
                'crop': 'пшеница',
                'work': 'treat',
                'drone_id': 'U-01',
                'priority': 1,
                'risk': 0.8,
                'volume_l': 2.5,
                'unit': 'л',
                'reason': 'risk 0.80',
            }
        ],
        liters=2.5,
        scouts=0,
    )


def test_config_loads_mapping_and_hides_password(tmp_path: Path) -> None:
    path = tmp_path / 'one_c.json'
    path.write_text(
        json.dumps(
            {
                'base_url': 'http://1c.local/base',
                'organization': 'ООО Поле',
                'warehouse': 'Склад №1',
                'responsible': 'Иванов',
                'username': 'user',
                'password': 'secret',
                'mapping': {'treat': 'Опрыскивание'},
            }
        ),
        encoding='utf-8',
    )
    config = load_config(path)
    assert config.configured is True
    masked = config.masked()
    assert masked['responsible'] == 'Иванов'
    assert masked['mapping'] == {'treat': 'Опрыскивание'}
    assert 'secret' not in json.dumps(masked)


def test_payload_maps_nomenclature_and_validates() -> None:
    config = OneCConfig(
        base_url='http://1c.local',
        organization='ООО Поле',
        warehouse='Склад №1',
        mapping={'treat': 'Опрыскивание'},
    )
    payload = build_payload(_Plan(), _packet(), config)  # type: ignore[arg-type]
    assert payload['rows'][0]['work'] == 'Опрыскивание'
    assert validate_payload(payload) == []

    broken = {
        'document': {'organization': '', 'warehouse': '', 'approved_by': ''},
        'rows': [{'sector': '', 'work': '', 'volume_l': -1}],
    }
    issues = validate_payload(broken)
    assert any('организация' in issue for issue in issues)
    assert any('склад' in issue for issue in issues)
    assert any('отрицательный' in issue for issue in issues)
