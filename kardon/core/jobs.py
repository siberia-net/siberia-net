"""Background import/analysis queue with pause, cancel and crash recovery."""

from __future__ import annotations

import logging
import os
import shutil
import threading
import time
import uuid
from pathlib import Path

from kardon.core import imaging
from kardon.core import workspace
from kardon.lab.objects import ObjectsModelUnavailable, analyze_objects
from kardon.vision.pipeline import analyze_image

LOGGER = logging.getLogger("kardon.jobs")
_LOCK = threading.Lock()
ROOT = Path(__file__).resolve().parents[2]
UPLOADS = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data") / "uploads"


class ImportQueue:
    def __init__(self) -> None:
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._wake = threading.Event()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        try:
            workspace.recover_jobs()
        except Exception:  # noqa: BLE001
            LOGGER.exception("queue recovery failed")
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="kardon-import", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            worked = False
            try:
                for job in workspace.list_jobs():
                    if job["status"] not in ("running",):
                        continue
                    if job["control"] != "run":
                        continue
                    item = workspace.claim_next(job["id"])
                    if item is None:
                        workspace.finish_job(job["id"])
                        continue
                    worked = True
                    self._process(job, item)
                    workspace.finish_job(job["id"])
            except Exception:  # noqa: BLE001
                LOGGER.exception("import queue tick failed")
                time.sleep(1.0)
            if not worked:
                self._wake.wait(0.45)
                self._wake.clear()
        self._thread = None

    def _process(self, job: dict, item: dict) -> None:
        path = Path(item["source_path"])
        try:
            if job["mode"] == "objects":
                analysis = analyze_objects(path, source_id=item["source_name"], persist=True)
            elif job["mode"] == "vegetation":
                analysis = analyze_image(
                    path,
                    source_id=item["source_name"],
                    persist=True,
                    vegetation_only=True,
                    use_fire_smoke=False,
                    use_fire_detector=False,
                )
            else:
                analysis = analyze_image(path, source_id=item["source_name"], persist=True)
            workspace.mark_ready(item["id"], analysis.analysis_id)
        except ObjectsModelUnavailable:
            try:
                analysis = analyze_image(path, source_id=item["source_name"], persist=True)
                workspace.mark_ready(item["id"], analysis.analysis_id)
                workspace.append_job_message(job["id"], "Детектор объектов недоступен: выполнен анализ огня/дыма.")
            except Exception as exc:  # noqa: BLE001
                workspace.mark_error(item["id"], f"{type(exc).__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001
            workspace.mark_error(item["id"], f"{type(exc).__name__}: {exc}")


QUEUE = ImportQueue()


def enqueue_paths(series_id: str, paths: list[str], mode: str = "objects", source: str = "folder") -> dict:
    job = workspace.create_job(series_id, mode, source, len(paths))
    accepted = 0
    for raw in paths:
        path = Path(raw)
        try:
            meta = imaging.inspect(path)
        except Exception:  # noqa: BLE001
            meta = {"sha256": imaging.sha256_file(path), "quality": {}, "meta": {}}
        digest = meta.get("sha256", "")
        target = UPLOADS / f"{digest[:16] or uuid.uuid4().hex[:16]}-{uuid.uuid4().hex[:8]}{path.suffix.lower()}"
        try:
            UPLOADS.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        except OSError:
            continue
        entry = workspace.add_pending(
            series_id,
            path.name,
            str(target),
            image_sha256=digest,
            job_id=job["id"],
            meta=meta,
        )
        if entry.get("job_id") == job["id"] and entry.get("status") == "pending":
            accepted += 1
        else:
            target.unlink(missing_ok=True)
    counts = workspace.job_counts(job["id"])
    workspace.set_job_message(job["id"], f"Принято {accepted} из {len(paths)}")
    workspace.set_job_control(job["id"], "run")
    QUEUE.start()
    QUEUE.wake()
    return {"job": workspace.get_job(job["id"]), "accepted": accepted, **counts}


def enqueue_items(series_id: str, item_ids: list[str], mode: str = "objects", source: str = "upload") -> dict:
    job = workspace.create_job(series_id, mode, source, len(item_ids))
    accepted = workspace.assign_items_job(item_ids, job["id"])
    workspace.set_job_message(job["id"], f"Принято {accepted} файлов")
    workspace.set_job_control(job["id"], "run")
    QUEUE.start()
    QUEUE.wake()
    return {"job": workspace.get_job(job["id"]), "accepted": accepted, **workspace.job_counts(job["id"])}


def process_sync(series_id: str, item_ids: list[str], mode: str = "objects", source: str = "upload") -> dict:
    """Legacy/test path: process the uploaded batch before returning."""
    job = workspace.create_job(series_id, mode, source, len(item_ids))
    accepted = workspace.assign_items_job(item_ids, job["id"])
    workspace.set_job_message(job["id"], f"Принято {accepted} файлов")
    # Keep the job in "preparing" so the background worker does not race this loop.
    while True:
        item = workspace.claim_next(job["id"])
        if item is None:
            break
        QUEUE._process(job, item)
        workspace.finish_job(job["id"])
    workspace.finish_job(job["id"])
    return {"job": workspace.get_job(job["id"]), "accepted": accepted, **workspace.job_counts(job["id"])}
