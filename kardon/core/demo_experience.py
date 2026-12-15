"""KARDON Demo Experience: embedded demo pack and isolated demonstration profile.

The demo pack is an immutable, shipped directory (``demo_pack/``) with a
manifest of materials and scenarios.  When the user opens the demo section for
the first time, a separate KARDON worker process is started against the demo
profile directory (``<data_dir>/demo-experience/profile``) with its own data
folder and SQLite database.  All inference, economics, BioLab and OCR run in
that real worker through its normal HTTP API, so demo data can never mix with
real user fields, projects, reports or settings.

The main backend proxies requests to the demo worker under
``/api/demo/backend/...``.  Reset deletes the mutable demo profile and replays
the packaged materials from scratch; delete removes all demo data.
"""

from __future__ import annotations

import atexit
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
SETTINGS_KEY = "demo.experience.v1"
PACK_SCHEMA = "kardon.demo-pack/1"
STATE_SCHEMA = 1

_LOCK = threading.RLock()
_WORKER: subprocess.Popen | None = None
_WORKER_PORT: int | None = None
_WORKER_LOG = None
_THREAD: threading.Thread | None = None
_STATUS: dict[str, Any] = {
    "phase": "idle",
    "progress": 0,
    "message": "",
    "error": "",
}
_MANIFEST_CACHE: tuple[tuple[int, int], dict[str, Any]] | None = None


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _is_worker() -> bool:
    return os.environ.get("KARDON_DEMO_WORKER") == "1"


def main_data_dir() -> Path:
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def pack_root() -> Path:
    configured = os.environ.get("KARDON_DEMO_PACK")
    if configured:
        return Path(configured)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "demo_pack"
        if candidate.exists():
            return candidate
    return ROOT / "demo_pack"


def profile_root() -> Path:
    return main_data_dir() / "demo-experience"


def demo_data_dir() -> Path:
    return profile_root() / "profile"


def demo_results_db() -> Path:
    return demo_data_dir() / "results.db"


def _state_path() -> Path:
    return profile_root() / "state.json"


def _summary_path() -> Path:
    return profile_root() / "summary.json"


def _read_settings() -> dict[str, Any]:
    try:
        from kardon.core import workspace

        raw = workspace.get_setting(SETTINGS_KEY, "")
        if raw:
            data = json.loads(raw)
            if isinstance(data, dict):
                return {"visible": bool(data.get("visible", True))}
    except Exception:  # noqa: BLE001 - settings are best effort
        pass
    return {"visible": True}


def _write_settings(settings: dict[str, Any]) -> None:
    from kardon.core import workspace

    workspace.set_setting(
        SETTINGS_KEY,
        json.dumps({"visible": bool(settings.get("visible", True))}, ensure_ascii=False),
    )


def is_visible() -> bool:
    return bool(_read_settings().get("visible", True))


def set_visible(visible: bool) -> dict[str, Any]:
    _write_settings({"visible": bool(visible)})
    return status()


def manifest(verify: bool = False) -> dict[str, Any]:
    global _MANIFEST_CACHE
    path = pack_root() / "manifest.json"
    if not path.is_file():
        raise FileNotFoundError(f"Манифест демонстрационного пакета не найден: {path}")
    stat = path.stat()
    key = (stat.st_mtime_ns, stat.st_size)
    if _MANIFEST_CACHE and _MANIFEST_CACHE[0] == key and (not verify or _MANIFEST_CACHE[1].get("_verified")):
        data = _MANIFEST_CACHE[1]
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema") != PACK_SCHEMA:
            raise ValueError("Неподдерживаемая схема демонстрационного пакета")
        _MANIFEST_CACHE = (key, data)
    if verify:
        problems = verify_pack(data)
        if problems:
            raise ValueError("; ".join(problems[:3]))
        data["_verified"] = True
    return data


def pack_stats(verify: bool = False) -> dict[str, Any]:
    try:
        data = manifest(verify=False)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": str(exc), "version": "", "materials": 0, "bytes": 0}
    materials = data.get("materials") or []
    missing = [
        item.get("id")
        for item in materials
        if not (pack_root() / str(item.get("path") or "")).is_file()
    ]
    total = sum(int(item.get("bytes") or 0) for item in materials)
    ok = not missing
    reason = "Комплект демо-материалов проверен" if ok else f"Нет файлов: {', '.join(missing[:5])}"
    if verify and ok:
        problems = verify_pack(data)
        if problems:
            ok = False
            reason = "; ".join(problems[:3])
    return {
        "ok": ok,
        "reason": reason,
        "version": str(data.get("version") or ""),
        "title": str(data.get("title") or ""),
        "materials": len(materials),
        "bytes": total,
        "scenarios": len(data.get("scenarios") or []),
        "presentations": len(data.get("presentations") or []),
        "dir": str(pack_root()),
    }


def verify_pack(data: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    root = pack_root()
    for item in data.get("materials") or []:
        path = root / str(item.get("path") or "")
        if not path.is_file():
            problems.append(f"нет файла {item.get('id')}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != item.get("sha256"):
            problems.append(f"SHA-256 не совпал: {item.get('id')}")
    return problems


def material_path(material_id: str) -> tuple[Path, dict[str, Any]]:
    data = manifest()
    material = next((item for item in data.get("materials") or [] if item.get("id") == material_id), None)
    if material is None:
        raise KeyError("Материал демонстрации не найден.")
    path = (pack_root() / str(material.get("path") or "")).resolve()
    try:
        path.relative_to(pack_root().resolve())
    except ValueError as exc:
        raise KeyError("Некорректный путь материала.") from exc
    if not path.is_file():
        raise FileNotFoundError("Файл демонстрационного материала отсутствует.")
    return path, material


def _media_type(path: Path) -> str:
    suffix = path.suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".pdf": "application/pdf",
        ".json": "application/json",
        ".ply": "application/octet-stream",
    }.get(suffix, "application/octet-stream")


def material_file_info(material_id: str) -> tuple[Path, dict[str, Any], str]:
    path, material = material_path(material_id)
    return path, material, _media_type(path)


def _read_state() -> dict[str, Any]:
    path = _state_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _pack_version() -> str:
    try:
        return str(manifest().get("version") or "")
    except Exception:  # noqa: BLE001
        return ""


def prepared() -> bool:
    state = _read_state()
    if state.get("prepared") is not True:
        return False
    if state.get("pack_version") != _pack_version():
        return False
    if not demo_results_db().is_file():
        return False
    if not _summary_path().is_file():
        return False
    try:
        manifest()
    except Exception:  # noqa: BLE001
        return False
    return True


def _summary() -> dict[str, Any]:
    if not prepared():
        return {}
    try:
        data = json.loads(_summary_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _profile_size_bytes() -> int:
    root = profile_root()
    if not root.exists():
        return 0
    total = 0
    for path in root.rglob("*"):
        try:
            if path.is_file():
                total += path.stat().st_size
        except OSError:
            continue
    return total


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _worker_headers() -> dict[str, str]:
    token = os.environ.get("KARDON_LAN_TOKEN", "")
    return {"X-Kardon-Token": token} if token else {}


def _worker_alive() -> bool:
    if _WORKER is None or _WORKER.poll() is not None or _WORKER_PORT is None:
        return False
    try:
        response = httpx.get(
            f"http://127.0.0.1:{_WORKER_PORT}/api/health",
            headers=_worker_headers(),
            timeout=1.5,
        )
        return response.status_code == 200 and bool(response.json().get("ok"))
    except Exception:  # noqa: BLE001
        return False


def _worker_command(port: int) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"]
    return [sys.executable, "-m", "kardon.api", "--host", "127.0.0.1", "--port", str(port)]


def _pid_alive(pid: int) -> bool:
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x00100000 | 0x1000, False, int(pid))
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == 259
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def start_parent_watchdog() -> None:
    """In the demo worker, exit promptly if the main KARDON process disappears."""
    if not _is_worker():
        return
    raw = os.environ.get("KARDON_DEMO_PARENT_PID", "")
    if not raw.isdigit():
        return
    parent = int(raw)

    def watch() -> None:
        while True:
            time.sleep(2.5)
            if not _pid_alive(parent):
                os._exit(0)

    threading.Thread(target=watch, daemon=True, name="kardon-demo-watchdog").start()


def _start_worker_locked() -> int:
    global _WORKER, _WORKER_PORT, _WORKER_LOG
    if _is_worker():
        raise RuntimeError("Демонстрационный worker не может запускать вложенный worker.")
    if _worker_alive() and _WORKER_PORT is not None:
        return _WORKER_PORT
    _stop_worker_locked()
    profile_root().mkdir(parents=True, exist_ok=True)
    demo_data_dir().mkdir(parents=True, exist_ok=True)
    port = _free_port()
    env = os.environ.copy()
    env["KARDON_DEMO_WORKER"] = "1"
    env["KARDON_DEMO_PARENT_PID"] = str(os.getpid())
    env["KARDON_PORT"] = str(port)
    env["KARDON_DATA_DIR"] = str(demo_data_dir())
    env["KARDON_RESULTS_DB"] = str(demo_results_db())
    env["PYTHONIOENCODING"] = "utf-8"
    if not env.get("KARDON_MODELS_DIR") and (ROOT / "models").exists():
        env["KARDON_MODELS_DIR"] = str(ROOT / "models")
    if not env.get("KARDON_NATIVE_DIR") and (ROOT / "native").exists():
        env["KARDON_NATIVE_DIR"] = str(ROOT / "native")
    log_path = profile_root() / "worker.log"
    _WORKER_LOG = log_path.open("ab")
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        _WORKER = subprocess.Popen(  # noqa: S603 - fixed local command
            _worker_command(port),
            cwd=str(ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=_WORKER_LOG,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
    except Exception as exc:  # noqa: BLE001
        _WORKER = None
        _WORKER_LOG.close()
        _WORKER_LOG = None
        raise RuntimeError(f"Не удалось запустить демонстрационный worker: {exc}") from exc
    deadline = time.time() + 90
    last_error = ""
    while time.time() < deadline:
        if _WORKER.poll() is not None:
            tail = ""
            try:
                tail = log_path.read_text(encoding="utf-8", errors="replace")[-500:]
            except OSError:
                pass
            raise RuntimeError(f"Демонстрационный worker завершился при запуске: {tail}")
        try:
            response = httpx.get(
                f"http://127.0.0.1:{port}/api/health",
                headers=_worker_headers(),
                timeout=1.5,
            )
            if response.status_code == 200 and response.json().get("ok"):
                _WORKER_PORT = port
                return port
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
        time.sleep(0.25)
    _stop_worker_locked()
    raise RuntimeError(f"Демонстрационный worker не ответил за 90 с: {last_error}")


def _kill_tree(pid: int) -> None:
    """Terminate a worker and its child processes (Windows venv launchers spawn a child)."""
    if os.name == "nt":
        taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
        command = [str(taskkill) if taskkill.exists() else "taskkill", "/PID", str(pid), "/T", "/F"]
        try:
            subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=12,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
            return
        except Exception:  # noqa: BLE001
            pass
    try:
        os.kill(pid, 15)
    except OSError:
        pass


def _stop_worker_locked() -> None:
    global _WORKER, _WORKER_PORT, _WORKER_LOG
    if _WORKER is not None:
        pid = _WORKER.pid
        try:
            if _WORKER.poll() is None:
                _kill_tree(pid)
                try:
                    _WORKER.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    _WORKER.kill()
                    _WORKER.wait(timeout=5)
        except Exception:  # noqa: BLE001
            try:
                _WORKER.kill()
            except Exception:  # noqa: BLE001
                pass
    _WORKER = None
    _WORKER_PORT = None
    if _WORKER_LOG is not None:
        try:
            _WORKER_LOG.close()
        except OSError:
            pass
        _WORKER_LOG = None


def stop_worker() -> None:
    with _LOCK:
        _stop_worker_locked()


def ensure_worker() -> int:
    with _LOCK:
        return _start_worker_locked()


def worker_running() -> bool:
    return _worker_alive()


def _reset_profile_files() -> None:
    with _LOCK:
        _stop_worker_locked()
        root = profile_root()
        if root.exists():
            for attempt in range(8):
                try:
                    shutil.rmtree(root)
                    break
                except OSError:
                    if attempt == 7:
                        raise
                    time.sleep(0.35)
        profile_root().mkdir(parents=True, exist_ok=True)


def _set_status(phase: str, progress: int, message: str, error: str = "") -> None:
    with _LOCK:
        _STATUS.update({"phase": phase, "progress": progress, "message": message, "error": error})


def status() -> dict[str, Any]:
    with _LOCK:
        phase = str(_STATUS.get("phase") or "idle")
        progress = int(_STATUS.get("progress") or 0)
        message = str(_STATUS.get("message") or "")
        error = str(_STATUS.get("error") or "")
        thread_alive = _THREAD is not None and _THREAD.is_alive()
    is_prepared = prepared()
    if is_prepared and not thread_alive and phase not in ("preparing", "running"):
        phase = "ready"
        progress = 100
        message = "Демонстрации готовы"
        error = ""
    elif not thread_alive and phase in ("preparing", "running"):
        phase = "error" if error else "idle"
    summary = _summary() if is_prepared else {}
    settings = _read_settings()
    return {
        "visible": bool(settings.get("visible", True)),
        "prepared": is_prepared,
        "worker_running": worker_running(),
        "phase": phase,
        "progress": progress,
        "message": message,
        "error": error,
        "profile_exists": profile_root().exists(),
        "profile_bytes": _profile_size_bytes(),
        "pack": pack_stats(),
        "summary": summary,
        "version": _pack_version(),
    }


def _backend_client() -> httpx.Client:
    port = ensure_worker()
    return httpx.Client(
        base_url=f"http://127.0.0.1:{port}",
        headers=_worker_headers(),
        timeout=httpx.Timeout(240.0, connect=10.0),
    )


def _call(client: httpx.Client, method: str, path: str, **kwargs) -> Any:
    response = client.request(method, path, **kwargs)
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail") or response.text
        except Exception:  # noqa: BLE001
            detail = response.text
        raise RuntimeError(f"{method} {path} → HTTP {response.status_code}: {str(detail)[:300]}")
    if "application/json" in response.headers.get("content-type", ""):
        return response.json()
    return response.content


def _upload(client: httpx.Client, path: str, material_id: str, data: dict[str, str], *, field: str = "file") -> Any:
    file_path, _, media_type = material_file_info(material_id)
    files = {field: (file_path.name, file_path.read_bytes(), media_type)}
    return _call(client, "POST", path, data=data, files=files)


def _observation_ids_from_series(series: dict[str, Any]) -> list[str]:
    return [
        str(item.get("analysis_id"))
        for item in series.get("items") or []
        if item.get("analysis_id")
    ]


def _provision(client: httpx.Client, data: dict[str, Any]) -> dict[str, Any]:
    materials = {item["id"]: item for item in data.get("materials") or []}
    summary: dict[str, Any] = {
        "prepared_at": _now(),
        "pack_version": str(data.get("version") or ""),
        "profile": data.get("profile") or {},
    }
    _set_status("preparing", 3, "Создаём изолированный учебный профиль…")

    org = _call(
        client,
        "PUT",
        "/api/organization",
        json={
            "name": "Учебное хозяйство KARDON",
            "unit": "Учебные данные · демонстрационный профиль",
            "footer": "Учебные материалы KARDON; не данные хозяйства и не полевые испытания",
        },
    )
    summary["organization"] = {"name": org.get("name"), "unit": org.get("unit")}

    project = _call(
        client,
        "POST",
        "/api/projects",
        json={
            "name": "Учебное хозяйство KARDON — сезон 2026",
            "description": (
                "Учебный демонстрационный профиль KARDON. Съёмки, фото и документы — "
                "открытые учебные материалы и синтетические примеры, не данные клиента."
            ),
        },
    )
    project_id = str(project["id"])
    summary["project_id"] = project_id

    field_specs = [
        ("wheat", "Поле №1 · Северный клин", "Пшеница яровая (учебная)", 42.5, "Чернозём выщелоченный", "Учебные данные KARDON · не реальное хозяйство · динамика растительности по двум съёмкам."),
        ("potato", "Поле №2 · Южный склон", "Картофель (учебный)", 18.0, "Суглинок средний", "Учебные данные KARDON · не реальное хозяйство · диагностика листьев картофеля."),
        ("tomato", "Поле №3 · Огородный участок", "Томат (учебный)", 6.5, "Чернозём тучный", "Учебные данные KARDON · не реальное хозяйство · диагностика и проверка специалистом."),
        ("corn", "Поле №4 · Восточный массив", "Кукуруза (учебная)", 28.0, "Чернозём типичный", "Учебные данные KARDON · не реальное хозяйство · диагностика кукурузы."),
    ]
    fields: dict[str, dict[str, Any]] = {}
    for key, name, crop, area, soil, notes in field_specs:
        response = _call(
            client,
            "POST",
            "/api/agro/fields",
            json={
                "name": name,
                "crop": crop,
                "season": "2026",
                "area_ha": area,
                "soil": soil,
                "notes": notes,
                "project_id": project_id,
            },
        )
        fields[key] = response["field"]
    summary["fields"] = [
        {"key": key, "field_id": fields[key]["field_id"], "name": fields[key]["name"], "crop": fields[key]["crop"], "area_ha": fields[key]["area_ha"]}
        for key in ("wheat", "potato", "tomato", "corn")
    ]
    field_ids = {key: str(fields[key]["field_id"]) for key in fields}

    _call(client, "POST", "/api/agro/models/select", json={"model": "plantdoc-efficientnet-b0-clean"})
    _set_status("preparing", 10, "Выполняем реальную диагностику растений…")

    diagnosis_plan = [
        ("potato", "plant_field_potato_late_blight", "уч-1", "confirm"),
        ("potato", "plant_field_potato_late_wrong", "уч-2", "defer"),
        ("potato", "plant_field_low_quality_dark", "уч-3", "needs_survey"),
        ("tomato", "plant_field_tomato_early_blight", "уч-1", "confirm"),
        ("tomato", "plant_field_tomato_bacterial_wrong", "уч-2", "correct"),
        ("tomato", "plant_field_tomato_septoria_wrong", "уч-3", "defer"),
        ("tomato", "plant_field_low_quality_small", "уч-4", "needs_survey"),
        ("corn", "plant_field_corn_rust", "уч-1", "confirm"),
        ("corn", "plant_field_corn_gray_uncertain", "уч-2", "defer"),
    ]
    observation_ids: dict[str, str] = {}
    observations: list[dict[str, Any]] = []
    for field_key, material_id, sector, action in diagnosis_plan:
        mat = materials[material_id]
        response = _upload(
            client,
            "/api/agro/diagnose",
            material_id,
            {
                "field_id": field_ids[field_key],
                "sector_id": sector,
                "source": f"Учебный материал KARDON · {mat.get('source', '')}",
            },
        )
        obs_id = str(response["observation_id"])
        observation_ids[material_id] = obs_id
        diagnosis = response.get("diagnosis") or {}
        observations.append(
            {
                "material_id": material_id,
                "observation_id": obs_id,
                "field": field_key,
                "crop": diagnosis.get("crop"),
                "disease": diagnosis.get("disease"),
                "confidence": diagnosis.get("confidence"),
                "review_action": action,
            }
        )
        if action == "confirm":
            _call(
                client,
                "POST",
                f"/api/intelligence/queue/agro:{obs_id}/action",
                json={
                    "action": "confirm",
                    "reviewer": "Учебный агроном",
                    "note": "Учебное подтверждение в демонстрационном профиле; не полевое наблюдение.",
                },
            )
        elif action == "correct":
            _call(
                client,
                "POST",
                f"/api/intelligence/queue/agro:{obs_id}/action",
                json={
                    "action": "correct",
                    "crop": "Томат",
                    "disease": "бактериальная пятнистость",
                    "reviewer": "Учебный агроном",
                    "note": "Учебное исправление: модель ошиблась культурой; исходный прогноз сохранён в истории.",
                },
            )
        elif action in ("defer", "needs_survey"):
            _call(
                client,
                "POST",
                f"/api/intelligence/queue/agro:{obs_id}/action",
                json={
                    "action": action,
                    "reviewer": "Учебный агроном",
                    "note": "Учебное решение: требуется дополнительная проверка специалистом.",
                },
            )
    summary["observations"] = observations
    summary["observation_ids"] = observation_ids
    _set_status("preparing", 22, "Загружаем учебные съёмки и кадры…")

    series_ids: list[str] = []
    analysis_ids: list[str] = []
    series_specs = [
        ("vegetation", "Пшеница · 01.06.2026 · учебная съёмка", "2026-06-01", ["veg_wheat_armenia"]),
        ("vegetation", "Пшеница · 15.06.2026 · учебная съёмка", "2026-06-15", ["veg_wheat_tree"]),
        ("objects", "Учебные кадры: техника и улица", "2026-06-18", ["objects_combine_lexion", "objects_truck_ebisu", "objects_porlamar_street"]),
    ]
    object_analysis_ids: list[str] = []
    for mode, name, captured, mids in series_specs:
        series = _call(
            client,
            "POST",
            f"/api/projects/{project_id}/series",
            json={
                "name": name,
                "captured_at": captured,
                "mode": mode,
                "location": "Учебное хозяйство KARDON",
                "source": "Учебные материалы KARDON",
            },
        )
        series_id = str(series["id"])
        files = []
        for mid in mids:
            file_path, _, media_type = material_file_info(mid)
            files.append(("files", (file_path.name, file_path.read_bytes(), media_type)))
        response = _call(client, "POST", f"/api/series/{series_id}/batch", files=files)
        detail = _call(client, "GET", f"/api/series/{series_id}")
        ids = _observation_ids_from_series(detail or response.get("series") or {})
        series_ids.append(series_id)
        analysis_ids.extend(ids)
        if mode == "objects":
            object_analysis_ids.extend(ids)
    summary["series_ids"] = series_ids
    summary["analysis_ids"] = analysis_ids
    summary["object_analysis_ids"] = object_analysis_ids
    _set_status("preparing", 34, "Добавляем локальные спутниковые снимки и 3D…")

    imagery: list[dict[str, Any]] = []
    for mid in ("sat_kansas_crops", "sat_taiwan_mosaic", "sat_saudi_fields", "sat_crop_rotation"):
        mat = materials[mid]
        file_path, _, media_type = material_file_info(mid)
        source = f"{mat.get('source')} · {mat.get('author')} · {mat.get('license')} · {mat.get('source_datetime') or ''}".strip(" ·")
        record = _call(
            client,
            "POST",
            "/api/imagery",
            data={"project_id": project_id, "name": mat["title"], "source": source},
            files={"file": (file_path.name, file_path.read_bytes(), media_type)},
        )
        imagery.append({"id": record.get("id"), "material_id": mid, "name": record.get("name"), "source": record.get("source")})
    summary["imagery"] = imagery

    terrain_mat = materials["terrain_surface"]
    terrain_path, _, _ = material_file_info("terrain_surface")
    terrain_record = _call(
        client,
        "POST",
        "/api/terrain/models",
        data={"name": terrain_mat["title"], "source": terrain_mat["source"]},
        files={"file": (terrain_path.name, terrain_path.read_bytes(), "application/octet-stream")},
    )
    summary["terrain"] = {
        "id": terrain_record.get("id"),
        "name": terrain_record.get("name"),
        "format": terrain_record.get("format"),
        "points": terrain_record.get("points"),
        "bytes": terrain_record.get("size"),
    }
    _set_status("preparing", 44, "Запускаем учебный эксперимент BioLab…")

    study = _call(
        client,
        "POST",
        "/api/biolab/studies",
        json={
            "name": "Учебный BioLab: рост пшеницы и редиса (GroMo25)",
            "crop": "Пшеница и редис (учебный эксперимент)",
            "hypothesis": (
                "Сравнить видимую площадь листьев и морфометрию двух культур по повторным "
                "измерениям. Учебное наблюдение; не доказательство эффективности препарата."
            ),
            "notes": (
                "Открытые фотографии GroMo25 (CC BY 4.0), 3 независимых растения на группу, "
                "дни 1/10/20. Фон отделён цветовой маской для морфометрии; даты условные."
            ),
            "conditions": (
                "Контролируемая камера, уровень L1, угол 0°, белый фон после подготовки; "
                "калибровка px/см не задана — площади в px². Учебный калибровочный лист прилагается."
            ),
            "design": {
                "replicate_scheme": "2 группы × 3 независимых растения × 3 даты (всего 18 наблюдений)",
                "lighting": "Контролируемое освещение оригинального датасета GroMo25",
                "camera": "Фиксированная камера, уровень L1, угол 0°",
                "calibration_method": "Физическая калибровка не задана; см. учебный лист 10 см = 400 px",
            },
        },
    )
    study_id = str(study["study"]["id"])
    groups: dict[str, str] = {}
    for group_key, name, treatment in (
        ("wheat", "Пшеница (3 растения)", "Открытый набор GroMo25, учебная группа сравнения"),
        ("radish", "Редис (3 растения)", "Открытый набор GroMo25, вторая учебная группа"),
    ):
        response = _call(
            client,
            "POST",
            f"/api/biolab/studies/{study_id}/groups",
            json={"name": name, "treatment": treatment},
        )
        groups[group_key] = str(response["group"]["id"])
    dates = {1: "2026-05-01", 10: "2026-05-10", 20: "2026-05-20"}
    biolab_observations = 0
    for species in ("wheat", "radish"):
        for plant in (1, 2, 3):
            for day in (1, 10, 20):
                mid = f"biolab_{species}_p{plant}_d{day}"
                _upload(
                    client,
                    f"/api/biolab/studies/{study_id}/observations",
                    mid,
                    {
                        "group_id": groups[species],
                        "plant_label": f"{'Пшеница' if species == 'wheat' else 'Редис'}-{plant}",
                        "captured_at": dates[day],
                        "day_index": str(day),
                        "calibration_px_per_cm": "",
                    },
                )
                biolab_observations += 1
    summary["biolab"] = {"study_id": study_id, "observations": biolab_observations, "groups": groups}
    _set_status("preparing", 58, "Настраиваем экономику, технику и план работ…")

    global_values = {
        "labor_rate_rub_h": 650.0,
        "field_hours_per_survey": 1.8,
        "travel_hours_per_survey": 1.2,
        "travel_cost_rub_per_survey": 900.0,
        "manual_processing_hours_per_survey": 2.4,
        "kardon_processing_hours_per_survey": 0.35,
        "kardon_cost_rub_per_field": 2500.0,
        "market_price_rub_t": 15000.0,
        "expected_yield_t_ha": 4.0,
        "loss_pct_conservative": 1.0,
        "loss_pct_base": 3.0,
        "loss_pct_optimistic": 6.0,
        "response_effectiveness_pct": 55.0,
    }
    _call(client, "POST", "/api/intelligence/economics/assumptions", json={"values": global_values})
    field_assumptions = {
        "wheat": {"planned_cost_rub": 48000, "market_price_rub_t": 16000, "expected_yield_t_ha": 4.2, "loss_pct_base": 3.0},
        "potato": {"planned_cost_rub": 32000, "market_price_rub_t": 25000, "expected_yield_t_ha": 22.0, "loss_pct_base": 4.0},
        "tomato": {"planned_cost_rub": 18000, "market_price_rub_t": 45000, "expected_yield_t_ha": 35.0, "loss_pct_base": 5.0},
        "corn": {"planned_cost_rub": 24000, "market_price_rub_t": 14000, "expected_yield_t_ha": 6.5, "loss_pct_base": 3.5},
    }
    for key, values in field_assumptions.items():
        _call(
            client,
            "POST",
            f"/api/intelligence/economics/{field_ids[key]}/assumptions",
            json={"values": values},
        )

    equipment_ids: list[str] = []
    equipment_specs = [
        ("Опрыскатель учебный №1", "Опрыскиватель", "EDU-001", 2024, 120, "2026-12-01", "Учебная единица техники; не реальный парк."),
        ("Трактор учебный №2", "Трактор", "EDU-002", 2022, 340, "2027-03-15", "Учебная единица техники; не реальный парк."),
    ]
    for name, kind, serial, year, hours, next_service, notes in equipment_specs:
        response = _call(
            client,
            "POST",
            "/api/agro/equipment",
            json={
                "name": name,
                "kind": kind,
                "serial": serial,
                "year": year,
                "hours": hours,
                "status": "OK",
                "next_service": next_service,
                "notes": notes,
            },
        )
        eq_id = str(response["equipment"]["equipment_id"])
        equipment_ids.append(eq_id)
        _call(
            client,
            "POST",
            f"/api/agro/equipment/{eq_id}/service",
            json={
                "kind": "maintenance",
                "description": "Учебное плановое ТО для демонстрации экономики",
                "hours": 4,
                "cost": 12000 if eq_id == equipment_ids[0] else 18500,
                "performed_at": "2026-06-10",
            },
        )
    summary["equipment_ids"] = equipment_ids

    plan_response = _call(client, "POST", "/api/agro/plan", json={"budget_l": 180.0, "wind_ms": 3.0, "seed": 7})
    plan_id = str(plan_response["plan"]["plan_id"])
    _call(client, "POST", f"/api/agro/plans/{plan_id}/approve", json={"operator": "Учебный агроном"})
    summary["plan_id"] = plan_id

    task_specs = [
        ("Проверить очаг пожелтения на Северном клине", "Полевой осмотр по результатам учебной съёмки; учебная задача.", "survey", field_ids["wheat"], 1, "done"),
        ("Уточнить диагноз картофеля по фото", "Сложный случай: модель ошиблась культурой и дала низкую уверенность. Нужна проверка специалистом.", "review", field_ids["potato"], 1, "open"),
        ("Контрольная съёмка томатов через 10 дней", "Повторная съёмка очага бактериальной пятнистости; учебная задача.", "survey", field_ids["tomato"], 2, "open"),
        ("Осмотр кукурузы после дождя", "Проверить распространение ржавчины на южном участке; учебная задача.", "treatment", field_ids["corn"], 2, "open"),
    ]
    task_ids: list[str] = []
    for title, description, kind, field_id, priority, status in task_specs:
        response = _call(
            client,
            "POST",
            "/api/tasks",
            json={
                "title": title,
                "description": description,
                "kind": kind,
                "field_id": field_id,
                "project_id": project_id,
                "priority": priority,
                "source_kind": "demo",
                "source_id": "educational",
            },
        )
        task_id = str(response["task"]["id"])
        task_ids.append(task_id)
        if status == "done":
            _call(
                client,
                "PATCH",
                f"/api/tasks/{task_id}",
                json={"status": "done", "description": description + " (учебная задача выполнена)"},
            )
    summary["task_ids"] = task_ids
    _set_status("preparing", 68, "Распознаём учебные документы (OCR)…")

    doc_ids: list[dict[str, Any]] = []
    for mid in (
        "doc_akt_pdf", "doc_otchet_pdf", "doc_pasport_pdf", "doc_zhurnal_pdf",
        "doc_lab_pdf", "doc_rashody_pdf", "doc_scan_akt_jpg", "doc_scan_zhurnal_jpg",
    ):
        mat = materials[mid]
        file_path, _, media_type = material_file_info(mid)
        document = _call(
            client,
            "POST",
            "/api/documents",
            data={"title": mat["title"], "ocr": "true", "limit": "2"},
            files={"file": (file_path.name, file_path.read_bytes(), media_type)},
        )
        doc_ids.append(
            {
                "id": document.get("id"),
                "title": document.get("title"),
                "material_id": mid,
                "text_chars": len(document.get("text") or ""),
                "engine": document.get("engine"),
            }
        )
    summary["documents"] = doc_ids
    _set_status("preparing", 86, "Формируем учебный отчёт и сводку…")

    report_id = None
    if object_analysis_ids:
        try:
            report = _call(
                client,
                "POST",
                "/api/reports",
                json={
                    "analysis_ids": object_analysis_ids,
                    "title": "Учебный отчёт по съёмке: техника и улица",
                    "project_id": project_id,
                    "note": "Учебный отчёт демонстрационного профиля KARDON; сформирован реальным движком.",
                },
            )
            report_id = report.get("report_id")
        except Exception as exc:  # noqa: BLE001
            summary["report_error"] = str(exc)[:240]
    summary["report_id"] = report_id
    summary["counts"] = {
        "fields": len(fields),
        "observations": len(observations),
        "series": len(series_ids),
        "analysis": len(analysis_ids),
        "imagery": len(imagery),
        "terrain": 1,
        "biolab_observations": biolab_observations,
        "documents": len(doc_ids),
        "tasks": len(task_ids),
        "equipment": len(equipment_ids),
    }
    return summary


def _provision_thread() -> None:
    global _THREAD
    try:
        data = manifest(verify=True)
        client = _backend_client()
        try:
            summary = _provision(client, data)
        finally:
            client.close()
        profile_root().mkdir(parents=True, exist_ok=True)
        _summary_path().write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        state = {
            "schema": STATE_SCHEMA,
            "prepared": True,
            "prepared_at": summary.get("prepared_at") or _now(),
            "pack_version": str(data.get("version") or ""),
            "pack_schema": data.get("schema"),
            "summary_file": "summary.json",
        }
        _state_path().write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        _set_status("ready", 100, "Демонстрации готовы")
    except Exception as exc:  # noqa: BLE001
        _set_status("error", 0, "Подготовка демонстраций не завершена", str(exc)[:500])
    finally:
        with _LOCK:
            _THREAD = None


def prepare(wait: bool = False) -> dict[str, Any]:
    global _THREAD
    if _is_worker():
        raise RuntimeError("Операция доступна только в основном процессе KARDON.")
    with _LOCK:
        if prepared():
            try:
                _start_worker_locked()
            except Exception as exc:  # noqa: BLE001
                _STATUS.update({"phase": "error", "progress": 0, "message": "Не удалось запустить демо-профиль", "error": str(exc)[:500]})
            return status()
        if _THREAD is not None and _THREAD.is_alive():
            thread = _THREAD
        else:
            _STATUS.update({"phase": "preparing", "progress": 1, "message": "Подготовка демонстраций…", "error": ""})
            _reset_profile_files()
            _THREAD = threading.Thread(target=_provision_thread, name="kardon-demo-provision", daemon=True)
            _THREAD.start()
            thread = _THREAD
    if wait:
        thread.join(timeout=300)
    return status()


def reset(wait: bool = False) -> dict[str, Any]:
    global _THREAD
    if _is_worker():
        raise RuntimeError("Операция доступна только в основном процессе KARDON.")
    with _LOCK:
        if _THREAD is not None and _THREAD.is_alive():
            thread = _THREAD
        else:
            _STATUS.update({"phase": "preparing", "progress": 1, "message": "Сброс и повторная подготовка демонстраций…", "error": ""})
            _reset_profile_files()
            _THREAD = threading.Thread(target=_provision_thread, name="kardon-demo-provision", daemon=True)
            _THREAD.start()
            thread = _THREAD
    if wait:
        thread.join(timeout=300)
    return status()


def delete() -> dict[str, Any]:
    global _THREAD
    if _is_worker():
        raise RuntimeError("Операция доступна только в основном процессе KARDON.")
    with _LOCK:
        if _THREAD is not None and _THREAD.is_alive():
            _THREAD.join(timeout=0.2)
        _stop_worker_locked()
        root = profile_root()
        if root.exists():
            for attempt in range(8):
                try:
                    shutil.rmtree(root)
                    break
                except OSError:
                    if attempt == 7:
                        raise
                    time.sleep(0.35)
        _STATUS.update({"phase": "idle", "progress": 0, "message": "Демонстрационные данные удалены", "error": ""})
    return status()


def backend_request(
    method: str,
    path: str,
    *,
    query: str = "",
    headers: dict[str, str] | None = None,
    content: bytes = b"",
) -> tuple[int, bytes, dict[str, str]]:
    """Forward one request to the isolated demo worker and rewrite URL fields."""
    if _is_worker():
        raise RuntimeError("Вложенный прокси демо-профиля недоступен.")
    port = ensure_worker()
    url = f"http://127.0.0.1:{port}/{path.lstrip('/')}"
    if query:
        url = f"{url}?{query}"
    forward = {
        key: value
        for key, value in (headers or {}).items()
        if key.lower() in ("content-type", "accept", "x-kardon-token")
    }
    forward.update(_worker_headers())
    with httpx.Client(timeout=httpx.Timeout(300.0, connect=10.0)) as client:
        response = client.request(method, url, headers=forward, content=content or None)
    content_type = response.headers.get("content-type", "application/octet-stream")
    output_headers: dict[str, str] = {}
    for key in ("content-disposition", "cache-control", "x-point-count", "x-kardon-export-files", "x-kardon-export-bytes"):
        value = response.headers.get(key)
        if value:
            output_headers[key] = value
    if "application/json" in content_type:
        try:
            payload = response.json()
            payload = _rewrite_urls(payload)
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            output_headers["content-type"] = "application/json; charset=utf-8"
            return response.status_code, body, output_headers
        except Exception:  # noqa: BLE001
            pass
    output_headers["content-type"] = content_type
    return response.status_code, response.content, output_headers


def _rewrite_urls(value: Any) -> Any:
    if isinstance(value, str):
        if value.startswith("/api/") and not value.startswith("/api/demo/"):
            return "/api/demo/backend" + value
        return value
    if isinstance(value, list):
        return [_rewrite_urls(item) for item in value]
    if isinstance(value, dict):
        return {key: _rewrite_urls(item) for key, item in value.items()}
    return value


def catalog() -> dict[str, Any]:
    data = dict(manifest())
    data.pop("_verified", None)
    pack = pack_stats()
    materials = []
    for item in data.get("materials") or []:
        entry = dict(item)
        entry["url"] = f"/api/demo/materials/{entry['id']}"
        materials.append(entry)
    data["materials"] = materials
    data["pack"] = pack
    data["status"] = status()
    return data


atexit.register(stop_worker)
