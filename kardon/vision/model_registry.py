"""Реестр ML-моделей проекта.

`models/registry.json` — источник истины о моделях; этот модуль только читает
реестр, проверяет веса и сообщает, какие модели доступны локально.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("KARDON_ROOT") or Path(__file__).resolve().parents[2])
MODELS_DIR = Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models")
REGISTRY_PATH = MODELS_DIR / "registry.json"

STATUSES = (
    "CANDIDATE",
    "VERIFIED_RUNTIME",
    "VALIDATED",
    "REJECTED",
    "BLOCKED",
    "DEPRECATED",
)


class RegistryError(RuntimeError):
    pass


def load_registry(path: str | Path | None = None) -> dict:
    registry_path = Path(path or REGISTRY_PATH)
    if not registry_path.exists():
        raise RegistryError(f"registry not found: {registry_path}")
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        raise RegistryError(f"unsupported registry schema: {data.get('schema_version')}")
    return data


def list_models(
    *, task: str | None = None, status: str | None = None, path: str | Path | None = None
) -> list[dict]:
    models = load_registry(path)["models"]
    if task:
        models = [m for m in models if m.get("task") == task]
    if status:
        models = [m for m in models if m.get("verification_status") == status]
    return models


def get_model(model_id: str | None = None, path: str | Path | None = None) -> dict:
    registry = load_registry(path)
    wanted = model_id or registry["default_model_id"]
    for model in registry["models"]:
        if model["model_id"] == wanted:
            return model
    raise RegistryError(f"model not registered: {wanted}")


def default_model_id(path: str | Path | None = None) -> str:
    return load_registry(path)["default_model_id"]


def model_path(entry: dict) -> Path:
    path = Path(entry["weights_file"])
    if path.is_absolute():
        return path
    parts = path.parts
    if parts and parts[0] == "models":
        return MODELS_DIR.joinpath(*parts[1:])
    return MODELS_DIR / path


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for block in iter(lambda: fh.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def weights_present(entry: dict) -> bool:
    return model_path(entry).exists()


def verify_weights(entry: dict) -> str:
    """Проверить SHA-256 весов; вернуть fingerprint. Бросает RegistryError."""
    path = model_path(entry)
    if not path.exists():
        raise RegistryError(f"weights not found: {path}")
    expected = (entry.get("weights_sha256") or "").lower()
    if not expected:
        raise RegistryError(f"weights_sha256 is not set for {entry['model_id']}")
    actual = sha256_file(path)
    if actual != expected:
        raise RegistryError(
            f"weights hash mismatch for {entry['model_id']}: expected {expected[:12]}…, got {actual[:12]}…"
        )
    return actual


def available_models(
    *, path: str | Path | None = None, include_rejected: bool = False, task: str | None = None
) -> list[dict]:
    out = []
    for entry in list_models(task=task, path=path):
        if not include_rejected and entry.get("verification_status") in ("REJECTED", "BLOCKED"):
            continue
        if weights_present(entry):
            out.append(entry)
    return out


def update_registry(
    *, model_id: str, fields: dict, path: str | Path | None = None
) -> dict:
    """Обновить поля одной модели и записать реестр. Для benchmark-скрипта."""
    registry_path = Path(path or REGISTRY_PATH)
    data = load_registry(registry_path)
    for model in data["models"]:
        if model["model_id"] == model_id:
            model.update(fields)
            registry_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            return model
    raise RegistryError(f"model not registered: {model_id}")
