"""File chunking: Python AST, Markdown headings, generic windows.

Tree-sitter is not required: Python's stdlib ``ast`` gives exact symbol ranges,
which is both lighter and more accurate for the only language where symbols
matter for this repository. Other languages fall back to window chunking with
best-effort symbol detection. This is recorded in docs/DECISIONS.md (D-006).
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

from . import config

MD_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
SYMBOL_RE = re.compile(
    r"^\s*(?:export\s+)?(?:async\s+)?(?:def|class|function|interface|type|const|let|var)\s+"
    r"([A-Za-z_][\w]*)"
)
LANG_BY_EXT = {
    ".py": "python",
    ".md": "markdown",
    ".json": "json",
    ".jsonc": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".ini": "config",
    ".cfg": "config",
    ".txt": "text",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript",
    ".jsx": "jsx",
    ".html": "html",
    ".css": "css",
}


@dataclass(slots=True)
class Chunk:
    path: str
    symbol: str
    kind: str
    start_line: int
    end_line: int
    text: str
    lang: str


def detect_lang(path: str | Path) -> str:
    return LANG_BY_EXT.get(Path(path).suffix.lower(), "text")


def _trim(text: str) -> str:
    if len(text) <= config.MAX_CHUNK_CHARS:
        return text
    return text[: config.MAX_CHUNK_CHARS] + "\n...[truncated]"


def _window_chunks(
    lines: list[str], rel: str, lang: str, size: int = 110, overlap: int = 15
) -> list[Chunk]:
    if not lines:
        return []
    if len(lines) <= size:
        return [_make_block(lines, 1, len(lines), rel, lang)]
    chunks: list[Chunk] = []
    start = 0
    while start < len(lines):
        end = min(start + size, len(lines))
        chunks.append(_make_block(lines, start + 1, end, rel, lang))
        if end == len(lines):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _make_block(lines: list[str], start: int, end: int, rel: str, lang: str) -> Chunk:
    body = "\n".join(lines[start - 1 : end])
    symbol = ""
    kind = "block"
    for line in lines[start - 1 : end]:
        m = SYMBOL_RE.match(line)
        if m:
            symbol = m.group(1)
            kind = "symbol"
            break
    return Chunk(rel, symbol, kind, start, end, _trim(body), lang)


# --------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------
def chunk_markdown(text: str, rel: str) -> list[Chunk]:
    lines = text.splitlines()
    if not lines:
        return []
    marks: list[tuple[int, int, str]] = []  # (line_index, level, title)
    for i, line in enumerate(lines):
        m = MD_HEADING.match(line)
        if m:
            marks.append((i, len(m.group(1)), m.group(2)))

    sections: list[tuple[int, int, str]] = []
    if not marks or marks[0][0] > 0:
        sections.append((0, (marks[0][0] - 1) if marks else len(lines) - 1, ""))
    stack: list[tuple[int, str]] = []
    for pos, (idx, level, title) in enumerate(marks):
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, title))
        path = " > ".join(t for _, t in stack)
        end = (marks[pos + 1][0] - 1) if pos + 1 < len(marks) else len(lines) - 1
        sections.append((idx, end, path))

    chunks: list[Chunk] = []
    for start, end, symbol in sections:
        if end < start:
            continue
        block = lines[start : end + 1]
        if not any(s.strip() for s in block):
            continue
        # Split very long sections on blank lines, keeping the heading in the first piece.
        pieces: list[list[str]] = []
        current: list[str] = []
        current_len = 0
        for line in block:
            current.append(line)
            current_len += len(line) + 1
            if current_len >= 1400 and not line.strip():
                pieces.append(current)
                current, current_len = [], 0
        if current:
            pieces.append(current)
        for piece in pieces:
            chunks.append(
                Chunk(
                    rel,
                    symbol,
                    "section",
                    start + 1,
                    start + len(piece),
                    _trim("\n".join(piece)),
                    "markdown",
                )
            )
            start += len(piece)
    return chunks


# --------------------------------------------------------------------------
# Python
# --------------------------------------------------------------------------
def _py_node_chunks(node: ast.AST, lines: list[str], rel: str, prefix: str = "") -> list[Chunk]:
    chunks: list[Chunk] = []
    start = min(
        [node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])]  # type: ignore[attr-defined]
    )
    end = getattr(node, "end_lineno", node.lineno)  # type: ignore[attr-defined]
    name = getattr(node, "name", "anonymous")  # type: ignore[attr-defined]
    qualified = f"{prefix}{name}"

    if isinstance(node, ast.ClassDef):
        methods = [
            child
            for child in node.body
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        header_end = min([m.lineno - 1 for m in methods] or [end])
        if header_end >= start:
            chunks.append(
                Chunk(
                    rel,
                    qualified,
                    "class",
                    start,
                    header_end,
                    _trim("\n".join(lines[start - 1 : header_end])),
                    "python",
                )
            )
        for method in methods:
            chunks.extend(_py_node_chunks(method, lines, rel, prefix=f"{qualified}."))
        return chunks

    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        span = end - start + 1
        if span <= 240:
            return [
                Chunk(
                    rel,
                    qualified,
                    "function",
                    start,
                    end,
                    _trim("\n".join(lines[start - 1 : end])),
                    "python",
                )
            ]
        for offset in range(0, span, 120):
            s = start + offset
            e = min(start + offset + 119, end)
            chunks.append(
                Chunk(
                    rel,
                    f"{qualified}#part{offset // 120 + 1}",
                    "function",
                    s,
                    e,
                    _trim("\n".join(lines[s - 1 : e])),
                    "python",
                )
            )
        return chunks

    return [
        Chunk(
            rel,
            qualified,
            "node",
            start,
            end,
            _trim("\n".join(lines[start - 1 : end])),
            "python",
        )
    ]


def chunk_python(text: str, rel: str) -> list[Chunk]:
    lines = text.splitlines()
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return _window_chunks(lines, rel, "python")
    chunks: list[Chunk] = []

    body_start = None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body_start = min(
                [node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])]
            )
            break
    head_end = (body_start - 1) if body_start else len(lines)
    if head_end >= 1 and any(s.strip() for s in lines[:head_end]):
        chunks.append(
            Chunk(
                rel,
                "<module>",
                "module",
                1,
                head_end,
                _trim("\n".join(lines[:head_end])),
                "python",
            )
        )
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            chunks.extend(_py_node_chunks(node, lines, rel))
    return chunks or _window_chunks(lines, rel, "python")


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def chunk_text(text: str, rel: str) -> list[Chunk]:
    lang = detect_lang(rel)
    if lang == "markdown":
        chunks = chunk_markdown(text, rel)
    elif lang == "python":
        chunks = chunk_python(text, rel)
    elif lang in {"json", "yaml", "toml", "config", "text"} and len(text) <= config.MAX_CHUNK_CHARS:
        chunks = [_make_block(text.splitlines(), 1, max(1, len(text.splitlines())), rel, lang)]
    else:
        chunks = _window_chunks(text.splitlines(), rel, lang)
    return [c for c in chunks if c.text.strip()]


def chunk_file(abs_path: Path, rel_path: str) -> list[Chunk]:
    try:
        text = abs_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return chunk_text(text, rel_path)
