"""Приём сканированных документов и локальное распознавание текста.

Модуль превращает PDF и изображения сканов в текст, который можно искать,
сравнивать и включать в отчёт. Порядок источников текста:

1. текстовый слой PDF (pypdf) — быстро и точно;
2. RapidOCR, если установлен (`rapidocr_onnxruntime`);
3. локальная модель Ollama (`glm-ocr` или иная vision-модель) — офлайн;
4. если ничего не доступно, страница помечается как требующая OCR.

Модуль не отправляет документы во внешние сервисы: только локальный Ollama
по адресу `KARDON_OLLAMA` (по умолчанию `http://127.0.0.1:11434`).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

MAX_PAGES = 300
TEXT_LAYER_MIN = 40
OCR_MAX_WIDTH = 2000
DEFAULT_OCR_MODEL = "glm-ocr:q8_0"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
PDF_SUFFIXES = {".pdf"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    kind TEXT NOT NULL,
    pages INTEGER NOT NULL DEFAULT 0,
    ocr_pages INTEGER NOT NULL DEFAULT 0,
    text_chars INTEGER NOT NULL DEFAULT 0,
    engine TEXT NOT NULL DEFAULT '',
    meta TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pages (
    document_id TEXT NOT NULL,
    page INTEGER NOT NULL,
    width INTEGER NOT NULL DEFAULT 0,
    height INTEGER NOT NULL DEFAULT 0,
    text TEXT NOT NULL DEFAULT '',
    engine TEXT NOT NULL DEFAULT '',
    confidence REAL,
    status TEXT NOT NULL DEFAULT 'text',
    PRIMARY KEY (document_id, page)
);
CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
    document_id UNINDEXED,
    page UNINDEXED,
    title,
    body,
    tokenize = 'unicode61 remove_diacritics 2'
);
"""

DATE = re.compile(r"\b(\d{2}[.\-/]\d{2}[.\-/]\d{2,4})\b")
NUMBER = re.compile(r"№\s*([0-9A-Za-zА-Яа-яЁё][0-9A-Za-zА-Яа-яЁё\-/]{0,20})")
INN = re.compile(r"\bИНН[:\s]*([0-9]{10,12})\b", re.IGNORECASE)
ORG = re.compile(r"(?:Организация|Предприятие|Учреждение)\s*[:\-]?\s*([^\n]{3,120})", re.IGNORECASE)
SIGNER = re.compile(r"(?:Подписал|Подпись|Главный инженер|Директор|Начальник)\s*[:\-]?\s*([^\n]{3,120})", re.IGNORECASE)
SPACE = re.compile(r"[ \t]+")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def folder(data_dir: str | Path) -> Path:
    path = Path(data_dir) / "documents"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _db(data_dir: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(folder(data_dir) / "documents.db")
    db.executescript(SCHEMA)
    db.row_factory = sqlite3.Row
    return db


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_text(text: str) -> str:
    lines = [SPACE.sub(" ", line).strip() for line in str(text or "").replace("\r", "").split("\n")]
    return "\n".join(line for line in lines if line)[:200000]


def extract_fields(text: str) -> dict:
    """Простые реквизиты документа: даты, номера, организации, подписанты."""
    source = str(text or "")
    fields = {
        "dates": sorted({match for match in DATE.findall(source)}),
        "numbers": sorted({match for match in NUMBER.findall(source)})[:10],
        "inn": sorted({match for match in INN.findall(source)}),
        "organizations": [value.strip() for value in ORG.findall(source)][:5],
        "signers": [value.strip() for value in SIGNER.findall(source)][:5],
    }
    return {key: value for key, value in fields.items() if value}


def ollama_url() -> str:
    return os.environ.get("KARDON_OLLAMA", "http://127.0.0.1:11434").rstrip("/")


def _http_json(url: str, payload: dict | None = None, timeout: float = 8.0) -> dict:
    import urllib.request

    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def ollama_models() -> list[str]:
    try:
        return [item.get("name", "") for item in _http_json(f"{ollama_url()}/api/tags", timeout=3).get("models", [])]
    except Exception:
        return []


def models_root() -> Path:
    configured = os.environ.get("KARDON_MODELS_DIR")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[1] / "models"


def rapidocr_available() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401

        return True
    except Exception:
        return False


def rapidocr_cyrillic() -> tuple[Path, Path] | None:
    """Пути к кириллической модели и словарю, если они загружены.

    Сначала проверяется каталог из окружения, затем встроенный `models/ocr`
    рядом с пакетом — так модель находится и в установленном sidecar.
    """
    candidates: list[Path] = []
    configured = os.environ.get("KARDON_MODELS_DIR")
    if configured:
        candidates.append(Path(configured))
    candidates.append(Path(__file__).resolve().parents[1] / "models")
    for base in candidates:
        folder = base / "ocr"
        model = folder / "cyrillic_rec.onnx"
        keys = folder / "cyrillic_keys.txt"
        if model.exists() and keys.exists():
            return model, keys
    return None


_RAPID_ENGINE = None


def _rapidocr_text(image_path: Path) -> tuple[str, float | None]:
    global _RAPID_ENGINE

    from rapidocr_onnxruntime import RapidOCR

    if _RAPID_ENGINE is None:
        cyrillic = rapidocr_cyrillic()
        kwargs = (
            {"rec_model_path": str(cyrillic[0]), "rec_keys_path": str(cyrillic[1])}
            if cyrillic
            else {}
        )
        _RAPID_ENGINE = RapidOCR(**kwargs)
    result, _ = _RAPID_ENGINE(str(image_path))
    if not result:
        return "", None
    lines = [str(item[1]) for item in result if len(item) > 1]
    scores = [float(item[2]) for item in result if len(item) > 2 and item[2] is not None]
    return "\n".join(lines), (sum(scores) / len(scores) if scores else None)


def ocr_engine(engine: str = "auto") -> tuple[str, str]:
    """Вернуть (движок, модель/причина) для текущего окружения."""
    if engine and engine not in {"auto", "text", "ollama", "rapidocr"}:
        return "none", "неизвестный движок"
    if engine in {"auto", "rapidocr"}:
        if rapidocr_available():
            if rapidocr_cyrillic():
                return "rapidocr", "PP-OCRv5 Cyrillic"
            if engine == "rapidocr":
                return "rapidocr", "rapidocr_onnxruntime"
        elif engine == "rapidocr":
            return "none", "rapidocr_onnxruntime не установлен"
    if engine in {"auto", "ollama"}:
        models = ollama_models()
        preferred = os.environ.get("KARDON_OCR_MODEL", DEFAULT_OCR_MODEL)
        if preferred in models:
            return "ollama", preferred
        candidates = [name for name in models if "ocr" in name.lower()]
        if candidates:
            return "ollama", candidates[0]
        if engine == "ollama":
            return "none", "в Ollama нет OCR-модели"
    if engine == "auto" and rapidocr_available():
        return "rapidocr", "rapidocr_onnxruntime"
    return "none", "движок OCR не найден"


def _ollama_text(image_path: Path, model: str) -> tuple[str, None]:
    payload = base64.b64encode(image_path.read_bytes()).decode()
    body = {
        "model": model,
        "prompt": (
            "Распознай весь текст на изображении и верни только текст, "
            "сохраняя строки и порядок. Не добавляй пояснений."
        ),
        "images": [payload],
        "stream": False,
        "options": {"temperature": 0, "num_predict": 1200},
    }
    response = _http_json(f"{ollama_url()}/api/generate", body, timeout=240)
    return clean_text(response.get("response", "")), None


def _render_page(pdf_path: Path, index: int, target: Path, dpi: int = 190) -> tuple[int, int]:
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(pdf_path))
    page = document[index]
    bitmap = page.render(scale=dpi / 72)
    image = bitmap.to_pil()
    if image.width > OCR_MAX_WIDTH:
        ratio = OCR_MAX_WIDTH / image.width
        image = image.resize((OCR_MAX_WIDTH, max(1, int(image.height * ratio))), resample=1)
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, format="PNG")
    return image.width, image.height


def _page_dir(data_dir: str | Path, doc_id: str) -> Path:
    path = folder(data_dir) / doc_id / "pages"
    path.mkdir(parents=True, exist_ok=True)
    return path


def page_image(data_dir: str | Path, doc_id: str, page: int) -> Path | None:
    doc = get_document(data_dir, doc_id)
    if not doc or page < 0 or page >= doc["pages"]:
        return None
    target = _page_dir(data_dir, doc_id) / f"p{page}.png"
    if target.exists():
        return target
    source = Path(doc["meta"].get("source", ""))
    if not source.exists():
        return None
    if doc["kind"] == "pdf":
        try:
            _render_page(source, page, target)
        except Exception:
            return None
        return target
    try:
        from PIL import Image

        image = Image.open(source)
        image = image.convert("RGB")
        if image.width > OCR_MAX_WIDTH:
            ratio = OCR_MAX_WIDTH / image.width
            image = image.resize((OCR_MAX_WIDTH, max(1, int(image.height * ratio))), resample=1)
        image.save(target, format="PNG")
    except Exception:
        return None
    return target


def _insert_page(db: sqlite3.Connection, doc_id: str, title: str, page: int, text: str, engine: str,
                 confidence: float | None, status: str, width: int, height: int) -> None:
    db.execute(
        "INSERT OR REPLACE INTO pages(document_id, page, width, height, text, engine, confidence, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (doc_id, page, width, height, text, engine, confidence, status),
    )
    db.execute("DELETE FROM documents_fts WHERE document_id = ? AND page = ?", (doc_id, page))
    if text:
        db.execute(
            "INSERT INTO documents_fts(document_id, page, title, body) VALUES (?, ?, ?, ?)",
            (doc_id, page, title, text),
        )


def ingest(data_dir: str | Path, source: str | Path, *, title: str = "", run_ocr: bool = False,
           ocr_limit: int = 3, engine: str = "auto", filename: str = "") -> dict:
    """Принять PDF или изображение и извлечь текстовый слой.

    `run_ocr=True` распознаёт первые `ocr_limit` страниц без текста.
    Остальные можно распознать отдельным вызовом `ocr_pages`.
    """
    source = Path(source)
    if not source.exists():
        raise FileNotFoundError("Файл не найден.")
    suffix = source.suffix.lower()
    if suffix not in PDF_SUFFIXES | IMAGE_SUFFIXES:
        raise ValueError("Поддерживаются PDF, PNG, JPEG, WebP, TIFF и BMP.")
    original_name = (filename or source.name).strip()[:200] or source.name

    doc_id = f"DOC-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    stored = folder(data_dir) / doc_id
    stored.mkdir(parents=True, exist_ok=True)
    target = stored / f"source{suffix}"
    target.write_bytes(source.read_bytes())

    db = _db(data_dir)
    try:
        title = (title or source.stem).strip()[:200] or doc_id
        kind = "pdf" if suffix in PDF_SUFFIXES else "image"
        meta: dict = {"source": str(target), "original": original_name}

        if kind == "image":
            page_path = _page_dir(data_dir, doc_id) / "p0.png"
            from PIL import Image

            image = Image.open(target).convert("RGB")
            width, height = image.size
            if width > OCR_MAX_WIDTH:
                ratio = OCR_MAX_WIDTH / width
                image = image.resize((OCR_MAX_WIDTH, max(1, int(height * ratio))), resample=1)
                width, height = image.size
            image.save(page_path, format="PNG")
            _insert_page(db, doc_id, title, 0, "", "", None, "pending", width, height)
            page_count = 1
            text_map = {0: ""}
        else:
            from pypdf import PdfReader

            reader = PdfReader(str(target))
            page_count = min(len(reader.pages), MAX_PAGES)
            text_map = {}
            for index in range(page_count):
                try:
                    text_map[index] = clean_text(reader.pages[index].extract_text() or "")
                except Exception:
                    text_map[index] = ""
                usable = len(text_map[index]) >= TEXT_LAYER_MIN
                size = reader.pages[index].mediabox
                _insert_page(
                    db, doc_id, title, index, text_map[index] if usable else "",
                    "pdf-text" if usable else "", None,
                    "text" if usable else "pending",
                    int(float(size.width)), int(float(size.height)),
                )

        pending = [index for index, text in text_map.items() if len(text) < TEXT_LAYER_MIN]

        rows = db.execute("SELECT engine, text, status FROM pages WHERE document_id = ?", (doc_id,)).fetchall()
        total_chars = sum(len(row["text"]) for row in rows)
        used = sorted({row["engine"] for row in rows if row["engine"]})
        meta["fields"] = extract_fields("\n".join(row["text"] for row in rows))
        meta["pending_pages"] = sum(1 for row in rows if row["status"] == "pending")
        db.execute(
            "INSERT INTO documents(id, title, filename, sha256, kind, pages, ocr_pages, text_chars, engine, meta, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                doc_id, title, original_name, sha256_file(target), kind, page_count,
                sum(1 for row in rows if row["status"] == "done"), total_chars,
                ",".join(used), json.dumps(meta, ensure_ascii=False), _now(), _now(),
            ),
        )
        db.commit()

        if run_ocr and pending:
            ocr_pages(data_dir, doc_id, pages=pending[: max(1, ocr_limit)], engine=engine)
    finally:
        db.close()
    return get_document(data_dir, doc_id) or {}


def ocr_pages(data_dir: str | Path, doc_id: str, *, pages: list[int] | None = None,
              limit: int = 3, engine: str = "auto") -> dict:
    """Распознать страницы без текстового слоя. Возвращает сводку по запуску."""
    doc = get_document(data_dir, doc_id)
    if not doc:
        raise KeyError("Документ не найден.")
    db = _db(data_dir)
    try:
        rows = db.execute(
            "SELECT page FROM pages WHERE document_id = ? AND status = 'pending' ORDER BY page",
            (doc_id,),
        ).fetchall()
        queue = [row["page"] for row in rows]
        if pages is not None:
            queue = [page for page in queue if page in set(pages)]
        queue = queue[: max(1, min(limit, 20))]
        if not queue:
            return {"document_id": doc_id, "processed": 0, "engine": "", "remaining": 0, "results": []}

        chosen, model = ocr_engine(engine)
        results = []
        started = time.perf_counter()
        for page in queue:
            image_path = page_image(data_dir, doc_id, page)
            text, confidence = "", None
            if image_path is None:
                results.append({"page": page, "status": "error", "reason": "страница не отрисована"})
                continue
            try:
                if chosen == "rapidocr":
                    text, confidence = _rapidocr_text(image_path)
                elif chosen == "ollama":
                    text, confidence = _ollama_text(image_path, model)
                else:
                    results.append({"page": page, "status": "unavailable", "reason": model})
                    continue
            except Exception as exc:  # noqa: BLE001
                results.append({"page": page, "status": "error", "reason": str(exc)[:200]})
                continue
            if text.strip():
                row = db.execute(
                    "SELECT width, height FROM pages WHERE document_id = ? AND page = ?", (doc_id, page)
                ).fetchone()
                _insert_page(
                    db, doc_id, doc["title"], page, text, chosen, confidence, "done",
                    row["width"] if row else 0, row["height"] if row else 0,
                )
                results.append({"page": page, "status": "done", "chars": len(text), "confidence": confidence})
            else:
                db.execute(
                    "UPDATE pages SET status = 'empty', engine = ?, confidence = ? "
                    "WHERE document_id = ? AND page = ?",
                    (chosen, confidence, doc_id, page),
                )
                results.append({"page": page, "status": "empty"})

        all_rows = db.execute("SELECT text, engine, status FROM pages WHERE document_id = ?", (doc_id,)).fetchall()
        full_text = "\n\n".join(row["text"] for row in all_rows if row["text"])
        meta = doc["meta"]
        meta["fields"] = extract_fields(full_text)
        meta["pending_pages"] = sum(1 for row in all_rows if row["status"] == "pending")
        db.execute(
            "UPDATE documents SET ocr_pages = ?, text_chars = ?, engine = ?, meta = ?, updated_at = ? "
            "WHERE id = ?",
            (
                sum(1 for row in all_rows if row["status"] == "done"),
                len(full_text),
                ",".join(sorted({row["engine"] for row in all_rows if row["engine"]})),
                json.dumps(meta, ensure_ascii=False),
                _now(),
                doc_id,
            ),
        )
        db.commit()
    finally:
        db.close()
    return {
        "document_id": doc_id,
        "processed": len([item for item in results if item.get("status") == "done"]),
        "engine": chosen,
        "model": model,
        "ms": round((time.perf_counter() - started) * 1000),
        "remaining": meta.get("pending_pages", 0),
        "results": results,
    }


def _row(db: sqlite3.Connection, row: sqlite3.Row, *, with_pages: bool = False) -> dict:
    item = {
        "id": row["id"],
        "title": row["title"],
        "filename": row["filename"],
        "sha256": row["sha256"],
        "kind": row["kind"],
        "pages": row["pages"],
        "ocr_pages": row["ocr_pages"],
        "text_chars": row["text_chars"],
        "engine": row["engine"],
        "meta": json.loads(row["meta"] or "{}"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    if with_pages:
        item["content"] = [
            {
                "page": page["page"],
                "text": page["text"],
                "engine": page["engine"],
                "confidence": page["confidence"],
                "status": page["status"],
                "width": page["width"],
                "height": page["height"],
            }
            for page in db.execute(
                "SELECT * FROM pages WHERE document_id = ? ORDER BY page", (row["id"],)
            ).fetchall()
        ]
        item["text"] = "\n\n".join(page["text"] for page in item["content"] if page["text"])
    return item


def get_document(data_dir: str | Path, doc_id: str, *, with_pages: bool = True) -> dict | None:
    db = _db(data_dir)
    try:
        row = db.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return _row(db, row, with_pages=with_pages) if row else None
    finally:
        db.close()


def list_documents(data_dir: str | Path, limit: int = 100) -> list[dict]:
    db = _db(data_dir)
    try:
        rows = db.execute("SELECT * FROM documents ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [_row(db, row) for row in rows]
    finally:
        db.close()


def delete_document(data_dir: str | Path, doc_id: str) -> bool:
    db = _db(data_dir)
    try:
        exists = db.execute("SELECT 1 FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not exists:
            return False
        db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        db.execute("DELETE FROM pages WHERE document_id = ?", (doc_id,))
        db.execute("DELETE FROM documents_fts WHERE document_id = ?", (doc_id,))
        db.commit()
    finally:
        db.close()
    import shutil

    shutil.rmtree(folder(data_dir) / doc_id, ignore_errors=True)
    return True


def _fts_query(query: str) -> str:
    tokens = re.findall(r"[\w\-]{2,}", str(query or ""), flags=re.UNICODE)
    return " AND ".join(f'"{token}"' for token in tokens[:8])


def search_documents(data_dir: str | Path, query: str, limit: int = 20) -> list[dict]:
    match = _fts_query(query)
    if not match:
        return []
    db = _db(data_dir)
    try:
        rows = db.execute(
            "SELECT document_id, page, title, snippet(documents_fts, 3, '[', ']', '…', 14) AS snippet, "
            "bm25(documents_fts) AS score FROM documents_fts WHERE documents_fts MATCH ? "
            "ORDER BY score LIMIT ?",
            (match, limit),
        ).fetchall()
        return [
            {
                "doc_id": row["document_id"],
                "kind": "document",
                "page": row["page"],
                "title": row["title"],
                "snippet": row["snippet"],
                "url": f"/app?document={row['document_id']}&page={row['page']}",
                "score": row["score"],
            }
            for row in rows
        ]
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


def index_documents(data_dir: str | Path) -> list[dict]:
    """Все страницы для семантического индекса."""
    db = _db(data_dir)
    try:
        rows = db.execute(
            "SELECT p.document_id, p.page, p.text, d.title FROM pages p "
            "JOIN documents d ON d.id = p.document_id WHERE length(p.text) > 0 ORDER BY d.created_at DESC"
        ).fetchall()
        return [
            {
                "doc_id": f"{row['document_id']}#{row['page']}",
                "kind": "document",
                "title": f"{row['title']} — стр. {row['page'] + 1}",
                "text": row["text"],
                "url": f"/app?document={row['document_id']}&page={row['page']}",
                "updated_at": "",
            }
            for row in rows
        ]
    finally:
        db.close()
