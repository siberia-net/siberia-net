from __future__ import annotations

from pathlib import Path

from kardon.core import imaging
from kardon.core import evidence
from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[1]


def test_imaging_quality_and_hash():
    sample = ROOT / "static" / "media" / "objects-street.webp"
    data = imaging.inspect(sample)
    assert len(data["sha256"]) == 64
    assert len(data["phash"]) == 16
    assert data["width"] > 0 and data["height"] > 0
    assert 0 <= data["quality"]["score"] <= 1
    assert data["quality"]["status"] in {"ok", "soft", "dark", "bright", "flat"}


def test_jobs_and_workspace_metrics(tmp_path):
    db = tmp_path / "results.db"
    project = workspace.create_project("Тест", "", db_path=db)
    series = workspace.create_series(project["id"], "Серия", "", "objects", "Место", "SD", db_path=db)
    job = workspace.create_job(series["id"], "objects", "folder", 1, db_path=db)
    item = workspace.add_pending(
        series["id"], "a.jpg", str(tmp_path / "a.jpg"), "a" * 64,
        job_id=job["id"], meta={"lat": 10.0, "lon": 20.0, "quality": {"score": 0.8}}, db_path=db,
    )
    workspace.set_job_control(job["id"], "run", db_path=db)
    claimed = workspace.claim_next(job["id"], db_path=db)
    assert claimed and claimed["id"] == item["id"]
    workspace.mark_ready(item["id"], "SBN-TEST", db_path=db)
    counts = workspace.job_counts(job["id"], db_path=db)
    assert counts["ready"] == 1 and counts["waiting"] == 0
    detail = workspace.get_series(series["id"], db_path=db)
    assert detail["items"][0]["lat"] == 10.0
    assert detail["items"][0]["status"] == "ready"


def test_audit_chain(tmp_path):
    db = tmp_path / "audit.db"
    workspace.audit_append("one", "x", {"a": 1}, db_path=db)
    workspace.audit_append("two", "x", {"a": 2}, db_path=db)
    result = workspace.audit_verify(db_path=db)
    assert result["ok"] is True
    assert result["entries"] == 2


def test_ed25519_signature(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, "KEYS", tmp_path / "keys")
    monkeypatch.setattr(evidence, "PASSPORTS", tmp_path / "passports")
    signature = evidence.sign_bytes(b"kardon")
    assert evidence.verify_bytes(b"kardon", signature)
    assert not evidence.verify_bytes(b"changed", signature)
