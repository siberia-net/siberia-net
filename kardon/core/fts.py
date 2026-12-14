"""Полнотекстовый поиск KARDON на SQLite FTS5.

Индексируются текстовые документы: сформированные отчёты, комментарии
разметки, названия проектов и шаблонов. Это не заменяет поиск по кадрам,
а дополняет его: пользователь ищет по содержимому, а не только по имени файла.

Индекс хранится отдельно от основной базы и всегда может быть пересобран.
Никакие документы и изображения наружу не отправляются.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from kardon.core import workspace
from kardon.core.storage import DEFAULT_DB

INDEX_NAME = "search-index.db"
SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS documents USING fts5(
    doc_id UNINDEXED,
    kind UNINDEXED,
    title,
    body,
    project_id UNINDEXED,
    url UNINDEXED,
    updated_at UNINDEXED,
    tokenize = 'unicode61 remove_diacritics 2'
);
"""
SPACE = re.compile(r"\s+")


def _folder(data_dir: Path) -> Path:
    path = Path(data_dir) / "search"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _connect(data_dir: Path) -> sqlite3.Connection:
    db = sqlite3.connect(_folder(data_dir) / INDEX_NAME)
    db.execute(SCHEMA)
    db.row_factory = sqlite3.Row
    return db


def _clean(value: object, limit: int = 20000) -> str:
    return SPACE.sub(" ", str(value or "")).strip()[:limit]


def _report_document(folder: Path) -> dict | None:
    data_path = folder / "kardon-report.json"
    if not data_path.exists():
        raise FileNotFoundError
    try:
        data = json.loads(data_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    parts = [data.get("title", ""), data.get("project", "")]
    for frame in data.get("frames") or []:
        parts.append(frame.get("source_id", ""))
        parts.append(frame.get("category", ""))
        for detection in frame.get("detections") or []:
            parts.append(detection.get("class_name", ""))
        for review in (frame.get("reviews") or {}).values():
            parts.append(review.get("note", ""))
            parts.append(review.get("decision", ""))
    return {
        "doc_id": f"report:{folder.name}",
        "kind": "report",
        "title": _clean(data.get("title") or folder.name, 300),
        "body": _clean(" ".join(parts)),
        "project_id": "",
        "url": f"/api/reports/{folder.name}/pdf",
        "updated_at": data.get("generated_at") or "",
    }


def _annotation_documents(_data_dir: Path, db_path: Path | None = None) -> list[dict]:
    documents = []
    try:
        db = sqlite3.connect(db_path or DEFAULT_DB)
        db.row_factory = sqlite3.Row
        try:
            rows = db.execute(
                "SELECT analysis_id, name, payload, updated_at FROM annotations"
            ).fetchall()
            versions = db.execute(
                "SELECT analysis_id, name, note, payload, created_at FROM annotation_versions"
            ).fetchall()
        finally:
            db.close()
    except sqlite3.Error:
        return []
    for row in rows:
        try:
            payload = json.loads(row["payload"] or "{}")
        except ValueError:
            payload = {}
        texts = []
        for item in payload.get("shapes") or payload.get("items") or []:
            if isinstance(item, dict):
                texts.append(str(item.get("text") or item.get("label") or item.get("comment") or ""))
        documents.append(
            {
                "doc_id": f"annotation:{row['analysis_id']}",
                "kind": "annotation",
                "title": _clean(row["name"] or f"Разметка {row['analysis_id']}", 300),
                "body": _clean(" ".join(texts) or row["name"] or row["analysis_id"]),
                "project_id": "",
                "url": f"/api/annotation-studio/{row['analysis_id']}",
                "updated_at": row["updated_at"] or "",
            }
        )
    for row in versions:
        documents.append(
            {
                "doc_id": f"annotation-version:{row['analysis_id']}:{row['created_at']}",
                "kind": "annotation",
                "title": _clean(row["name"] or "Версия разметки", 300),
                "body": _clean(row["note"] or row["name"] or ""),
                "project_id": "",
                "url": f"/api/annotation-studio/{row['analysis_id']}",
                "updated_at": row["created_at"] or "",
            }
        )
    return documents


def _project_documents() -> list[dict]:
    documents = []
    try:
        for project in workspace.list_projects():
            documents.append(
                {
                    "doc_id": f"project:{project['id']}",
                    "kind": "project",
                    "title": _clean(project.get("name") or project["id"], 300),
                    "body": _clean(project.get("description") or ""),
                    "project_id": project["id"],
                    "url": f"/workspace?project={project['id']}",
                    "updated_at": project.get("created_at") or "",
                }
            )
        for template in workspace.list_report_templates():
            documents.append(
                {
                    "doc_id": f"template:{template['id']}",
                    "kind": "template",
                    "title": _clean(template.get("name") or template["id"], 300),
                    "body": _clean(template.get("description") or ""),
                    "project_id": "",
                    "url": "/workspace?section=reports",
                    "updated_at": template.get("created_at") or "",
                }
            )
    except Exception:
        return documents
    return documents


def rebuild(data_dir: Path, db_path: Path | None = None) -> dict:
    data_dir = Path(data_dir)
    reports = data_dir / "reports"
    documents = _project_documents()
    if reports.exists():
        for folder in sorted(reports.iterdir()):
            if not folder.is_dir() or not folder.name.startswith("RPT-"):
                continue
            try:
                document = _report_document(folder)
            except FileNotFoundError:
                continue
            if document:
                documents.append(document)
    documents.extend(_annotation_documents(data_dir, db_path))
    db = _connect(data_dir)
    try:
        with db:
            db.execute("DELETE FROM documents")
            db.executemany(
                "INSERT INTO documents(doc_id, kind, title, body, project_id, url, updated_at) "
                "VALUES (:doc_id, :kind, :title, :body, :project_id, :url, :updated_at)",
                documents,
            )
    finally:
        db.close()
    return {
        "documents": len(documents),
        "reports": sum(1 for item in documents if item["kind"] == "report"),
        "annotations": sum(1 for item in documents if item["kind"] == "annotation"),
        "indexed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def index_annotation(data_dir: Path, analysis_id: str, db_path: Path | None = None) -> None:
    try:
        db = sqlite3.connect(db_path or DEFAULT_DB)
        db.row_factory = sqlite3.Row
        try:
            row = db.execute(
                "SELECT analysis_id, name, payload, updated_at FROM annotations WHERE analysis_id = ?",
                (analysis_id,),
            ).fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        return
    if row is None:
        return
    try:
        payload = json.loads(row["payload"] or "{}")
    except ValueError:
        payload = {}
    texts = []
    for item in payload.get("shapes") or payload.get("items") or []:
        if isinstance(item, dict):
            texts.append(str(item.get("text") or item.get("label") or item.get("comment") or ""))
    document = {
        "doc_id": f"annotation:{analysis_id}",
        "kind": "annotation",
        "title": _clean(row["name"] or f"Разметка {analysis_id}", 300),
        "body": _clean(" ".join(texts) or row["name"] or analysis_id),
        "project_id": "",
        "url": f"/api/annotation-studio/{analysis_id}",
        "updated_at": row["updated_at"] or "",
    }
    index = _connect(Path(data_dir))
    try:
        with index:
            index.execute("DELETE FROM documents WHERE doc_id = ?", (document["doc_id"],))
            index.execute(
                "INSERT INTO documents(doc_id, kind, title, body, project_id, url, updated_at) "
                "VALUES (:doc_id, :kind, :title, :body, :project_id, :url, :updated_at)",
                document,
            )
    finally:
        index.close()


def index_report(data_dir: Path, report_id: str) -> None:
    folder = Path(data_dir) / "reports" / report_id
    try:
        document = _report_document(folder)
    except FileNotFoundError:
        return
    if not document:
        return
    db = _connect(Path(data_dir))
    try:
        with db:
            db.execute("DELETE FROM documents WHERE doc_id = ?", (document["doc_id"],))
            db.execute(
                "INSERT INTO documents(doc_id, kind, title, body, project_id, url, updated_at) "
                "VALUES (:doc_id, :kind, :title, :body, :project_id, :url, :updated_at)",
                document,
            )
    finally:
        db.close()


def search(data_dir: Path, query: str, limit: int = 20) -> list[dict]:
    text = (query or "").strip()
    if not text:
        return []
    db = _connect(Path(data_dir))
    try:
        if int(db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]) == 0:
            db.close()
            rebuild(Path(data_dir))
            db = _connect(Path(data_dir))
        try:
            rows = db.execute(
                "SELECT doc_id, kind, title, project_id, url, updated_at, "
                "snippet(documents, 3, '<mark>', '</mark>', '…', 24) AS snippet, "
                "bm25(documents) AS score "
                "FROM documents WHERE documents MATCH ? ORDER BY score LIMIT ?",
                (text, max(1, min(limit, 50))),
            ).fetchall()
        except sqlite3.OperationalError:
            # Слишком короткий или служебный запрос — вернуть пустой список.
            return []
        return [
            {
                "doc_id": row["doc_id"],
                "kind": row["kind"],
                "title": row["title"],
                "project_id": row["project_id"],
                "url": row["url"],
                "updated_at": row["updated_at"],
                "snippet": row["snippet"],
                "score": abs(row["score"]),
            }
            for row in rows
        ]
    finally:
        db.close()


def count(data_dir: Path) -> int:
    db = _connect(Path(data_dir))
    try:
        return int(db.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
    finally:
        db.close()


def all_documents(data_dir: Path) -> list[dict]:
    """Все проиндексированные записи для построения семантического индекса."""
    db = _connect(Path(data_dir))
    try:
        rows = db.execute(
            "SELECT doc_id, kind, title, body, project_id, url, updated_at FROM documents"
        ).fetchall()
        return [
            {
                "doc_id": row["doc_id"],
                "kind": row["kind"],
                "title": row["title"],
                "text": row["body"],
                "url": row["url"],
                "updated_at": row["updated_at"],
            }
            for row in rows
            if row["body"]
        ]
    finally:
        db.close()
