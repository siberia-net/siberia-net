"""Local evidence chain: passport, immutable audit and Ed25519 report signatures."""

from __future__ import annotations

import base64
import json
import os
import threading
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from kardon.core import storage
from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")
KEYS = DATA / "keys"
PASSPORTS = DATA / "passports"
_LOCK = threading.Lock()


def _key_path() -> Path:
    KEYS.mkdir(parents=True, exist_ok=True)
    return KEYS / "ed25519-private.pem"


def private_key() -> Ed25519PrivateKey:
    path = _key_path()
    with _LOCK:
        if path.exists():
            return serialization.load_pem_private_key(path.read_bytes(), password=None)
        key = Ed25519PrivateKey.generate()
        path.write_bytes(
            key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        return key


def public_key_pem() -> str:
    return private_key().public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")


def sign_bytes(payload: bytes) -> bytes:
    return private_key().sign(payload)


def verify_bytes(payload: bytes, signature: bytes) -> bool:
    try:
        private_key().public_key().verify(signature, payload)
        return True
    except Exception:  # noqa: BLE001 - any failure means invalid signature
        return False


def verify_with_pem(payload: bytes, signature: bytes, pem: str) -> bool:
    try:
        public = serialization.load_pem_public_key(pem.encode("ascii"))
        public.verify(signature, payload)
        return True
    except Exception:  # noqa: BLE001
        return False


def passport(analysis_id: str) -> dict | None:
    item = storage.get(analysis_id)
    if item is None:
        return None
    data = item.to_dict()
    reviews = workspace.reviews(analysis_id)
    audit = workspace.audit_list(f"analysis:{analysis_id}", limit=200)
    quality = (data.get("components") or {}).get("quality") or {}
    body = {
        "schema": "kardon.passport/1",
        "analysis_id": analysis_id,
        "created_at": data.get("created_at"),
        "source_id": data.get("source_id"),
        "image_sha256": data.get("image_sha256"),
        "width": data.get("width"),
        "height": data.get("height"),
        "category": data.get("category"),
        "confidence": data.get("confidence"),
        "status": data.get("status"),
        "model": data.get("model"),
        "quality": quality,
        "vegetation": data.get("vegetation") or {},
        "detections": data.get("detections") or [],
        "reviews": reviews,
        "limitations": data.get("limitations") or [],
        "warnings": data.get("warnings") or [],
        "audit": audit,
        "audit_chain": workspace.audit_verify(),
    }
    PASSPORTS.mkdir(parents=True, exist_ok=True)
    target = PASSPORTS / f"{analysis_id}.json"
    target.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
    return body


def sign_report(report_id: str, report_dir: str | Path) -> dict:
    report_dir = Path(report_dir)
    target = report_dir / "kardon-report.pdf"
    if not target.exists():
        raise FileNotFoundError("PDF-отчёт не найден.")
    payload = target.read_bytes()
    signature = sign_bytes(payload)
    (report_dir / "kardon-report.sig").write_bytes(signature)
    (report_dir / "kardon-public-key.pem").write_text(public_key_pem(), encoding="utf-8")
    record = {
        "report_id": report_id,
        "pdf": target.name,
        "sha256": __import__("hashlib").sha256(payload).hexdigest(),
        "signature": base64.b64encode(signature).decode("ascii"),
        "public_key": public_key_pem(),
    }
    (report_dir / "kardon-signature.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    workspace.audit_append("sign", f"report:{report_id}", {"sha256": record["sha256"]})
    return record


def verify_report(report_id: str, report_dir: str | Path) -> dict:
    report_dir = Path(report_dir)
    target = report_dir / "kardon-report.pdf"
    signature_file = report_dir / "kardon-report.sig"
    if not target.exists() or not signature_file.exists():
        return {"ok": False, "reason": "Нет PDF или подписи."}
    payload = target.read_bytes()
    signature = signature_file.read_bytes()
    pem_file = report_dir / "kardon-public-key.pem"
    if pem_file.exists():
        ok = verify_with_pem(payload, signature, pem_file.read_text(encoding="utf-8"))
    else:
        ok = verify_bytes(payload, signature)
    return {
        "ok": ok,
        "report_id": report_id,
        "sha256": __import__("hashlib").sha256(payload).hexdigest(),
        "public_key": pem_file.read_text(encoding="utf-8") if pem_file.exists() else public_key_pem(),
    }
