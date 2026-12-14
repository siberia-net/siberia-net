"""Read-only KARDON tools for the project MCP server.

Инструменты не управляют оборудованием, не меняют архив и не выполняют
операции с файлами. Они дают агенту доступ к состоянию продукта, отчётам,
паспортам снимков и журналу аудита.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


def _data_dir() -> Path:
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")


def register(server) -> None:
    @server.tool(
        name="kardon_health",
        description="Состояние backend KARDON: версия, база, модели, деградация.",
    )
    def kardon_health() -> str:
        from kardon.core import storage

        models = Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models")
        return _json(
            {
                "ok": True,
                "app": "KARDON",
                "db": str(storage.DEFAULT_DB),
                "models_dir": str(models),
                "objects_model_present": (models / "yolos_tiny.onnx").exists(),
            }
        )

    @server.tool(
        name="kardon_diagnostics",
        description="Диагностика: CPU, GPU, диск, база, модели, очередь, последние ошибки.",
    )
    def kardon_diagnostics() -> str:
        from kardon.core import diagnostics
        from kardon.core import storage

        return _json(
            diagnostics.snapshot(
                version="1.2.0",
                data_dir=_data_dir(),
                models_dir=Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models"),
                db_path=storage.DEFAULT_DB,
                deep=False,
            )
        )

    @server.tool(
        name="kardon_projects_list",
        description="Список локальных проектов осмотра с краткой статистикой.",
    )
    def kardon_projects_list() -> str:
        from kardon.core import workspace

        return _json({"items": workspace.list_projects()})

    @server.tool(
        name="kardon_archive_search",
        description="Локальный поиск по архиву, проектам и шаблонам отчётов.",
    )
    def kardon_archive_search(query: str, limit: int = 20) -> str:
        from kardon.core import search

        return _json(search.search(query, limit=limit))

    @server.tool(
        name="kardon_passport",
        description="Паспорт снимка: SHA-256, модель, качество, цепочка доказательств.",
    )
    def kardon_passport(analysis_id: str) -> str:
        from kardon.core import evidence

        data = evidence.passport(analysis_id.strip())
        return _json(data if data is not None else {"error": "not_found"})

    @server.tool(
        name="kardon_report_verify",
        description="Проверить Ed25519-подпись и SHA-256 отчёта.",
    )
    def kardon_report_verify(report_id: str) -> str:
        from kardon.core import evidence

        return _json(evidence.verify_report(report_id.strip(), _data_dir() / "reports" / report_id.strip()))

    @server.tool(
        name="kardon_model_cards",
        description="Локальный реестр моделей: лицензии, SHA-256, ограничения.",
    )
    def kardon_model_cards() -> str:
        path = Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models") / "registry.json"
        if not path.exists():
            return _json({"error": "registry_missing", "path": str(path)})
        try:
            return _json(json.loads(path.read_text(encoding="utf-8")))
        except ValueError as exc:
            return _json({"error": "registry_invalid", "detail": str(exc)})

    @server.tool(
        name="kardon_audit_verify",
        description="Проверить целостность журнала аудита KARDON.",
    )
    def kardon_audit_verify() -> str:
        from kardon.core import workspace

        return _json(workspace.audit_verify())

    @server.tool(
        name="kardon_reports_list",
        description="Список сформированных отчётов: состав, версия, подпись и ссылки.",
    )
    def kardon_reports_list(limit: int = 20) -> str:
        folder = _data_dir() / "reports"
        items = []
        if folder.exists():
            for path in sorted((entry for entry in folder.iterdir() if entry.is_dir() and entry.name.startswith("RPT-")), reverse=True)[:limit]:
                data_path = path / "kardon-report.json"
                if not data_path.exists():
                    continue
                try:
                    data = json.loads(data_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                frames = data.get("frames") or []
                items.append(
                    {
                        "report_id": path.name,
                        "title": data.get("title", ""),
                        "project": data.get("project", ""),
                        "generated_at": data.get("generated_at", ""),
                        "frames": len(frames),
                        "findings": sum(len(frame.get("detections") or []) for frame in frames),
                        "signed": (path / "kardon-report.sig").exists(),
                    }
                )
        return _json({"items": items, "total": len(items)})

    @server.tool(
        name="kardon_annotation_versions",
        description="Версии ручной разметки кадра: дата, число пометок и комментарии.",
    )
    def kardon_annotation_versions(analysis_id: str) -> str:
        from kardon.core import workspace

        return _json({"items": workspace.list_annotation_versions(analysis_id.strip())})

    @server.tool(
        name="kardon_plugins_list",
        description="Декларативные расширения KARDON и их разрешения.",
    )
    def kardon_plugins_list() -> str:
        from kardon.core import plugins

        return _json({"items": plugins.list_plugins()})

    @server.tool(
        name="kardon_organization",
        description="Профиль организации для титульного листа отчётов.",
    )
    def kardon_organization() -> str:
        from kardon.core import organization

        return _json(organization.load(_data_dir()))
