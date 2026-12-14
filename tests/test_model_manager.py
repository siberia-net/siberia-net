from __future__ import annotations

import hashlib
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kardon.api import intelligence_api
from kardon.api.server import app
from kardon.core import model_manager

PAYLOAD = b"KARDON-MODEL-BYTES-" * 2048
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()


class _Handler(BaseHTTPRequestHandler):
    served: list[str] = []

    def log_message(self, *args) -> None:  # noqa: D401 - тишина в тестах
        return

    def do_GET(self) -> None:  # noqa: N802 - имя метода HTTP
        if self.path.startswith("/corrupt.onnx"):
            body = b"broken" * 100
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if not self.path.startswith("/tiny.onnx"):
            self.send_error(404)
            return
        range_header = self.headers.get("Range")
        start = 0
        if range_header and range_header.startswith("bytes="):
            start = int(range_header.split("=", 1)[1].split("-", 1)[0])
            type(self).served.append(range_header)
        chunk = PAYLOAD[start:]
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(chunk)))
        if start:
            self.send_header("Content-Range", f"bytes {start}-{len(PAYLOAD) - 1}/{len(PAYLOAD)}")
        self.end_headers()
        self.wfile.write(chunk)


@pytest.fixture()
def registry(tmp_path: Path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    entries = [
        {
            "model_id": "demo/tiny",
            "architecture": "tiny",
            "task": "binary_image_classification",
            "weights_file": "models/tiny.onnx",
            "weights_sha256": DIGEST,
            "weights_url": f"{base}/tiny.onnx",
            "size_bytes": len(PAYLOAD),
            "code_license": "MIT",
            "weights_license": "MIT",
        },
        {
            "model_id": "demo/corrupt",
            "architecture": "tiny",
            "task": "binary_image_classification",
            "weights_file": "models/corrupt.onnx",
            "weights_sha256": "0" * 64,
            "weights_url": f"{base}/corrupt.onnx",
            "size_bytes": len(PAYLOAD),
            "code_license": "MIT",
            "weights_license": "MIT",
        },
    ]
    (models_dir / "registry.json").write_text(json.dumps({"models": entries}), encoding="utf-8")
    yield models_dir
    server.shutdown()
    server.server_close()


def _wait(model_id: str, states=("done", "error", "cancelled"), timeout: float = 8.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = model_manager.job_status(model_id)
        if status["state"] in states:
            return status
        time.sleep(0.02)
    raise AssertionError(f"Загрузка не завершилась: {model_manager.job_status(model_id)}")


def test_download_resumes_part_and_verifies(registry: Path) -> None:
    target = registry / "tiny.onnx"
    part = registry / "tiny.onnx.part"
    part.write_bytes(PAYLOAD[:5000])
    _Handler.served.clear()
    started = model_manager.start_download(registry, "demo/tiny")
    assert started["state"] in {"queued", "downloading"}
    status = _wait("demo/tiny")
    assert status["state"] == "done", status
    assert status["percent"] == 100
    assert target.read_bytes() == PAYLOAD
    assert not part.exists()
    assert "bytes=5000-" in _Handler.served


def test_download_rejects_bad_hash(registry: Path) -> None:
    model_manager.start_download(registry, "demo/corrupt")
    status = _wait("demo/corrupt")
    assert status["state"] == "error"
    assert "SHA-256" in status["message"]
    assert not (registry / "corrupt.onnx").exists()
    assert not (registry / "corrupt.onnx.part").exists()


def test_target_cannot_escape_models_dir(registry: Path) -> None:
    entry = {"weights_file": "models/../../outside.onnx"}
    with pytest.raises(ValueError):
        model_manager._target(registry, entry)


def test_import_delete_catalog_and_kits(registry: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(intelligence_api, "MODELS", registry)
    client = TestClient(app)

    catalog = client.get("/api/models/catalog").json()
    assert catalog["system"]["disk_free_gb"] > 0
    assert catalog["kits"][0]["missing"] == ["demo/tiny", "demo/corrupt"]
    assert catalog["kits"][0]["total_mb"] > 0

    bad = client.post(
        "/api/models/import",
        data={"model_id": "demo/tiny"},
        files={"file": ("tiny.onnx", b"wrong-bytes", "application/octet-stream")},
    )
    assert bad.status_code == 400
    assert not (registry / "tiny.onnx").exists()

    good = client.post(
        "/api/models/import",
        data={"model_id": "demo/tiny"},
        files={"file": ("tiny.onnx", PAYLOAD, "application/octet-stream")},
    )
    assert good.status_code == 200, good.text
    assert good.json()["sha256"] == DIGEST
    assert (registry / "tiny.onnx").read_bytes() == PAYLOAD

    verified = client.post("/api/models/verify", json={"model_id": "demo/tiny"}).json()
    assert verified["ok"] is True
    catalog = client.get("/api/models/catalog").json()
    assert "demo/tiny" not in catalog["kits"][0]["missing"]
    assert catalog["kits"][0]["present"] == 1

    deleted = client.post("/api/models/delete", json={"model_id": "demo/tiny"})
    assert deleted.json() == {"ok": True}
    assert not (registry / "tiny.onnx").exists()
    again = client.post("/api/models/delete", json={"model_id": "demo/tiny"})
    assert again.status_code == 400
    assert client.post("/api/models/download", json={"model_id": "demo/missing"}).status_code == 404
    assert client.get("/api/models/download/demo/tiny").json()["model_id"] == "demo/tiny"


def test_first_run_setup_state(registry: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = tmp_path / "data"
    monkeypatch.setattr(intelligence_api, "MODELS", registry)
    monkeypatch.setattr(intelligence_api, "DATA", data_dir)
    client = TestClient(app)

    state = client.get("/api/setup/state").json()
    assert state["needs_setup"] is True
    assert state["missing"] == 2
    assert state["completed"] is False

    done = client.post("/api/setup/complete", json={"skipped": True}).json()
    assert done["skipped"] is True
    assert (data_dir / "setup.json").exists()
    state = client.get("/api/setup/state").json()
    assert state["needs_setup"] is False

    assert client.post("/api/setup/reset").json() == {"ok": True}
    assert client.get("/api/setup/state").json()["needs_setup"] is True
