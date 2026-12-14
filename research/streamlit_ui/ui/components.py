"""Общие компоненты интерфейса Kardon."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from kardon.reports import build_report
from kardon.core.schemas import FrameAnalysis
from research.streamlit_ui.ui.theme import (
    APP_NAME,
    APP_VERSION,
    CATEGORY_RU,
    CATEGORY_TONE,
    STATUS_RU,
    STATUS_TONE,
)

ROOT = Path(__file__).resolve().parents[3]
REPORT_DIR = ROOT / "data" / "reports"

VERDICT = {
    "fire": ("Обнаружен огонь", "Модель видит признаки открытого огня на кадре."),
    "smoke": ("Обнаружен дым", "Модель видит признаки дыма на кадре."),
    "fire_and_smoke": ("Обнаружены огонь и дым", "На кадре есть признаки огня и дыма."),
    "wildfire": ("Похоже на пожар", "Модель оценивает риск пожара как высокий."),
    "clear": (
        "Огонь и дым не обнаружены",
        "Вероятность низкая; это не исключает очаг за пределами кадра.",
    ),
    "uncertain": (
        "Нужна дополнительная проверка",
        "Модели не пришли к однозначному выводу. Проверьте фотографию вручную.",
    ),
    "unavailable": ("Результат недоступен", "ML-модель не загружена; показана только индексная оценка."),
}
VERDICT_TONE = {
    "fire": "red",
    "smoke": "amber",
    "fire_and_smoke": "red",
    "wildfire": "red",
    "clear": "green",
    "uncertain": "amber",
    "unavailable": "gray",
}


def header() -> None:
    st.markdown(
        f"""
<div class="kd-header">
  <div class="kd-brand">
    <span class="kd-wordmark">{APP_NAME}</span>
    <span class="kd-sub">Анализ изображений</span>
  </div>
  <div class="kd-header-meta">
    <i class="kd-dot green"></i><span>Локально</span>
    <span>·</span><span>v{APP_VERSION}</span>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


def footer() -> None:
    st.markdown(
        f"""
<div class="kd-footer">
  <span>{APP_NAME} · анализ фотографий без отправки данных</span>
  <span>Изображения обрабатываются на этом компьютере</span>
</div>
""",
        unsafe_allow_html=True,
    )


def section(index: str, name: str, note: str | None = None) -> None:
    _ = index
    note_html = f'<span class="note">{note}</span>' if note else ""
    st.markdown(
        f'<div class="kd-section"><span class="name">{name}</span>{note_html}</div>',
        unsafe_allow_html=True,
    )


def badge(text: str, tone: str = "gray") -> str:
    return f'<span class="kd-badge {tone}">{text}</span>'


def empty(text: str) -> None:
    st.markdown(f'<div class="kd-empty">{text}</div>', unsafe_allow_html=True)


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
    return f"{item.confidence * 100:.0f}%" if item.confidence is not None else "—"


def table_rows(items: list[FrameAnalysis]) -> list[dict]:
    rows = []
    for item in items:
        rows.append(
            {
                "Дата": item.created_at.replace("T", " ")[:16],
                "Фото": Path(item.image_path).name,
                "Заключение": CATEGORY_RU.get(item.category, item.category),
                "Уверенность": f"{(item.confidence or 0) * 100:.0f}%",
                "Проверка": "Нужна" if item.category == "uncertain" else "Не требуется",
            }
        )
    return rows


def pdf_bytes(item: FrameAnalysis) -> bytes:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"{item.analysis_id}.pdf"
    if not path.exists() or path.stat().st_size == 0:
        build_report(item, path)
    return path.read_bytes()


def _zoom_dialog(path: str, caption: str, alt: str) -> None:
    @st.dialog(caption, width="large")
    def _show() -> None:
        st.image(path, width="stretch", alt=alt)

    if st.button("Открыть", key=f"zoom_{caption}_{Path(path).name}"):
        _show()


def _resolve(path: str | None) -> Path | None:
    if not path:
        return None
    candidate = Path(path)
    return candidate if candidate.is_absolute() else ROOT / candidate


def image_pair(item: FrameAnalysis, key: str) -> None:
    original = Path(item.image_path)
    result = _resolve(item.annotation_path)
    left, right = st.columns(2)
    with left:
        st.caption("Оригинал")
        if original.exists():
            st.image(str(original), width="stretch", alt=f"Исходная фотография {original.name}")
            _zoom_dialog(str(original), f"Оригинал · {original.name}", "Исходная фотография")
    with right:
        st.caption("Результат")
        if result and result.exists():
            st.image(
                str(result),
                width="stretch",
                alt="Фотография с рамками найденных областей огня и дыма",
            )
            _zoom_dialog(
                str(result),
                f"Результат · {result.name}",
                "Фотография с рамками найденных областей",
            )
        elif original.exists():
            st.image(str(original), width="stretch", alt="Фотография без найденных областей")
            st.caption("Рамки не найдены. Это не доказывает отсутствие очага.")
    _ = key


def _prob_bar(label: str, value: float, tone: str) -> str:
    return (
        f'<div class="kd-prob"><span>{label}</span>'
        f'<div class="kd-prob-track"><i class="{tone}" '
        f'style="width:{max(0.0, min(1.0, value)) * 100:.0f}%"></i></div>'
        f'<b>{value * 100:.0f}%</b></div>'
    )


def analysis_detail(item: FrameAnalysis, key: str, *, compact: bool = False) -> None:
    title, subtitle = VERDICT.get(
        item.category, (CATEGORY_RU.get(item.category, "Результат"), "")
    )
    tone = VERDICT_TONE.get(item.category, "gray")
    st.markdown(
        f'<div class="kd-verdict {tone}"><div class="kd-verdict-title">{title}</div>'
        f'<div class="kd-verdict-sub">{subtitle}</div>'
        f'<div class="kd-verdict-meta">Уверенность {confidence_text(item)} · '
        f"{Path(item.image_path).name}</div></div>",
        unsafe_allow_html=True,
    )
    if item.category == "uncertain":
        st.warning(
            "Автоматический вывод неоднозначен. Проверьте фотографию вручную; "
            "результат не является заключением."
        )

    fire_smoke = (item.components or {}).get("fire_smoke") or {}
    if fire_smoke.get("status") == "ok":
        probs = fire_smoke.get("probabilities") or {}
        st.markdown(
            _prob_bar("Огонь", float(probs.get("fire", 0)), "red")
            + _prob_bar("Дым", float(probs.get("smoke", 0)), "amber")
            + _prob_bar("Огонь и дым", float(probs.get("fire_and_smoke", 0)), "red")
            + _prob_bar("Без признаков", float(probs.get("none", 0)), "green"),
            unsafe_allow_html=True,
        )
        if item.detections:
            st.caption(
                "Вероятности относятся ко всему кадру. Рамки строит отдельный детектор; "
                "они не меняют заключение."
            )
        else:
            st.caption(
                "Вероятности относятся ко всему кадру. Детектор не нашёл областей огня "
                "или дыма; это не исключает очаг вне кадра."
            )

    image_pair(item, key)

    if item.detections:
        counts = {}
        for det in item.detections:
            counts[det.class_name] = counts.get(det.class_name, 0) + 1
        summary = " · ".join(
            f"{'огонь' if name == 'fire' else 'дым'}: {n}" for name, n in counts.items()
        )
        st.markdown(f"**Найденные области** · {summary}")
        st.dataframe(
            [
                {
                    "Класс": "Огонь" if det.class_name == "fire" else "Дым",
                    "Уверенность": f"{det.confidence:.0%}",
                    "Область": f"{det.x1:.0f},{det.y1:.0f} → {det.x2:.0f},{det.y2:.0f}",
                }
                for det in item.detections[:10]
            ],
            hide_index=True,
            width="stretch",
        )
        st.caption("Рамки учебного детектора; возможны ошибки на бликах и слабом освещении.")

    veg = item.vegetation or {}
    with st.expander("Растительность и качество кадра", expanded=False):
        if veg:
            c1, c2, c3 = st.columns(3)
            c1.metric("Растительность", f"{veg.get('vegetation_fraction', 0):.0%}")
            c2.metric("Индекс ExG", veg.get("exg_mean", "—"))
            c3.metric("Качество кадра", (item.quality or {}).get("score", "—"))
            mask = veg.get("mask_path")
            if mask:
                mask_file = Path(mask) if Path(mask).is_absolute() else ROOT / mask
                if mask_file.exists():
                    st.image(
                        str(mask_file),
                        caption="Маска растительности по RGB-индексу ExG",
                        width="stretch",
                        alt="Маска растительности по индексу ExG",
                    )
                    st.caption(veg.get("mask_note", ""))
            semantic = veg.get("semantic") or {}
            if semantic.get("vegetation_fraction") is not None:
                smask = semantic.get("mask_path")
                st.markdown(
                    f"**Семантическая сегментация:** растительность "
                    f"{semantic['vegetation_fraction']:.0%} кадра"
                )
                if smask:
                    smask_file = Path(smask) if Path(smask).is_absolute() else ROOT / smask
                    if smask_file.exists():
                        st.image(
                            str(smask_file),
                            caption="Маска растительности DPT-Large (ADE20K)",
                            width="stretch",
                            alt="Семантическая маска растительности DPT-Large",
                        )
                classes = semantic.get("vegetation_classes") or {}
                if classes:
                    st.caption(
                        "Классы: "
                        + " · ".join(f"{name} {value:.0%}" for name, value in classes.items())
                    )
                st.caption(semantic.get("note", ""))
            st.caption(veg.get("disclaimer", ""))
        else:
            st.caption("Индексная оценка недоступна.")

    with st.expander("Ограничения", expanded=not compact):
        for text in item.limitations:
            st.markdown(f"- {text}")
        for text in item.warnings:
            st.caption(f"! {text}")

    first = st.columns(2)
    second = st.columns(2)
    try:
        first[0].download_button(
            "Скачать PDF",
            data=pdf_bytes(item),
            file_name=f"KARDON-{item.analysis_id}.pdf",
            mime="application/pdf",
            key=f"dl_pdf_{key}_{item.analysis_id}",
            type="primary",
        )
    except Exception as exc:
        first[0].caption(f"PDF не сформирован: {exc}")
    first[1].download_button(
        "Скачать JSON",
        data=json.dumps(item.to_dict(), ensure_ascii=False, indent=2).encode("utf-8"),
        file_name=f"KARDON-{item.analysis_id}.json",
        mime="application/json",
        key=f"dl_json_{key}_{item.analysis_id}",
    )
    if Path(item.image_path).exists():
        second[0].download_button(
            "Скачать фото",
            data=Path(item.image_path).read_bytes(),
            file_name=Path(item.image_path).name,
            mime="image/jpeg",
            key=f"dl_orig_{key}_{item.analysis_id}",
        )
    annotation_file = _resolve(item.annotation_path)
    if annotation_file and annotation_file.exists():
        second[1].download_button(
            "Скачать результат",
            data=annotation_file.read_bytes(),
            file_name=f"KARDON-{item.analysis_id}-result.jpg",
            mime="image/jpeg",
            key=f"dl_ann_{key}_{item.analysis_id}",
        )

    with st.expander("Технические сведения", expanded=False):
        st.caption(
            f"ID: {item.analysis_id} · создано: {item.created_at} · "
            f"источник: {item.source_id or '—'} · {item.width}×{item.height}"
        )
        st.caption(f"Файл: {item.image_path}")
        st.caption(f"Модель: {item.model.model_id} · версия {item.model.version or '—'}")
        st.caption(
            f"Лицензия: {item.model.license} · порог: {item.model.threshold} · "
            f"среда: {item.model.runtime} · статус: {item.status}"
        )
        components = item.components or {}
        if components:
            st.dataframe(
                [
                    {
                        "Компонент": name,
                        "Статус": (components.get(name) or {}).get("status", "—"),
                    }
                    for name in (
                        "quality",
                        "classification",
                        "fire_smoke",
                        "localization",
                        "decision",
                        "vegetation",
                        "uncertainty",
                    )
                ],
                hide_index=True,
                width="stretch",
            )
        st.code(json.dumps(item.to_dict(), ensure_ascii=False, indent=2)[:4000])
