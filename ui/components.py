"""Общие компоненты интерфейса SIBERIA / NET."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from reports import build_report
from schemas import FrameAnalysis
from ui.theme import (
    CATEGORY_RU,
    CATEGORY_TONE,
    STATUS_RU,
    STATUS_TONE,
)

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "data" / "reports"


def header() -> None:
    st.markdown(
        """
<div class="sn-header">
  <div>
    <div class="sn-wordmark">SIBERIA <em>/</em> NET</div>
    <div class="sn-sub">Environmental Intelligence</div>
  </div>
  <div class="sn-chips">
    <span class="sn-chip ok">LOCAL</span>
    <span class="sn-chip">OFFLINE ANALYSIS</span>
    <span class="sn-chip warn">DEMO MAP</span>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


def footer() -> None:
    st.markdown(
        """
<div class="sn-footer">
  <span>SIBERIA / NET · Environmental Intelligence</span>
  <span>локальный гражданский анализ · без управления БПЛА</span>
</div>
""",
        unsafe_allow_html=True,
    )


def section(index: str, name: str, note: str | None = None) -> None:
    note_html = f'<span class="note">{note}</span>' if note else ""
    st.markdown(
        f'<div class="sn-section"><span class="idx">{index}</span>'
        f'<span class="name">{name}</span>{note_html}</div>',
        unsafe_allow_html=True,
    )


def badge(text: str, tone: str = "gray") -> str:
    return f'<span class="sn-badge {tone}">{text}</span>'


def kpis(items: list[dict]) -> None:
    cells = []
    for item in items:
        small = " small" if item.get("small") else ""
        note = f'<div class="note">{item.get("note", "")}</div>' if item.get("note") else ""
        cells.append(
            f'<div class="sn-kpi"><div class="label">{item["label"]}</div>'
            f'<div class="value{small}">{item["value"]}</div>{note}</div>'
        )
    st.markdown(f'<div class="sn-kpis">{"".join(cells)}</div>', unsafe_allow_html=True)


def empty(text: str) -> None:
    st.markdown(f'<div class="sn-empty">{text}</div>', unsafe_allow_html=True)


def category_badge(item: FrameAnalysis) -> str:
    return badge(
        CATEGORY_RU.get(item.category, item.category),
        CATEGORY_TONE.get(item.category, "gray"),
    )


def status_badge(item: FrameAnalysis) -> str:
    return badge(
        STATUS_RU.get(item.status, item.status),
        STATUS_TONE.get(item.status, "gray"),
    )


def confidence_text(item: FrameAnalysis) -> str:
    return f"{item.confidence * 100:.1f}%" if item.confidence is not None else "—"


def table_rows(items: list[FrameAnalysis]) -> list[dict]:
    rows = []
    for item in items:
        rows.append(
            {
                "ID": item.analysis_id,
                "Время (UTC)": item.created_at.replace("T", " ")[:19],
                "Источник": item.source_id,
                "Категория": CATEGORY_RU.get(item.category, item.category),
                "Confidence": round((item.confidence or 0) * 100, 1) if item.confidence is not None else None,
                "Статус": STATUS_RU.get(item.status, item.status),
                "Модель": item.model.model_id,
            }
        )
    return rows


def pdf_bytes(item: FrameAnalysis) -> bytes:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"{item.analysis_id}.pdf"
    if not path.exists() or path.stat().st_size == 0:
        build_report(item, path)
    return path.read_bytes()


def _zoom_dialog(path: str, caption: str) -> None:
    @st.dialog(caption, width="large")
    def _show() -> None:
        st.image(path, use_container_width=True)

    if st.button("Увеличить", key=f"zoom_{caption}_{Path(path).name}"):
        _show()


def image_pair(item: FrameAnalysis, key: str) -> None:
    original = Path(item.image_path)
    result = Path(item.annotation_path) if item.annotation_path else None
    left, right = st.columns(2)
    with left:
        st.caption("ОРИГИНАЛ")
        if original.exists():
            st.image(str(original), use_container_width=True)
            _zoom_dialog(str(original), f"Оригинал · {original.name}")
        else:
            empty("Файл изображения недоступен")
    with right:
        st.caption("РЕЗУЛЬТАТ АНАЛИЗА")
        if result and result.exists():
            st.image(str(result), use_container_width=True)
            _zoom_dialog(str(result), f"Результат · {result.name}")
        elif original.exists():
            st.image(str(original), use_container_width=True)
            st.markdown(
                f'<div class="sn-meta">{badge("ЛОКАЛИЗАЦИЯ ОТСУТСТВУЕТ", "gray")} '
                "модель классифицирует весь кадр; рамки не рисуются.</div>",
                unsafe_allow_html=True,
            )
        else:
            empty("Нет изображения")
    _ = key


def analysis_detail(item: FrameAnalysis, key: str, *, compact: bool = False) -> None:
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px">'
        f'<span class="sn-mono" style="font-size:11px;color:#919D9F">{item.analysis_id}</span>'
        f"{category_badge(item)} {status_badge(item)}"
        f'<span class="sn-meta">{Path(item.image_path).name}</span></div>',
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Уверенность", confidence_text(item))
    uncertainty = item.uncertainty or {}
    unc_score = uncertainty.get("score")
    unc_level = uncertainty.get("level")
    c2.metric(
        "Неопределённость",
        f"{unc_score:.2f}" if unc_score is not None else "—",
        help="Эвристика: энтропия + отступ + качество + расхождение моделей. Не калиброванная вероятность.",
    )
    c3.metric("Локализация", "bbox" if item.model.localization == "bbox" else "нет")
    c4.metric("Порог", f"{item.model.threshold:.2f}" if item.model.threshold is not None else "—")
    if unc_level:
        tone = {"low": "green", "medium": "amber", "high": "red"}.get(unc_level, "gray")
        st.markdown(
            f'{badge("НЕОПРЕДЕЛЁННОСТЬ: " + unc_level.upper(), tone)} '
            f'<span class="sn-meta">модель {item.model.architecture or item.model.model_id} · '
            f'v{item.model.version or "—"} · fp {(item.model.fingerprint or "—")[:12]}</span>',
            unsafe_allow_html=True,
        )
    else:
        st.caption(
            f"Модель: {item.model.model_id} · v{item.model.version or '—'} · "
            f"fp {(item.model.fingerprint or '—')[:12]}"
        )

    fire_smoke = (item.components or {}).get("fire_smoke") or {}
    if fire_smoke.get("status") == "ok":
        probs = fire_smoke.get("probabilities") or {}
        tones = {"none": "green", "fire": "red", "smoke": "amber", "fire_and_smoke": "red"}
        labels = {
            "none": "НЕТ",
            "fire": "ОГОНЬ",
            "smoke": "ДЫМ",
            "fire_and_smoke": "ОГОНЬ+ДЫМ",
        }
        chips = " ".join(
            badge(f"{labels.get(k, k)} {float(v):.0%}", tones.get(k, "gray"))
            for k, v in probs.items()
        )
        st.markdown(
            f'<div class="sn-meta" style="margin:6px 0">4-class fire/smoke: {chips}</div>',
            unsafe_allow_html=True,
        )
        st.caption(
            f"Модель огня/дыма: {fire_smoke.get('model_id')} · v{fire_smoke.get('version') or '—'} · "
            f"fp {(fire_smoke.get('fingerprint') or '—')[:12]} · confidence "
            f"{float(fire_smoke.get('confidence') or 0):.2f} · margin "
            f"{float(fire_smoke.get('margin') or 0):.2f} · лицензия {fire_smoke.get('license') or '—'}"
        )

    image_pair(item, key)

    with st.expander("Метаданные и модель", expanded=False):
        st.markdown(
            f"""
<div class="sn-meta">
ID: <span class="sn-mono">{item.analysis_id}</span><br>
Создан: <span class="sn-mono">{item.created_at}</span><br>
Источник: <span class="sn-mono">{item.source_id or "—"}</span><br>
Файл: <span class="sn-mono">{item.image_path}</span><br>
sha256: <span class="sn-mono">{item.image_sha256}</span><br>
Размер: <span class="sn-mono">{item.width} × {item.height}</span><br>
Модель: <span class="sn-mono">{item.model.model_id}</span> · v{item.model.version or "—"}<br>
Отпечаток весов: <span class="sn-mono">{item.model.fingerprint or "—"}</span><br>
Лицензия: {item.model.license} · задача {item.model.task} · {item.model.runtime}<br>
Ограничения: {len(item.limitations)} · предупреждения: {len(item.warnings)}
</div>
""",
            unsafe_allow_html=True,
        )

    components = item.components or {}
    if components:
        with st.expander("Компоненты анализа", expanded=False):
            rows = []
            for name in (
                "quality",
                "classification",
                "fire_smoke",
                "decision",
                "vegetation",
                "uncertainty",
                "aggregation",
            ):
                part = components.get(name) or {}
                details = []
                for key in ("score", "probability", "level", "method", "version", "model_id"):
                    if part.get(key) not in (None, ""):
                        details.append(f"{key}={part[key]}")
                rows.append(
                    {
                        "Компонент": name,
                        "Статус": part.get("status", "—"),
                        "Детали": "; ".join(details) or "—",
                    }
                )
            st.table(rows)
            st.caption(uncertainty.get("note", ""))

    veg = item.vegetation or {}
    if veg:
        with st.expander("Индексная оценка растительности", expanded=False):
            v1, v2, v3, v4 = st.columns(4)
            v1.metric("Растительность", f"{veg.get('vegetation_fraction', 0):.0%}")
            v2.metric("ExG", veg.get("exg_mean", "—"))
            v3.metric("VARI", veg.get("vari_mean", "—"))
            v4.metric("Качество", (item.quality or {}).get("score", "—"))
            grid = veg.get("grid_exg_mean")
            if grid:
                st.caption("ExG по сетке 3×3")
                st.table(grid)
            st.caption(veg.get("disclaimer", ""))

    with st.expander("Ограничения и предупреждения", expanded=not compact):
        for text in item.limitations:
            st.markdown(f"- {text}")
        for text in item.warnings:
            st.markdown(f'<span class="sn-meta">! {text}</span>', unsafe_allow_html=True)

    b1, b2, b3, b4 = st.columns([1, 1, 1, 2])
    if Path(item.image_path).exists():
        b1.download_button(
            "Скачать оригинал",
            data=Path(item.image_path).read_bytes(),
            file_name=Path(item.image_path).name,
            mime="image/jpeg",
            key=f"dl_orig_{key}_{item.analysis_id}",
        )
    try:
        b2.download_button(
            "Скачать PDF",
            data=pdf_bytes(item),
            file_name=f"{item.analysis_id}.pdf",
            mime="application/pdf",
            key=f"dl_pdf_{key}_{item.analysis_id}",
        )
    except Exception as exc:
        b2.caption(f"PDF: {exc}")
    b3.download_button(
        "Скачать JSON",
        data=json.dumps(item.to_dict(), ensure_ascii=False, indent=2).encode("utf-8"),
        file_name=f"{item.analysis_id}.json",
        mime="application/json",
        key=f"dl_json_{key}_{item.analysis_id}",
    )
