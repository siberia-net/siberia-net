"""Профиль организации и фирменное оформление отчётов."""

from __future__ import annotations

import base64
import binascii
import io
import json
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from kardon.core import workspace

SETTING = "org_profile"
DEFAULT = {
    "name": "",
    "unit": "",
    "footer": "",
    "logo": "",
}


def _clean(value: object, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


def load(data_dir: str | Path, db_path=None) -> dict:
    data_dir = Path(data_dir)
    try:
        stored = json.loads(workspace.get_setting(SETTING, "{}", db_path=db_path))
    except (TypeError, ValueError):
        stored = {}
    profile = {**DEFAULT, **(stored if isinstance(stored, dict) else {})}
    logo = profile.get("logo") or ""
    profile["logo"] = logo if logo and logo_path(data_dir).exists() else ""
    return profile


def logo_path(data_dir: str | Path) -> Path:
    return Path(data_dir) / "branding" / "logo.png"


def save(data_dir: str | Path, payload: dict, db_path=None) -> dict:
    data_dir = Path(data_dir)
    current = load(data_dir, db_path=db_path)
    profile = {
        "name": _clean(payload.get("name", current.get("name")), 160),
        "unit": _clean(payload.get("unit", current.get("unit")), 160),
        "footer": _clean(payload.get("footer", current.get("footer")), 240),
        "logo": current.get("logo", ""),
    }
    logo_data = payload.get("logo_data_url")
    if logo_data is not None:
        if not logo_data:
            logo_path(data_dir).unlink(missing_ok=True)
            profile["logo"] = ""
        else:
            profile["logo"] = _save_logo(data_dir, str(logo_data))
    workspace.set_setting(SETTING, json.dumps(profile, ensure_ascii=False), db_path=db_path)
    return profile


def _save_logo(data_dir: Path, data_url: str) -> str:
    if not data_url.startswith("data:image/"):
        raise ValueError("Логотип должен быть изображением PNG, JPEG или WEBP.")
    try:
        header, encoded = data_url.split(",", 1)
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Не удалось прочитать изображение логотипа.") from exc
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("Логотип больше 2 МБ.")
    try:
        with Image.open(io.BytesIO(raw)) as image:
            image.load()
            if image.width > 2048 or image.height > 2048:
                raise ValueError("Логотип больше 2048 px по стороне.")
            picture = image.convert("RGBA")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Файл логотипа повреждён или не является изображением.") from exc
    target = logo_path(data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    picture.save(target, "PNG", optimize=True)
    return target.name
