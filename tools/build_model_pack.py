"""Build, stage and verify the self-contained KARDON 2.0 model pack.

Examples:
    python tools/build_model_pack.py --manifest
    python tools/build_model_pack.py --stage desktop/build/models-pack
    python tools/build_model_pack.py --verify desktop/src-tauri/resources/kardon-server/_internal/models
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.core import model_pack  # noqa: E402


def _write_manifest(models_dir: Path) -> dict:
    manifest = model_pack.build_manifest(models_dir)
    target = models_dir / model_pack.MANIFEST_NAME
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"manifest: {len(manifest['components'])} components, "
        f"{manifest['total_bytes'] / (1024 * 1024):.1f} MB -> {target}"
    )
    return manifest


def _stage(models_dir: Path, stage_dir: Path) -> None:
    manifest = _write_manifest(models_dir)
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)
    registry = models_dir / "registry.json"
    if registry.is_file():
        shutil.copy2(registry, stage_dir / "registry.json")
    shutil.copy2(models_dir / model_pack.MANIFEST_NAME, stage_dir / model_pack.MANIFEST_NAME)
    copied = 0
    total = 0
    for component in manifest["components"]:
        for item in component.get("files") or []:
            relative = item["path"]
            source = models_dir / relative
            target = stage_dir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            copied += 1
            total += target.stat().st_size
        if component.get("runtime_check") == "rapidocr":
            print("runtime: rapidocr models are bundled inside the Python package")
    result = model_pack.verify_pack(stage_dir, verify_hashes=True, use_cache=False)
    if not result["ok"]:
        raise SystemExit(f"Staged model pack failed verification: {result['reason']} {result['missing']} {result['mismatches']}")
    print(f"staged: {copied} files, {total / (1024 * 1024):.1f} MB -> {stage_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(description="KARDON model pack manifest/staging/verify")
    parser.add_argument("--models", default=str(ROOT / "models"), help="models directory")
    parser.add_argument("--manifest", action="store_true", help="write release-manifest.json")
    parser.add_argument("--stage", default="", help="stage runtime model pack directory")
    parser.add_argument("--verify", default="", help="verify a models directory (or sidecar root)")
    args = parser.parse_args()
    models_dir = Path(args.models)
    if args.stage:
        _stage(models_dir, Path(args.stage))
        return 0
    if args.verify:
        target = Path(args.verify)
        if (target / "_internal" / "models").is_dir():
            target = target / "_internal" / "models"
        elif (target / "release-manifest.json").is_file():
            pass
        elif (target / "models" / "release-manifest.json").is_file():
            target = target / "models"
        result = model_pack.verify_pack(target, verify_hashes=True, use_cache=False)
        print(
            f"verify ok={result['ok']} components={len(result['components'])} "
            f"verified={result['verified_bytes'] / (1024 * 1024):.1f} MB missing={len(result['missing'])} "
            f"mismatches={len(result['mismatches'])}"
        )
        for problem in result["missing"] + result["mismatches"]:
            print("  problem:", problem)
        return 0 if result["ok"] else 1
    if args.manifest:
        _write_manifest(models_dir)
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
