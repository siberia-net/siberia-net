from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from kardon.api.server import app

client = TestClient(app)


def _las_bytes(tmp_path: Path) -> bytes:
    laspy = pytest.importorskip("laspy")
    pytest.importorskip("lazrs")
    path = tmp_path / "field.las"
    header = laspy.LasHeader(point_format=1, version="1.2")
    header.scales = np.array([0.01, 0.01, 0.01])
    header.offsets = np.array([0.0, 0.0, 0.0])
    las = laspy.LasData(header)
    las.x = np.array([10.0, 12.0, 14.0, 16.0])
    las.y = np.array([20.0, 22.0, 24.0, 26.0])
    las.z = np.array([1.0, 1.5, 2.0, 2.5])
    las.intensity = np.array([100, 400, 900, 1600], dtype=np.uint16)
    las.write(str(path))
    return path.read_bytes()


def _ply_bytes() -> bytes:
    return (
        b"ply\nformat ascii 1.0\nelement vertex 3\n"
        b"property float x\nproperty float y\nproperty float z\nend_header\n"
        b"0 0 0\n1 0 0.5\n0 1 1\n"
    )


def _glb_bytes() -> bytes:
    payload = b'{"asset":{"version":"2.0"},"scenes":[{"nodes":[]}],"scene":0}'
    while len(payload) % 4:
        payload += b" "
    total = 12 + 8 + len(payload)
    return b"glTF" + struct.pack("<II", 2, total) + struct.pack("<II", len(payload), 0x4E4F534A) + payload


def test_upload_las_preview_and_delete(tmp_path: Path) -> None:
    data = _las_bytes(tmp_path)
    response = client.post(
        "/api/terrain/models",
        files={"file": ("field.las", data, "application/octet-stream")},
        data={"name": "Склон", "source": "тест"},
    )
    assert response.status_code == 200, response.text
    record = response.json()
    assert record["format"] == "las"
    assert record["kind"] == "lidar"
    assert record["points"] == 4
    assert record["bbox"]["min"] == [10.0, 20.0, 1.0]
    assert record["is_demo"] is False
    model_id = record["id"]

    listed = client.get("/api/terrain/models").json()
    assert any(item["id"] == model_id for item in listed["items"])

    preview = client.get(f"/api/terrain/models/{model_id}/preview")
    assert preview.status_code == 200
    points = np.frombuffer(preview.content, dtype="<f4").reshape(-1, 4)
    assert points.shape == (4, 4)
    assert points[0, :3].tolist() == [0.0, 0.0, 0.0]
    assert float(points[:, 3].max()) == pytest.approx(1.0)

    source = client.get(f"/api/terrain/models/{model_id}/file")
    assert source.status_code == 200
    assert source.content == data

    deleted = client.delete(f"/api/terrain/models/{model_id}")
    assert deleted.json() == {"ok": True}
    assert client.get(f"/api/terrain/models/{model_id}/file").status_code == 404


def test_upload_laz_and_ply_and_glb(tmp_path: Path) -> None:
    laspy = pytest.importorskip("laspy")
    pytest.importorskip("lazrs")
    header = laspy.LasHeader(point_format=1, version="1.2")
    header.scales = np.array([0.01, 0.01, 0.01])
    las_path = tmp_path / "field.laz"
    las = laspy.LasData(header)
    las.x = np.array([1.0, 2.0, 3.0])
    las.y = np.array([1.0, 2.0, 3.0])
    las.z = np.array([0.0, 1.0, 2.0])
    las.intensity = np.array([5, 10, 15], dtype=np.uint16)
    las.write(str(las_path))
    lazy = client.post("/api/terrain/models", files={"file": ("field.laz", las_path.read_bytes(), "application/octet-stream")})
    assert lazy.status_code == 200, lazy.text
    lazy_id = lazy.json()["id"]
    preview = client.get(f"/api/terrain/models/{lazy_id}/preview")
    assert preview.status_code == 200
    assert np.frombuffer(preview.content, dtype="<f4").reshape(-1, 4).shape == (3, 4)
    client.delete(f"/api/terrain/models/{lazy_id}")

    ply = client.post("/api/terrain/models", files={"file": ("scan.ply", _ply_bytes(), "application/octet-stream")})
    assert ply.status_code == 200, ply.text
    assert ply.json()["points"] == 3
    assert ply.json()["format"] == "ply"
    client.delete(f"/api/terrain/models/{ply.json()['id']}")

    glb = client.post("/api/terrain/models", files={"file": ("crop.glb", _glb_bytes(), "application/octet-stream")})
    assert glb.status_code == 200, glb.text
    assert glb.json()["kind"] == "model"
    client.delete(f"/api/terrain/models/{glb.json()['id']}")


def test_rejects_unknown_and_broken_files() -> None:
    bad_ext = client.post("/api/terrain/models", files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert bad_ext.status_code == 400
    broken = client.post("/api/terrain/models", files={"file": ("broken.las", b"not-a-las", "application/octet-stream")})
    assert broken.status_code == 400
    broken_glb = client.post("/api/terrain/models", files={"file": ("broken.glb", b"nope", "application/octet-stream")})
    assert broken_glb.status_code == 400
    assert client.get("/api/terrain/models/trn_0000000000/file").status_code == 404
    assert client.delete("/api/terrain/models/../etc").status_code in {404, 405}
