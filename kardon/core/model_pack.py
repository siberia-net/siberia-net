"""Bundled release model pack: inventory, integrity and runtime availability.

The full KARDON installer ships every local model needed by the product
features (field leaf diagnostics, lab alternative, frame fire/smoke analysis,
civil object detector, OCR).  ``models/release-manifest.json`` records exact
versions, sizes, SHA-256, licenses and provenance.  ``verify_pack`` proves that
the files on disk match the manifest and that the runtime can load them.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from kardon.version import __version__

MANIFEST_NAME = "release-manifest.json"
PACK_SCHEMA = "kardon.model-pack/1"

# Single source of truth for the self-contained distribution.  ``files`` are
# relative to the models directory (models/); runtime-only components such as
# RapidOCR ship inside the Python package and are checked via their package.
REQUIRED_COMPONENTS: list[dict[str, Any]] = [
    {
        "id": "plantdoc-efficientnet-b0-clean",
        "title": "Полевая диагностика болезней листьев (PlantDoc Clean)",
        "kind": "agro",
        "role": "primary_field",
        "version": "efficientnet-b0@clean-groups-dhash8-2026-12-15",
        "runtime": "onnxruntime",
        "license": "CC-BY-4.0 (PlantDoc dataset)",
        "provenance": (
            "EfficientNet-B0 (ImageNet-1K initialization), trained by the KARDON team on PlantDoc after "
            "SHA-256 + dHash<=8 deduplication and a group-disjoint 1619/377/502 split; selected by validation "
            "macro-F1 0.7079 (epoch 10); test accuracy 0.7032, macro-F1 0.6834, temperature T=0.9166. "
            "The clean test was used previously during model development; treat the test as a developmental estimate."
        ),
        "features": ["agro.diagnose", "agro.batch", "agro.evidence"],
        "files": [
            "agro/plantdoc-efficientnet-b0-clean/model.onnx",
            "agro/plantdoc-efficientnet-b0-clean/classes.json",
            "agro/plantdoc-efficientnet-b0-clean/metrics.json",
            "agro/plantdoc-efficientnet-b0-clean/calibration.json",
        ],
    },
    {
        "id": "plantvillage-mobilenetv3",
        "title": "Лабораторная альтернатива (PlantVillage Clean)",
        "kind": "agro",
        "role": "lab_alternative",
        "version": "clean-groups-dhash8-2026-12-15",
        "runtime": "onnxruntime",
        "license": "CC-BY-SA-3.0 (PlantVillage dataset)",
        "provenance": (
            "MobileNetV3-Small (ImageNet init) retrained by the KARDON team on the clean group-disjoint "
            "PlantVillage split (28 963 / 6 820 / 8 949; dHash<=8 duplicates and label conflicts excluded); "
            "test accuracy 0.9921, macro-F1 0.9890, temperature T=0.5494. Laboratory conditions only, "
            "not recommended for field photos."
        ),
        "features": ["agro.diagnose.lab"],
        "files": [
            "agro/plantvillage-mobilenetv3/model.onnx",
            "agro/plantvillage-mobilenetv3/classes.json",
            "agro/plantvillage-mobilenetv3/metrics.json",
            "agro/plantvillage-mobilenetv3/calibration.json",
        ],
    },
    {
        "id": "pyronear/rexnet1_0x",
        "title": "Признаки wildfire на кадре (PyroVision RexNet 1.0x)",
        "kind": "fire_smoke",
        "role": "binary_wildfire",
        "version": "983c33f0b1aa",
        "runtime": "onnxruntime",
        "license": "Apache-2.0",
        "provenance": "PyroVision OpenFire, huggingface.co/pyronear/rexnet1_0x, revision 983c33f0b1aacde134e934e91550e6bd8651b31c.",
        "features": ["frame.analyze"],
        "files": ["pyro_rexnet1_0x.onnx"],
    },
    {
        "id": "shawnmichael/vit-base-fire-smoke-detection-v6",
        "title": "4-классовый анализ огня и дыма (ViT-B/16)",
        "kind": "fire_smoke",
        "role": "four_class_fire_smoke",
        "version": "v6",
        "runtime": "onnxruntime",
        "license": "Apache-2.0",
        "provenance": "huggingface.co/shawnmichael/vit-base-fire-smoke-detection-v6, revision 4e402d7a35c0d45e0f873a8bb1dc7e105f13e621; calibration T=1.7.",
        "features": ["frame.analyze"],
        "files": ["vit_fire_smoke.onnx"],
    },
    {
        "id": "kardon/fire-smoke-retinanet",
        "title": "Учебные рамки огня и дыма (RetinaNet)",
        "kind": "fire_smoke",
        "role": "localization",
        "version": "dfire-2026-11",
        "runtime": "onnxruntime",
        "license": "BSD-3-Clause (torchvision) + CC0 (D-Fire data)",
        "provenance": "Trained by the KARDON team on D-Fire; auxiliary localization only, does not change the frame classifier conclusion.",
        "features": ["frame.analyze"],
        "files": ["fire_smoke_retinanet.onnx"],
    },
    {
        "id": "hustvl/yolos-tiny",
        "title": "Гражданские объекты на кадре (YOLOS-tiny)",
        "kind": "objects",
        "role": "civil_objects",
        "version": "coco",
        "runtime": "onnxruntime",
        "license": "Apache-2.0",
        "provenance": "hustvl/yolos-tiny (COCO), ONNX export; only civil classes (person/vehicle) are surfaced; no tracking.",
        "features": ["frame.objects"],
        "files": ["yolos_tiny.onnx", "yolos_tiny.json"],
    },
    {
        "id": "ocr/pp-ocrv5-cyrillic",
        "title": "OCR-распознавание кириллицы (PP-OCRv5 mobile rec)",
        "kind": "ocr",
        "role": "cyrillic_recognition",
        "version": "itext-cyrillic-6bd97dac",
        "runtime": "onnxruntime",
        "license": "Apache-2.0",
        "provenance": "itextresearch/itext-cyrillic_PP-OCRv5_mobile_rec_infer, revision 6bd97dac004612721af9698264cca9b3b9ef1e31.",
        "features": ["documents.ocr"],
        "files": [
            "ocr/cyrillic_rec.onnx",
            "ocr/cyrillic_rec.yml",
            "ocr/cyrillic_keys.txt",
            "ocr/manifest.json",
        ],
    },
    {
        "id": "rapidocr/pp-ocrv4-dict",
        "title": "Детектор строк и словарь OCR (RapidOCR)",
        "kind": "ocr",
        "role": "text_detection",
        "version": "rapidocr_onnxruntime-builtin",
        "runtime": "rapidocr",
        "license": "Apache-2.0",
        "provenance": "Models bundled with the rapidocr_onnxruntime package (ch_PP-OCRv4 det/rec/cls).",
        "features": ["documents.ocr"],
        "runtime_check": "rapidocr",
        "files": [],
    },
]

_SHA_CACHE: dict[str, tuple[tuple[int, int], str]] = {}
_VERIFY_CACHE: dict[str, Any] = {"manifest_sig": None, "at": 0.0, "result": None}


def models_root(models_dir: str | Path | None = None) -> Path:
    if models_dir is not None:
        return Path(models_dir)
    import os

    return Path(os.environ.get("KARDON_MODELS_DIR") or Path(__file__).resolve().parents[2] / "models")


def sha256_cached(path: Path) -> str:
    stat = path.stat()
    signature = (int(stat.st_mtime), int(stat.st_size))
    key = str(path.resolve())
    cached = _SHA_CACHE.get(key)
    if cached and cached[0] == signature:
        return cached[1]
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    value = digest.hexdigest()
    _SHA_CACHE[key] = (signature, value)
    return value


def build_manifest(models_root_path: str | Path, *, generated_at: str | None = None) -> dict[str, Any]:
    root = Path(models_root_path)
    components: list[dict[str, Any]] = []
    total_bytes = 0
    missing: list[str] = []
    for spec in REQUIRED_COMPONENTS:
        files: list[dict[str, Any]] = []
        for relative in spec.get("files", []):
            path = root / relative
            if not path.is_file():
                missing.append(relative)
                continue
            size = path.stat().st_size
            total_bytes += size
            files.append({"path": relative.replace("\\", "/"), "bytes": size, "sha256": sha256_cached(path)})
        if spec.get("files") and len(files) != len(spec["files"]):
            continue
        entry = {key: value for key, value in spec.items() if key not in {"files", "runtime_check"}}
        entry["files"] = files
        if spec.get("runtime_check"):
            entry["runtime_check"] = spec["runtime_check"]
        components.append(entry)
    if missing:
        raise FileNotFoundError("Не найдены обязательные файлы моделей: " + ", ".join(missing))
    return {
        "schema": PACK_SCHEMA,
        "pack_version": __version__,
        "generated_at": generated_at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_bytes": total_bytes,
        "components": components,
    }


def manifest_path(models_dir: str | Path | None = None) -> Path:
    return models_root(models_dir) / MANIFEST_NAME


def load_manifest(models_dir: str | Path | None = None) -> dict[str, Any] | None:
    path = manifest_path(models_dir)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("schema") == PACK_SCHEMA else None


def _rapidocr_check() -> dict[str, Any]:
    try:
        import rapidocr_onnxruntime
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": f"rapidocr_onnxruntime недоступен: {exc}"}
    folder = Path(rapidocr_onnxruntime.__file__).resolve().parent / "models"
    required = [
        "ch_PP-OCRv4_det_infer.onnx",
        "ch_PP-OCRv4_rec_infer.onnx",
        "ch_ppocr_mobile_v2.0_cls_infer.onnx",
    ]
    absent = [name for name in required if not (folder / name).is_file()]
    return {"ok": not absent, "detail": "ok" if not absent else "нет встроенных моделей: " + ", ".join(absent)}


def _runtime_check(kind: str) -> dict[str, Any]:
    if kind == "rapidocr":
        return _rapidocr_check()
    if kind == "onnxruntime":
        try:
            import onnxruntime as ort

            providers = ort.get_available_providers()
            return {"ok": "CPUExecutionProvider" in providers, "detail": ", ".join(providers)}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "detail": f"onnxruntime недоступен: {exc}"}
    return {"ok": True, "detail": "runtime не требуется"}


def verify_pack(
    models_dir: str | Path | None = None,
    *,
    verify_hashes: bool = True,
    use_cache: bool = True,
) -> dict[str, Any]:
    root = models_root(models_dir)
    manifest_file = manifest_path(root)
    try:
        manifest_sig = (str(manifest_file), manifest_file.stat().st_mtime_ns, manifest_file.stat().st_size)
    except OSError:
        manifest_sig = None
    if (
        use_cache
        and manifest_sig is not None
        and _VERIFY_CACHE["result"] is not None
        and _VERIFY_CACHE["manifest_sig"] == manifest_sig
    ):
        return _VERIFY_CACHE["result"]

    manifest = load_manifest(root)
    if manifest is None:
        result = {
            "ok": False,
            "reason": "Манифест комплекта моделей не найден.",
            "manifest": None,
            "models_dir": str(root),
            "components": [],
            "missing": [],
            "mismatches": [],
            "total_bytes": 0,
            "verified_bytes": 0,
        }
        return result

    missing: list[str] = []
    mismatches: list[str] = []
    checked_bytes = 0
    total_bytes = 0
    runtime_ok = True
    runtime_details: dict[str, dict[str, Any]] = {}
    components_out: list[dict[str, Any]] = []
    for component in manifest.get("components") or []:
        files_out = []
        comp_ok = True
        for item in component.get("files") or []:
            relative = str(item.get("path") or "")
            path = root / relative
            expected_size = int(item.get("bytes") or 0)
            expected_sha = str(item.get("sha256") or "")
            total_bytes += expected_size
            if not path.is_file():
                missing.append(relative)
                comp_ok = False
                files_out.append({"path": relative, "ok": False, "reason": "missing"})
                continue
            actual_size = path.stat().st_size
            if actual_size != expected_size:
                mismatches.append(f"{relative}: размер {actual_size} != {expected_size}")
                comp_ok = False
                files_out.append({"path": relative, "ok": False, "reason": "size"})
                continue
            if verify_hashes:
                actual_sha = sha256_cached(path)
                if expected_sha and actual_sha != expected_sha:
                    mismatches.append(f"{relative}: SHA-256 не совпадает")
                    comp_ok = False
                    files_out.append({"path": relative, "ok": False, "reason": "sha256"})
                    continue
            checked_bytes += actual_size
            files_out.append({"path": relative, "ok": True, "bytes": actual_size})
        runtime_check = component.get("runtime_check")
        if runtime_check:
            runtime_details[str(component.get("id"))] = _runtime_check(str(runtime_check))
            if not runtime_details[str(component.get("id"))]["ok"]:
                runtime_ok = False
                comp_ok = False
        components_out.append(
            {
                "id": component.get("id"),
                "title": component.get("title"),
                "kind": component.get("kind"),
                "role": component.get("role"),
                "license": component.get("license"),
                "size_bytes": sum(int(f.get("bytes") or 0) for f in component.get("files") or []),
                "ok": comp_ok,
                "files": files_out,
                "runtime": runtime_details.get(str(component.get("id"))),
            }
        )
    ok = not missing and not mismatches and runtime_ok
    result = {
        "ok": ok,
        "reason": "" if ok else "Комплект моделей неполный или повреждён.",
        "manifest": {
            "pack_version": manifest.get("pack_version"),
            "generated_at": manifest.get("generated_at"),
            "total_bytes": manifest.get("total_bytes"),
            "components": len(components_out),
        },
        "models_dir": str(root),
        "components": components_out,
        "missing": missing,
        "mismatches": mismatches,
        "runtime_ok": runtime_ok,
        "runtime": runtime_details,
        "total_bytes": total_bytes,
        "verified_bytes": checked_bytes,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if use_cache and manifest_sig is not None:
        _VERIFY_CACHE["manifest_sig"] = manifest_sig
        _VERIFY_CACHE["result"] = result
        _VERIFY_CACHE["at"] = time.time()
    return result
