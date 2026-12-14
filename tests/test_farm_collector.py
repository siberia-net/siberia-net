from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

from tools.collect_farm_photos import main


def test_collector_writes_manifest(tmp_path: Path, monkeypatch) -> None:
    photos = tmp_path / 'photos'
    photos.mkdir()
    Image.new('RGB', (64, 48), (40, 90, 40)).save(photos / 'leaf.jpg', 'JPEG')
    out = tmp_path / 'out'
    monkeypatch.setattr(
        sys,
        'argv',
        ['collect_farm_photos.py', str(photos), '--out', str(out)],
    )
    assert main() == 0
    manifests = list(out.glob('manifest-*.json'))
    assert manifests
    payload = json.loads(manifests[0].read_text(encoding='utf-8'))
    assert payload['images'] == 1
    assert payload['duplicates'] == 0
    assert payload['items'][0]['sha256']
    assert list(out.glob('manifest-*.csv'))
