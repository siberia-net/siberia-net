from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ml' / 'training'))

from eval_farm_folder import summarize  # noqa: E402


def test_summarize_counts_and_calibration() -> None:
    rows = [
        ('Apple', 'Apple', 0.9),
        ('Apple', 'Apple', 0.8),
        ('Apple', 'Corn', 0.6),
        ('Corn', 'Corn', 0.7),
    ]
    result = summarize(rows, ['Apple', 'Corn'])
    assert result['images'] == 4
    assert result['accuracy'] == 0.75
    assert result['per_label']['Apple']['support'] == 3
    assert result['per_label']['Apple']['recall'] == 0.6667
    assert result['per_label']['Corn']['precision'] == 0.5
    assert result['confusions'][0] == {'truth': 'Apple', 'predicted': 'Corn', 'count': 1}
    assert result['calibration']
    assert 0 <= result['ece'] <= 1
