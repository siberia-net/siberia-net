"""Шаблоны отчётов KARDON.

Шаблон — декларативный набор блоков и оформления. Один и тот же контекст
рендерится двумя путями:

1. Typst — если в системе есть `typst` или задан `KARDON_TYPST`;
2. встроенный PDF на fpdf2 — всегда, без внешних программ.

Так организация может менять титул, разделы, таблицу находок и приложение,
не трогая код, а готовый установщик остаётся самодостаточным.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

BLOCKS = ("title", "meta", "summary", "findings", "text", "appendix", "signature")

BUILTIN_TEMPLATES = (
    {
        "id": "doc-standard",
        "name": "Отчёт по документу",
        "description": "Титул, реквизиты, распознанный текст и приложение.",
        "blocks": ["title", "meta", "summary", "appendix"],
        "footer": "KARDON · локальная обработка документов",
    },
    {
        "id": "doc-brief",
        "name": "Краткая справка",
        "description": "Одна страница: реквизиты и ключевые фрагменты.",
        "blocks": ["title", "meta", "summary"],
        "footer": "KARDON · справка",
    },
    {
        "id": "doc-expert",
        "name": "Экспертное заключение",
        "description": "Реквизиты, находки, полный текст и подпись.",
        "blocks": ["title", "meta", "summary", "findings", "appendix", "signature"],
        "footer": "KARDON · экспертное заключение",
    },
)

SANS = (
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
)
SANS_BOLD = (
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)
MONO = (
    r"C:\Windows\Fonts\consola.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)
INK = (24, 26, 22)
MUTED = (110, 112, 104)
ACCENT = (198, 111, 82)
LINE = (214, 209, 196)


def _first(paths: tuple[str, ...]) -> str | None:
    for path in paths:
        if Path(path).exists():
            return path
    return None


def templates() -> list[dict]:
    return [dict(item) for item in BUILTIN_TEMPLATES]


def get_template(template_id: str) -> dict | None:
    for item in BUILTIN_TEMPLATES:
        if item["id"] == template_id:
            return dict(item)
    return None


def typst_binary() -> str | None:
    configured = os.environ.get("KARDON_TYPST", "")
    if configured and Path(configured).exists():
        return configured
    return shutil.which("typst")


def escape_typst(value: object) -> str:
    text = str(value or "")
    replacements = {
        "\\": r"\\", "#": r"\#", "*": r"\*", "_": r"\_", "`": r"\`",
        "$": r"\$", "@": r"\@", "<": r"\<", ">": r"\>", "~": r"\~",
        "[": r"\[", "]": r"\]",
    }
    return "".join(replacements.get(char, char) for char in text)


def build_typst(template: dict, context: dict) -> str:
    title = escape_typst(context.get("title") or template.get("name") or "Отчёт KARDON")
    subtitle = escape_typst(context.get("subtitle") or "")
    footer = escape_typst(template.get("footer") or "KARDON")
    lines = [
        "#set page(paper: \"a4\", margin: (x: 2.2cm, y: 2.4cm),",
        f"  footer: [#align(center)[#text(size: 8pt, fill: rgb(\"#6e7068\"))[{footer}]]])",
        "#set text(font: \"Arial\", size: 10pt, fill: rgb(\"#181a16\"))",
        "#set par(justify: true, leading: 0.72em)",
        "",
        f"#text(size: 9pt, fill: rgb(\"#6e7068\"))[KARDON]",
        f"#text(size: 22pt, weight: \"bold\")[{title}]",
    ]
    if subtitle:
        lines += ["", f"#text(size: 11pt, fill: rgb(\"#6e7068\"))[{subtitle}]"]
    lines += ["", "#line(length: 100%, stroke: 1pt + rgb(\"#c6a06a\"))", ""]

    for block in template.get("blocks", []):
        if block == "meta":
            rows = context.get("meta") or {}
            if rows:
                lines += ["== Реквизиты", "#table(", "  columns: (auto, 1fr),", "  stroke: none,",
                          "  column-gutter: 1.2em,", "  row-gutter: 0.45em,"]
                for key, value in rows.items():
                    lines.append(f"  [{escape_typst(key)}], [{escape_typst(value)}],")
                lines += [")", ""]
        elif block == "summary":
            for section in context.get("sections") or []:
                lines += [f"== {escape_typst(section.get('title') or 'Раздел')}", escape_typst(section.get("text") or ""), ""]
        elif block == "findings":
            findings = context.get("findings") or []
            if findings:
                lines += ["== Находки", "#table(", "  columns: (1fr, auto, 2fr)," ]
                lines.append("  [Пометка], [Уверенность], [Комментарий],")
                for item in findings:
                    lines.append(
                        f"  [{escape_typst(item.get('label'))}], "
                        f"[{escape_typst(item.get('confidence'))}], "
                        f"[{escape_typst(item.get('note'))}],"
                    )
                lines += [")", ""]
        elif block == "text":
            text = str(context.get("text") or "")
            if text:
                lines += ["== Текст документа", "#quote(block: true)[" + escape_typst(text[:6000]) + "]", ""]
        elif block == "appendix":
            text = str(context.get("appendix") or context.get("text") or "")
            if text:
                lines += ["= Приложение", f"#text(size: 9pt)[{escape_typst(text[:12000])}]", ""]
        elif block == "signature":
            lines += ["#v(1.4em)", "#grid(columns: (1fr, 1fr),",
                      f"  [Подпись: _______________], [{escape_typst(context.get('signature') or '')}])", ""]
    return "\n".join(lines) + "\n"


class _Pdf:
    def __init__(self):
        from fpdf import FPDF

        sans = _first(SANS)
        bold = _first(SANS_BOLD) or sans
        mono = _first(MONO) or sans
        if not sans:
            raise RuntimeError("Не найден Unicode TTF-шрифт для PDF.")
        pdf = FPDF(unit="mm", format="A4")
        pdf.set_auto_page_break(True, margin=20)
        pdf.set_margins(20, 20, 20)
        pdf.add_font("Sans", "", sans)
        pdf.add_font("Sans", "B", bold)
        pdf.add_font("Mono", "", mono)
        self.pdf = pdf
        self.mono = mono

    def header(self, title: str, subtitle: str, footer: str) -> None:
        pdf = self.pdf
        pdf.add_page()
        pdf.set_font("Mono", size=8)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 5, "KARDON", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Sans", "B", 20)
        pdf.set_text_color(*INK)
        pdf.multi_cell(0, 9, title, new_x="LMARGIN", new_y="NEXT")
        if subtitle:
            pdf.set_font("Sans", size=10)
            pdf.set_text_color(*MUTED)
            pdf.multi_cell(0, 6, subtitle, new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(*ACCENT)
        pdf.set_line_width(0.7)
        y = pdf.get_y() + 2
        pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.set_y(y + 6)
        pdf.set_text_color(*INK)
        self.footer_text = footer

    def section(self, title: str) -> None:
        pdf = self.pdf
        if pdf.get_y() > pdf.h - 40:
            pdf.add_page()
        pdf.ln(3)
        pdf.set_font("Mono", size=8)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 5, "—", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Sans", "B", 12)
        pdf.set_text_color(*INK)
        pdf.multi_cell(0, 7, title, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

    def body(self, text: str, size: int = 9) -> None:
        self.pdf.set_font("Sans", size=size)
        self.pdf.set_text_color(*INK)
        self.pdf.multi_cell(0, 5, str(text), new_x="LMARGIN", new_y="NEXT")

    def table(self, headers: tuple[str, ...], rows: list[tuple[str, ...]], widths: tuple[float, ...]) -> None:
        pdf = self.pdf
        pdf.set_font("Sans", "B", 8)
        pdf.set_text_color(*MUTED)
        for header, width in zip(headers, widths):
            pdf.cell(width, 6, header, border="B")
        pdf.ln()
        pdf.set_font("Sans", size=8)
        pdf.set_text_color(*INK)
        for row in rows:
            for value, width in zip(row, widths):
                pdf.cell(width, 6, str(value)[:80])
            pdf.ln()

    def render(self, template: dict, context: dict) -> None:
        pdf = self.pdf
        self.header(
            str(context.get("title") or template.get("name") or "Отчёт"),
            str(context.get("subtitle") or ""),
            str(template.get("footer") or "KARDON"),
        )
        for block in template.get("blocks", []):
            if block == "meta":
                rows = list((context.get("meta") or {}).items())
                if rows:
                    self.section("Реквизиты")
                    self.table(("Поле", "Значение"), [(str(k), str(v)) for k, v in rows], (58, 112))
            elif block == "summary":
                for section in context.get("sections") or []:
                    self.section(str(section.get("title") or "Раздел"))
                    self.body(section.get("text") or "")
            elif block == "findings":
                findings = context.get("findings") or []
                if findings:
                    self.section("Находки")
                    self.table(
                        ("Пометка", "Уверенность", "Комментарий"),
                        [(str(f.get("label", "")), str(f.get("confidence", "")), str(f.get("note", ""))) for f in findings],
                        (40, 28, 102),
                    )
            elif block == "text":
                text = str(context.get("text") or "")
                if text:
                    self.section("Текст документа")
                    self.body(text[:8000])
            elif block == "appendix":
                text = str(context.get("appendix") or context.get("text") or "")
                if text:
                    pdf.add_page()
                    self.section("Приложение")
                    self.body(text[:14000], size=8)
            elif block == "signature":
                pdf.ln(12)
                pdf.set_font("Sans", size=9)
                pdf.set_text_color(*MUTED)
                pdf.cell(70, 6, "Подпись: _______________")
                pdf.cell(0, 6, str(context.get("signature") or ""), align="R")
                pdf.ln()


def _footer(pdf) -> None:
    if not getattr(pdf, "footer_text", ""):
        return
    pdf.set_y(-15)
    pdf.set_font("Mono", size=7)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 5, f"{pdf.footer_text} · {pdf.page_no()}/{pdf.alias_nb_pages()}", align="C")


def context_from_document(document: dict) -> dict:
    meta = document.get("meta") or {}
    fields = meta.get("fields") or {}
    requisites = {
        "Файл": document.get("filename", ""),
        "Страниц": str(document.get("pages", "")),
        "Распознано": str(document.get("text_chars", "")) + " символов",
        "SHA-256": str(document.get("sha256", ""))[:16] + "…",
    }
    for key, value in fields.items():
        if isinstance(value, list) and value:
            requisites[key.capitalize()] = ", ".join(str(item) for item in value[:4])
    text = document.get("text") or ""
    summary = text[:900] if text else "Текст не распознан. Запустите OCR и повторите отчёт."
    return {
        "title": document.get("title") or "Документ",
        "subtitle": f"{document.get('pages', 0)} стр. · {document.get('engine') or 'без OCR'}",
        "meta": requisites,
        "sections": [{"title": "Сводка", "text": summary}],
        "text": text,
        "appendix": text,
        "signature": meta.get("organization", ""),
        "findings": [],
    }


def render(template_id: str, context: dict, out_root: str | Path) -> dict:
    """Собрать PDF (и исходник Typst). Возвращает пути и фактический движок."""
    template = get_template(template_id)
    if template is None:
        raise KeyError("Шаблон не найден.")
    target = Path(out_root) / f"RPT-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    target.mkdir(parents=True, exist_ok=True)
    typ_path = target / "report.typ"
    typ_path.write_text(build_typst(template, context), encoding="utf-8")
    pdf_path = target / "report.pdf"
    engine = "fpdf"

    binary = typst_binary()
    if binary:
        result = subprocess.run(
            [binary, "compile", str(typ_path), str(pdf_path)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode == 0 and pdf_path.exists():
            engine = "typst"

    if engine != "typst":
        document = _Pdf()
        document.render(template, context)
        _footer(document.pdf)
        document.pdf.output(str(pdf_path))

    manifest = {
        "template": template_id,
        "engine": engine,
        "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "context_title": context.get("title", ""),
    }
    (target / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "id": target.name,
        "pdf": str(pdf_path),
        "typst": str(typ_path),
        "engine": engine,
        "bytes": pdf_path.stat().st_size if pdf_path.exists() else 0,
        "manifest": manifest,
    }
