"""Environment-derived paths and limits. No secrets are read or stored."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _path(env: str, default: Path) -> Path:
    raw = os.environ.get(env)
    return Path(raw).expanduser() if raw else default


DB_PATH = Path(
    os.environ.get("KARDON_MEMORY_DB")
    or os.environ.get("SIBERIA_MEMORY_DB")
    or ROOT / "development_tools" / "local" / "siberia.db"
)

OLLAMA_URL = os.environ.get("SIBERIA_OLLAMA_URL", "http://127.0.0.1:11434")
EMBED_MODEL = os.environ.get("SIBERIA_EMBED_MODEL", "qwen3-embedding:0.6b")
EMBED_DIM = int(os.environ.get("SIBERIA_EMBED_DIM", "1024"))
EMBED_TIMEOUT = float(os.environ.get("SIBERIA_EMBED_TIMEOUT", "90"))

DEFAULT_LIMIT = 5
RRF_K = 60
MAX_CHUNK_CHARS = 6000

KINDS = (
    "idea",
    "concept",
    "requirement",
    "decision",
    "research",
    "task",
    "bug",
    "changelog",
    "checkpoint",
    "session",
    "note",
)

STATUSES = (
    "PROPOSED",
    "APPROVED",
    "IN_PROGRESS",
    "IMPLEMENTED",
    "VERIFIED",
    "BLOCKED",
    "REJECTED",
    "SUPERSEDED",
)

# Directories never walked by the indexer.
SKIP_DIRS = {
    ".git",
    ".hg",
    ".venv",
    ".venv-gpu",
    ".venv-ml",
    ".venv-ci",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "development_tools/local",
    "data",
    "datasets",
    "models",
    "dist",
    "build",
    ".streamlit",
    ".idea",
    ".vscode",
}

# Files that must never be indexed, even if a caller asks for them.
SECRET_FILE_PARTS = (
    ".env",
    "auth.json",
    "credentials",
    "id_rsa",
    "id_ed25519",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
)

ALLOWED_EXTENSIONS = {
    ".md",
    ".py",
    ".json",
    ".jsonc",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".txt",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".html",
    ".css",
}
