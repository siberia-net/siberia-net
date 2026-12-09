"""Каталог локальных моделей KARDON: целостность, память, провайдер.

Модель считается пригодной, только если файл существует, SHA-256 совпадает с
реестром и объём памяти укладывается в доступный бюджет. Проверка хэша
кэшируется: 1,3 ГБ ONNX не пересчитываются при каждом открытии каталога.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

CACHE_NAME = "model-integrity.json"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _cache_path(data_dir: str | Path | None) -> Path:
    base = Path(data_dir) if data_dir else Path(__file__).resolve().parents[1] / "data"
    path = base / "cache"
    path.mkdir(parents=True, exist_ok=True)
    return path / CACHE_NAME


def _read_cache(data_dir: str | Path | None) -> dict:
    try:
        return json.loads(_cache_path(data_dir).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_cache(data_dir: str | Path | None, cache: dict) -> None:
    try:
        _cache_path(data_dir).write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def sha256_file(path: Path, *, cache: dict | None = None, data_dir: str | Path | None = None) -> str:
    key = str(path.resolve())
    try:
        stat = path.stat()
    except OSError:
        return ""
    signature = f"{int(stat.st_mtime)}:{stat.st_size}"
    cached = (cache or {}).get(key)
    if cached and cached.get("signature") == signature and cached.get("sha256"):
        return cached["sha256"]
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    value = digest.hexdigest()
    if cache is not None:
        cache[key] = {"signature": signature, "sha256": value, "checked_at": _now()}
        _write_cache(data_dir, cache)
    return value


_GPU_CACHE: dict = {"at": 0.0, "value": None}


def hardware() -> dict:
    memory_mb = 0
    try:
        import psutil

        memory_mb = int(psutil.virtual_memory().total / (1024 * 1024))
    except Exception:
        pass
    if time.time() - _GPU_CACHE["at"] > 60:
        value = None
        binary = shutil.which("nvidia-smi")
        if binary:
            try:
                output = subprocess.run(
                    [binary, "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"],
                    capture_output=True,
                    text=True,
                    timeout=4,
                ).stdout.strip()
                if output:
                    name, total, free = [part.strip() for part in output.splitlines()[0].split(",")]
                    value = {"name": name, "vram_mb": int(float(total)), "free_mb": int(float(free))}
            except Exception:
                value = None
        _GPU_CACHE.update({"at": time.time(), "value": value})
    return {"ram_mb": memory_mb, "gpu": _GPU_CACHE["value"]}


def estimate_vram_mb(size_mb: float) -> int:
    """Грубая оценка пикового потребления: веса + активации + CUDA-контекст."""
    estimate = max(256.0, float(size_mb) * 1.55 + 320.0)
    return int(round(estimate / 64.0) * 64)


def _entries(models_dir: Path) -> list[dict]:
    path = models_dir / "registry.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    items = []
    for entry in data.get("models") or []:
        item = dict(entry)
        item["file"] = str(entry.get("weights_file", "")).replace("\\", "/")
        items.append(item)
    return items


def _resolve_file(models_dir: Path, item: dict) -> Path | None:
    raw = item.get("file") or ""
    if not raw:
        return None
    candidate = (models_dir.parent / raw).resolve()
    return candidate if candidate.exists() else None


def catalog(models_dir: str | Path, *, data_dir: str | Path | None = None, verify: bool = False) -> dict:
    models_dir = Path(models_dir)
    cache = _read_cache(data_dir)
    now = time.time()
    items = []
    gpu = hardware()["gpu"]
    vram = int(gpu["vram_mb"]) if gpu else 0

    for entry in _entries(models_dir):
        path = _resolve_file(models_dir, entry)
        size_mb = round(path.stat().st_size / (1024 * 1024), 2) if path else 0.0
        expected = str(entry.get("weights_sha256") or "")
        actual = ""
        if path and expected:
            if verify:
                actual = sha256_file(path, cache=cache, data_dir=data_dir)
            else:
                stat = path.stat()
                cached = cache.get(str(path.resolve())) or {}
                if cached.get("signature") == f"{int(stat.st_mtime)}:{stat.st_size}":
                    actual = cached.get("sha256", "")
        integrity = "unknown"
        if path and expected:
            integrity = ("ok" if actual == expected else "mismatch") if actual else "unchecked"
        elif path:
            integrity = "no-checksum"
        else:
            integrity = "missing"

        vram_mb = estimate_vram_mb(size_mb)
        items.append(
            {
                "id": entry.get("model_id") or path.stem if path else entry.get("model_id", ""),
                "architecture": entry.get("architecture", ""),
                "task": entry.get("task", ""),
                "version": entry.get("version", ""),
                "file": entry.get("file", ""),
                "exists": bool(path),
                "size_mb": size_mb,
                "license": entry.get("weights_license") or entry.get("code_license") or "",
                "runtime": entry.get("runtime", "onnxruntime CPUExecutionProvider"),
                "input_shape": entry.get("input_shape") or [],
                "integrity": integrity,
                "sha256_expected": expected,
                "sha256_actual": actual,
                "vram_estimate_mb": vram_mb,
                "fits_gpu": bool(vram and vram_mb <= vram - 512),
                "verified": entry.get("verification_status", ""),
                "limitations": entry.get("limitations") or [],
            }
        )

    extra = []
    seen = {(models_dir.parent / item["file"]).resolve() for item in items if item["file"]}
    for folder_name in ("candidates", "rejected"):
        folder = models_dir / folder_name
        if not folder.exists():
            continue
        for path in sorted(folder.glob("*.onnx")) + sorted(folder.glob("*.pt")):
            if path.resolve() in seen:
                continue
            extra.append(
                {
                    "id": path.stem,
                    "file": str(path.relative_to(models_dir.parent)).replace("\\", "/"),
                    "folder": folder_name,
                    "size_mb": round(path.stat().st_size / (1024 * 1024), 2),
                    "integrity": "untracked",
                }
            )

    return {
        "models": items,
        "extra": extra,
        "hardware": hardware(),
        "checked_at": _now(),
        "counts": {
            "tracked": len(items),
            "present": sum(1 for item in items if item["exists"]),
            "ok": sum(1 for item in items if item["integrity"] == "ok"),
            "mismatch": sum(1 for item in items if item["integrity"] == "mismatch"),
        },
    }


def find(models_dir: str | Path, model_id: str) -> dict | None:
    data = catalog(models_dir)
    for item in data["models"]:
        if item["id"] == model_id or Path(item["file"]).stem == model_id:
            return item
    return None


def verify(models_dir: str | Path, model_id: str, *, data_dir: str | Path | None = None) -> dict:
    models_dir = Path(models_dir)
    for entry in _entries(models_dir):
        if entry.get("model_id") != model_id and (Path(entry.get("file", "")).stem != model_id):
            continue
        path = _resolve_file(models_dir, entry)
        if not path:
            return {"id": model_id, "status": "missing", "ok": False}
        cache = _read_cache(data_dir)
        actual = sha256_file(path, cache=cache, data_dir=data_dir)
        cache[str(path.resolve())]["checked_at"] = _now()
        _write_cache(data_dir, cache)
        expected = str(entry.get("weights_sha256") or "")
        return {
            "id": model_id,
            "status": "ok" if actual == expected else "mismatch",
            "ok": bool(expected) and actual == expected,
            "sha256_expected": expected,
            "sha256_actual": actual,
            "size_mb": round(path.stat().st_size / (1024 * 1024), 2),
        }
    return {"id": model_id, "status": "unknown", "ok": False}


def plan(models_dir: str | Path, model_id: str, *, vram_mb: int | None = None) -> dict:
    """Выбрать провайдер и объяснить откат на CPU."""
    item = find(models_dir, model_id)
    if item is None:
        raise KeyError("Модель не найдена в реестре.")
    if not item["exists"]:
        return {"id": model_id, "provider": "none", "ok": False, "reason": "файл модели отсутствует"}
    if item["integrity"] == "mismatch":
        return {"id": model_id, "provider": "none", "ok": False, "reason": "SHA-256 не совпадает с реестром"}
    available = vram_mb if vram_mb is not None else int((hardware().get("gpu") or {}).get("vram_mb") or 0)
    if available and item["vram_estimate_mb"] <= available - 512:
        return {
            "id": model_id,
            "provider": "cuda",
            "ok": True,
            "vram_mb": item["vram_estimate_mb"],
            "available_mb": available,
            "reason": "модель помещается в память GPU",
        }
    return {
        "id": model_id,
        "provider": "cpu",
        "ok": True,
        "vram_mb": item["vram_estimate_mb"],
        "available_mb": available,
        "reason": "недостаточно VRAM или GPU не найден; выбран CPU",
    }
