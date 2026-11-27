from __future__ import annotations

from pathlib import Path

from memory.chunking import chunk_markdown, chunk_python, chunk_text


def test_python_symbols_and_ranges() -> None:
    src = '''"""Module docstring."""

import os


class Greeter:
    """Say hello."""

    def greet(self, name: str) -> str:
        return f"hi {name}"


def standalone(value: int) -> int:
    return value * 2
'''
    chunks = chunk_python(src, "demo.py")
    symbols = {c.symbol for c in chunks}
    assert "Greeter" in symbols
    assert "Greeter.greet" in symbols
    assert "standalone" in symbols
    for ch in chunks:
        assert 1 <= ch.start_line <= ch.end_line <= len(src.splitlines()) + 1
        assert ch.text.strip()


def test_markdown_hierarchy() -> None:
    md = "# Проект\n\nВведение.\n\n## Память\n\nSQLite.\n\n### Поиск\n\nRRF.\n"
    chunks = chunk_markdown(md, "docs/x.md")
    symbols = " | ".join(c.symbol for c in chunks)
    assert "Проект > Память" in symbols
    assert "Проект > Память > Поиск" in symbols


def test_python_syntax_error_falls_back() -> None:
    chunks = chunk_text("def broken(:\n    pass\n", "broken.py")
    assert chunks
    assert chunks[0].lang == "python"


def test_long_section_is_split() -> None:
    body = "\n\n".join(f"Абзац номер {i} с текстом." for i in range(120))
    chunks = chunk_markdown("## Большой раздел\n\n" + body, "docs/big.md")
    assert len(chunks) > 1
    for ch in chunks:
        assert len(ch.text) <= 6100
