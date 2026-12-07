#!/usr/bin/env python3
"""KARDON local CLI: report verification, benchmarks, dataset and folder import."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

import httpx

BASE = os.environ.get("KARDON_URL", "http://127.0.0.1:8000")


def client() -> httpx.Client:
    token = os.environ.get("KARDON_LAN_TOKEN", "")
    headers = {"X-Kardon-Token": token} if token else {}
    return httpx.Client(base_url=BASE, timeout=180, headers=headers)


def verify(report_id: str) -> int:
    with client() as http:
        data = http.get(f"/api/reports/{report_id}/verify").json()
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0 if data.get("ok") else 1


def benchmark(limit: int) -> int:
    with client() as http:
        data = http.post("/api/models/benchmark", json={"limit": limit}).json()
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def export(project_id: str, fmt: str, include_unreviewed: bool) -> int:
    with client() as http:
        response = http.post(
            "/api/learning/datasets",
            json={
                "project_id": project_id,
                "format": fmt,
                "name": f"CLI {fmt}",
                "include_unreviewed": include_unreviewed,
            },
        )
        print(response.text)
        if response.status_code != 200:
            return 1
        version = response.json()["version"]
        archive = http.get(f"/api/learning/datasets/{version}/download")
        target = f"KARDON-{version}.zip"
        with open(target, "wb") as handle:
            handle.write(archive.content)
        print("saved", target)
    return 0


def import_folder(series_id: str, folder: str, mode: str) -> int:
    with client() as http:
        response = http.post(
            "/api/import/scan",
            json={"series_id": series_id, "folder": folder, "mode": mode},
        )
        if response.status_code != 200:
            print(response.text)
            return 1
        job = response.json()["job"]
        print("job", job["id"], "total", job["total"])
        for _ in range(3600):
            state = http.get(f"/api/import/jobs/{job['id']}").json()
            print("\r", state["job"]["status"], state.get("ready", 0), "/", state.get("total", 0), end="")
            if state["job"]["status"] in ("done", "cancelled", "error"):
                print()
                return 0 if state["job"]["status"] == "done" else 1
            time.sleep(1)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(prog="kardon", description="KARDON local CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    verify_parser = sub.add_parser("verify-report")
    verify_parser.add_argument("report_id")

    bench_parser = sub.add_parser("benchmark")
    bench_parser.add_argument("--limit", type=int, default=5)

    export_parser = sub.add_parser("export-dataset")
    export_parser.add_argument("project_id")
    export_parser.add_argument("--format", choices=["coco", "yolo", "kardon"], default="coco")
    export_parser.add_argument("--include-unreviewed", action="store_true")

    import_parser = sub.add_parser("import-folder")
    import_parser.add_argument("series_id")
    import_parser.add_argument("folder")
    import_parser.add_argument("--mode", choices=["objects", "fire", "vegetation"], default="objects")

    args = parser.parse_args()
    if args.command == "verify-report":
        return verify(args.report_id)
    if args.command == "benchmark":
        return benchmark(args.limit)
    if args.command == "export-dataset":
        return export(args.project_id, args.format, args.include_unreviewed)
    if args.command == "import-folder":
        return import_folder(args.series_id, args.folder, args.mode)
    return 1


if __name__ == "__main__":
    sys.exit(main())
