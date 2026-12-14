"""Collect and describe farm photos for a pilot.

Scans a folder, validates images, removes duplicates by SHA-256, extracts EXIF
date/GPS when present and optionally classifies each photo with the active
ONNX model. The images stay on the farm machine; only the manifest is shared.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SUFFIXES = {'.jpg', '.jpeg', '.png', '.webp'}
GPS_LAT_REF = 1
GPS_LAT = 2
GPS_LON_REF = 3
GPS_LON = 4
EXIF_DATETIME = 36867
EXIF_DATETIME_ORIGINAL = 306


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _rational(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _gps_coord(ifd: Any, ref_tag: int, value_tag: int) -> float | None:
    try:
        values = ifd[value_tag]
        ref = str(ifd.get(ref_tag, 'N'))
        degrees = _rational(values[0])
        minutes = _rational(values[1])
        seconds = _rational(values[2])
        result = degrees + minutes / 60 + seconds / 3600
        return -result if ref in ('S', 'W') else result
    except (KeyError, IndexError, TypeError):
        return None


def exif_info(path: Path) -> dict[str, object]:
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            taken = exif.get(EXIF_DATETIME) or exif.get(EXIF_DATETIME_ORIGINAL)
            lat = lon = None
            try:
                gps = exif.get_ifd(34853)
                lat = _gps_coord(gps, GPS_LAT_REF, GPS_LAT)
                lon = _gps_coord(gps, GPS_LON_REF, GPS_LON)
            except (KeyError, TypeError):
                pass
            return {'taken_at': str(taken or ''), 'lat': lat, 'lon': lon}
    except (OSError, ValueError):
        return {'taken_at': '', 'lat': None, 'lon': None}


def main() -> int:
    parser = argparse.ArgumentParser(description='Farm photo pilot collector')
    parser.add_argument('folder', type=Path)
    parser.add_argument('--out', type=Path, default=Path('data/agro/pilot'))
    parser.add_argument('--field', default='', help='field or block label')
    parser.add_argument('--crop', default='', help='crop label')
    parser.add_argument('--classify', action='store_true', help='run the active ONNX model')
    args = parser.parse_args()

    if not args.folder.exists():
        raise SystemExit(f'Нет папки: {args.folder}')
    args.out.mkdir(parents=True, exist_ok=True)

    model = None
    if args.classify:
        from kardon.agro.models import active_model_id, model_dir
        from kardon.agro.vision import AgroVisionModel

        model_id = active_model_id()
        model_path = model_dir(model_id) / 'model.onnx'
        if not model_path.exists():
            raise SystemExit(f'Нет ONNX-модели: {model_path}')
        model = AgroVisionModel(model_path)

    seen: set[str] = set()
    rows: list[dict[str, object]] = []
    duplicates = 0
    errors = 0
    for path in sorted(args.folder.rglob('*')):
        if not path.is_file() or path.suffix.lower() not in SUFFIXES:
            continue
        try:
            with Image.open(path) as image:
                image.load()
                width, height = image.size
            digest = sha256(path)
        except (OSError, ValueError) as error:
            errors += 1
            print(f'ERROR {path}: {error}')
            continue
        if digest in seen:
            duplicates += 1
            continue
        seen.add(digest)
        row: dict[str, object] = {
            'file': str(path),
            'sha256': digest,
            'width': width,
            'height': height,
            'field': args.field,
            'crop': args.crop,
        }
        row.update(exif_info(path))
        if model is not None:
            try:
                with Image.open(path) as image:
                    diagnosis = model.predict(image)
                row.update(
                    {
                        'predicted_crop': diagnosis.crop,
                        'predicted_disease': diagnosis.disease,
                        'confidence': round(diagnosis.confidence, 4),
                        'needs_review': diagnosis.needs_review,
                        'model': diagnosis.model,
                    }
                )
            except Exception as error:  # noqa: BLE001 - one bad file must not stop the batch
                row['model_error'] = str(error)
        rows.append(row)

    stamp = datetime.now(UTC).strftime('%Y%m%d-%H%M%S')
    json_path = args.out / f'manifest-{stamp}.json'
    csv_path = args.out / f'manifest-{stamp}.csv'
    json_path.write_text(
        json.dumps(
            {
                'created_at': datetime.now(UTC).isoformat(timespec='seconds'),
                'folder': str(args.folder),
                'images': len(rows),
                'duplicates': duplicates,
                'errors': errors,
                'items': rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding='utf-8',
    )
    columns = [
        'file', 'sha256', 'width', 'height', 'field', 'crop', 'taken_at', 'lat', 'lon',
        'predicted_crop', 'predicted_disease', 'confidence', 'needs_review', 'model', 'model_error',
    ]
    with csv_path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter=';')
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, '') for key in columns})

    print(
        json.dumps(
            {
                'images': len(rows),
                'duplicates': duplicates,
                'errors': errors,
                'json': str(json_path),
                'csv': str(csv_path),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
