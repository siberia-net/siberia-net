"""Общие компоненты интерфейса SIBERIA / NET."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from reports import build_report
from schemas import FrameAnalysis
from ui.theme import CATEGORY_RU, CATEGORY_TONE, STATUS_RU, STATUS_TONE

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "data" / "reports"

VERDICT = {
    "fire": ("Обнаружен огонь", "На фотографии есть признаки открытого огня."),
    "smoke": ("Обнаружен дым", "На фотографии есть признаки дыма."),
    "fire_and_smoke": ("Обнаружены огонь и дым", "На фотографии есть признаки огня и дыма."),
    "wildfire": ("Обнаружен сигнал wildfire", "Модель видит вероятный очаг/дым."),
    "clear": ("Признаков огня и дыма не найдено", "Это не гарантирует отсутствие очага."),
    "uncertain": (
        "Нужна дополнительная проверка",
        "Модели расходятся или уверенность низкая. Результат нельзя считать заключением.",
    ),
    "unavailable": ("Анализ не выполнен", "ML-модель недоступна; показаны только индексы."),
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
        """
<div class="sn-header">
  <div>
    <div class="sn-wordmark">SIBERIA <em>/</em> NET</div>
    <div class="sn-sub">Environmental Intelligence</div>
  </div>
  <div class="sn-chips">
    <span class="sn-chip ok">ЛОКАЛЬНО</span>
    <span class="sn-chip warn">ДЕМО-КАРТА</span>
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
    return f"{item.confidence * 100:.0f}%" if item.confidence is not None else "—"


def table_rows(items: list[FrameAnalysis]) -> list[dict]:
    rows = []
    for item in items:
        rows.append(
            {
                "Дата": item.created_at.replace("T", " ")[:16],
                "Фото": Path(item.image_path).name,
                "Заключение": CATEGORY_RU.get(item.category, item.category),
                "Уверенность": round((item.confidence or 0) * 100, 0),
                "Проверка": "нужна" if item.category == "uncertain" else "не требуется",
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
        st.caption("ОРИГИНАЛ")
        if original.exists():
            st.image(str(original), use_container_width=True)
            _zoom_dialog(str(original), f"Оригинал · {original.name}")
    with right:
        st.caption("РЕЗУЛЬТАТ")
        if result and result.exists():
            st.image(str(result), use_container_width=True)
            _zoom_dialog(str(result), f"Результат · {result.name}")
        elif original.exists():
            st.image(str(original), use_container_width=True)
            st.markdown(
                f'<div class="sn-meta">{badge("БЕЗ РАМОК", "gray")} '
                "детектор не нашёл областей огня или дыма; это не доказывает их отсутствие.</div>",
                unsafe_allow_html=True,
            )
    _ = key


def _prob_bar(label: str, value: float, tone: str) -> str:
    return (
        f'<div class="sn-prob"><span>{label}</span>'
        f'<div class="sn-prob-track"><i class="{tone}" style="width:{max(0.0, min(1.0, value)) * 100:.0f}%"></i></div>'
        f'<b>{value * 100:.0f}%</b></div>'
    )


def analysis_detail(item: FrameAnalysis, key: str, *, compact: bool = False) -> None:
    title, subtitle = VERDICT.get(item.category, (CATEGORY_RU.get(item.category, "Результат"), ""))
    tone = VERDICT_TONE.get(item.category, "gray")
    st.markdown(
        f'<div class="sn-verdict {tone}"><div class="sn-verdict-title">{title}</div>'
        f'<div class="sn-verdict-sub">{subtitle}</div>'
        f'<div class="sn-verdict-meta">Уверенность модели: {confidence_text(item)} · '
        f'{Path(item.image_path).name}</div></div>',
        unsafe_allow_html=True,
    )
    if item.category == "uncertain":
        st.warning(
            "Модели не пришли к однозначному выводу. Проверьте фотографию вручную; "
            "автоматический результат не является заключением."
        )

    fire_smoke = (item.components or {}).get("fire_smoke") or {}
    if fire_smoke.get("status") == "ok":
        probs = fire_smoke.get("probabilities") or {}
        st.markdown("**Обнаруженные признаки**")
        st.markdown(
            _prob_bar("Огонь", float(probs.get("fire", 0)), "red")
            + _prob_bar("Дым", float(probs.get("smoke", 0)), "amber")
            + _prob_bar("Огонь и дым", float(probs.get("fire_and_smoke", 0)), "red")
            + _prob_bar("Чисто", float(probs.get("none", 0)), "green"),
            unsafe_allow_html=True,
        )
        if item.detections:
            st.caption(
                "Вероятности относятся ко всему кадру. Рамки на результате — "
                "отдельный учебный детектор; он показывает, где модель видит огонь или дым."
            )
        else:
            st.caption(
                "Вероятности относятся ко всему кадру. Модель не указывает, где именно "
                "находится очаг."
            )

    image_pair(item, key)

    if item.detections:
        counts = {}
        for det in item.detections:
            counts[det.class_name] = counts.get(det.class_name, 0) + 1
        summary = " · ".join(
            f"{'огонь' if name == 'fire' else 'дым'}: {n}" for name, n in counts.items()
        )
        st.markdown(f"**Найденные области** — {summary}")
        st.dataframe(
            [
                {
                    "класс": "огонь" if det.class_name == "fire" else "дым",
                    "уверенность": f"{det.confidence:.0%}",
                    "область": f"{det.x1:.0f},{det.y1:.0f} → {det.x2:.0f},{det.y2:.0f}",
                }
                for det in item.detections[:10]
            ],
            hide_index=True,
            use_container_width=True,
        )
        st.caption(
            "Это не подтверждение пожара: учебный детектор может ошибаться, "
            "особенно на дыме и слабом освещении."
        )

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
                    st.image(str(mask_file), caption="Маска растительности (RGB-индекс ExG)", width="stretch")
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
                            caption="Маска растительности (DPT-Large, ADE20K)",
                            width="stretch",
                        )
                classes = semantic.get("vegetation_classes") or {}
                if classes:
                    st.caption(
                        "Классы: "
                        + " · ".join(
                            f"{name} {value:.0%}" for name, value in classes.items()
                        )
                    )
                st.caption(semantic.get("note", ""))
            st.caption(veg.get("disclaimer", ""))
        else:
            st.caption("Индексная оценка недоступна.")

    with st.expander("Ограничения и что важно знать", expanded=not compact):
        for text in item.limitations:
            st.markdown(f"- {text}")
        for text in item.warnings:
            st.caption(f"! {text}")

    b1, b2, b3, b4 = st.columns([1.2, 1, 1, 1.3])
    try:
        b1.download_button(
            "Скачать отчёт PDF",
            data=pdf_bytes(item),
            file_name=f"SIBERIA-NET-{item.analysis_id}.pdf",
            mime="application/pdf",
            key=f"dl_pdf_{key}_{item.analysis_id}",
            type="primary",
        )
    except Exception as exc:
        b1.caption(f"PDF не сформирован: {exc}")
    b2.download_button(
        "Скачать JSON",
        data=json.dumps(item.to_dict(), ensure_ascii=False, indent=2).encode("utf-8"),
        file_name=f"SIBERIA-NET-{item.analysis_id}.json",
        mime="application/json",
        key=f"dl_json_{key}_{item.analysis_id}",
    )
    if Path(item.image_path).exists():
        b3.download_button(
            "Скачать фото",
            data=Path(item.image_path).read_bytes(),
            file_name=Path(item.image_path).name,
            mime="image/jpeg",
            key=f"dl_orig_{key}_{item.analysis_id}",
        )
    annotation_file = _resolve(item.annotation_path)
    if annotation_file and annotation_file.exists():
        b4.download_button(
            "Скачать результат",
            data=annotation_file.read_bytes(),
            file_name=f"SIBERIA-NET-{item.analysis_id}-result.jpg",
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
                        "компонент": name,
                        "статус": (components.get(name) or {}).get("status", "—"),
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
                use_container_width=True,
            )
        st.code(json.dumps(item.to_dict(), ensure_ascii=False, indent=2)[:4000])
