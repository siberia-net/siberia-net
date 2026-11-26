"""Operator screen for offline civilian analysis (Streamlit).

Deliberately simple: upload images, analyze, inspect model probability, download a PDF.
No drone control, no live telemetry, no map tracking.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

import storage  # noqa: E402
from report import build_report  # noqa: E402
from vision.classifier import default_model_path  # noqa: E402
from vision.pipeline import analyze_image, reset_model_cache  # noqa: E402

UPLOAD_DIR = ROOT / "data" / "uploads"
REPORT_DIR = ROOT / "data" / "reports"
LIMIT_TEXT = """
**Назначение.** Прототип предназначен только для офлайн-анализа гражданских
экологических и сельскохозяйственных изображений, просмотра результатов и
аналитической отчётности.

**Модель.** PyroVision RexNet1.0x (Apache-2.0, ONNX, CPU) классифицирует весь
кадр: «есть сигнал wildfire / нет сигнала». Она **не локализует** очаг и не
разделяет огонь и дым. Порог задаётся вручную.

**Что исключено.** Управление БПЛА, роевое поведение, полётные задания,
трекинг людей и транспорта. Классы `person`, `vehicle`, `timber_truck`,
`elephant` в этом контуре не используются.

**Что важно помнить.** Вероятность ниже порога не исключает пожар.
Индексная оценка растительности не заменяет наземную проверку. На одном
не-fire кадре (VisDrone) модель дала 0.63 — ложные срабатывания возможны.
"""


def _persist_upload(uploaded) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    data = uploaded.getvalue()
    digest = hashlib.sha256(data).hexdigest()[:12]
    suffix = Path(uploaded.name).suffix.lower() or ".jpg"
    path = UPLOAD_DIR / f"{Path(uploaded.name).stem[:40]}_{digest}{suffix}"
    path.write_bytes(data)
    return path


def _render_result(result: dict, key: str) -> None:
    clf = result.get("classification") or {}
    prob = clf.get("probability")
    label = clf.get("label")
    cols = st.columns(4)
    cols[0].metric(
        "Вероятность wildfire",
        f"{prob:.1%}" if prob is not None else "—",
        help="Бинарная ML-классификация всего кадра, не локализация.",
    )
    cols[1].metric(
        "Интерпретация",
        {"wildfire": "сигнал есть", "clear": "сигнала нет"}.get(label, "—"),
    )
    cols[2].metric("Порог", f"{clf.get('threshold', 0):.2f}" if clf else "—")
    cols[3].metric(
        "Растительность",
        f"{(result.get('vegetation') or {}).get('vegetation_fraction', 0):.0%}",
    )
    if prob is not None:
        st.progress(min(1.0, float(prob)), text=f"ML-вероятность wildfire: {prob:.1%}")

    image = result.get("annotation_path") or result.get("image_path")
    left, right = st.columns([3, 2])
    with left:
        if image and Path(image).exists():
            st.image(image, caption="Проанализированный кадр", use_container_width=True)
    with right:
        if clf:
            st.write(
                {
                    "модель": clf.get("model_id"),
                    "лицензия": clf.get("license"),
                    "задача": clf.get("task"),
                    "локализация очага": "нет",
                    "вероятность": prob,
                    "порог": clf.get("threshold"),
                }
            )
        dets = result.get("detections") or []
        if dets:
            st.warning("Экспериментальные bbox-детекции включены (не основной контур).")
            st.dataframe(dets, hide_index=True, use_container_width=True)
        st.caption(f"Модель: {'доступна' if result.get('model_available') else 'недоступна'}")

    veg = result.get("vegetation") or {}
    with st.expander("Индексная оценка растительности (RGB)"):
        st.write(
            {
                "vegetation_fraction": veg.get("vegetation_fraction"),
                "exg_mean": veg.get("exg_mean"),
                "exg_mean_on_vegetation": veg.get("exg_mean_on_vegetation"),
                "vari_mean": veg.get("vari_mean"),
                "gli_mean": veg.get("gli_mean"),
                "low_vigor_fraction": veg.get("low_vigor_fraction"),
            }
        )
        grid = veg.get("grid_exg_mean") or []
        if grid:
            st.caption("ExG по сетке 3×3")
            st.table(grid)
        st.caption(veg.get("disclaimer", ""))

    with st.expander("Ограничения и предупреждения"):
        for item in result.get("limitations") or []:
            st.markdown(f"- {item}")
        for item in result.get("warnings") or []:
            st.warning(item)

    try:
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        pdf_path = REPORT_DIR / f"{result['analysis_id']}.pdf"
        if not pdf_path.exists():
            build_report(result, pdf_path)
        st.download_button(
            "Скачать PDF-отчёт",
            data=pdf_path.read_bytes(),
            file_name=pdf_path.name,
            mime="application/pdf",
            key=f"pdf_{key}_{result['analysis_id']}",
        )
    except Exception as exc:  # report generation must not hide results
        st.error(f"PDF не сформирован: {exc}")


def main() -> None:
    st.set_page_config(
        page_title="Сеть Сибирь · гражданский анализ", page_icon="🌲", layout="wide"
    )
    st.title("Сеть Сибирь — гражданский офлайн-анализ изображений")
    st.caption(
        "Экология и сельское хозяйство: вероятность wildfire, индексная оценка "
        "растительности, аналитический отчёт. Без управления БПЛА и без трекинга."
    )

    stats = storage.stats()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Анализов в базе", stats["analyses"])
    c2.metric("С сигналом wildfire", stats["with_detections"])
    c3.metric("Модель ONNX", "есть" if default_model_path().exists() else "нет")
    c4.metric("Задача модели", "wildfire / clear")

    tab_analyze, tab_history, tab_limits = st.tabs(["Анализ", "История", "Ограничения"])

    with tab_analyze:
        with st.sidebar:
            st.subheader("Параметры")
            threshold = st.slider("Порог вероятности", 0.05, 0.95, 0.50, 0.05)
            source_id = st.text_input("Метка источника кадра", "offline-frame")
            if st.button("Перечитать модель"):
                reset_model_cache()
                st.toast("Кэш модели сброшен")
            st.caption(f"Модель: {default_model_path()}")

        files = st.file_uploader(
            "Разрешённые изображения (jpg/png/webp/tif)",
            type=["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"],
            accept_multiple_files=True,
            key="uploader",
        )
        if files and st.button("Анализировать", type="primary"):
            progress = st.progress(0.0)
            for i, uploaded in enumerate(files):
                path = _persist_upload(uploaded)
                try:
                    with st.spinner(f"Анализ {uploaded.name}…"):
                        result = analyze_image(path, source_id=source_id, threshold=threshold)
                    st.subheader(uploaded.name)
                    _render_result(result, key=f"new_{i}")
                except Exception as exc:
                    st.error(f"{uploaded.name}: {exc}")
                progress.progress((i + 1) / len(files))
            st.success("Готово")

    with tab_history:
        rows = storage.list_analyses(limit=100)
        if not rows:
            st.info("Пока нет сохранённых анализов.")
        else:
            st.dataframe(rows, hide_index=True, use_container_width=True)
            chosen = st.selectbox(
                "Открыть анализ",
                [r["id"] for r in rows],
                format_func=lambda x: next(
                    (
                        f"{r['created_at']} · {r.get('prediction')} "
                        f"{r.get('probability')} · {r['id']}"
                        for r in rows
                        if r["id"] == x
                    ),
                    x,
                ),
            )
            record = storage.get(chosen)
            if record:
                result = {
                    "analysis_id": record["id"],
                    "created_at": record["created_at"],
                    "image_path": record["image_path"],
                    "image_sha256": record["image_sha256"],
                    "width": record.get("width") or 0,
                    "height": record.get("height") or 0,
                    "source_id": record["source_id"],
                    "classification": record.get("classification_json") or {},
                    "detections": record["detection_rows"],
                    "max_confidence": record["max_confidence"],
                    "model_available": bool(record["model_available"]),
                    "model": record["model"],
                    "vegetation": record["vegetation_json"],
                    "quality": record["quality_json"],
                    "annotation_path": record["annotation_path"],
                    "limitations": record["limitations_json"],
                    "warnings": record["warnings_json"],
                }
                _render_result(result, key=f"hist_{chosen}")

    with tab_limits:
        st.markdown(LIMIT_TEXT)
        st.markdown(
            "Полный список решений и границ — в `docs/VISION.md` и `docs/DECISIONS.md`, "
            "результаты проверки модели — в `docs/RESEARCH.md`."
        )


if __name__ == "__main__":
    main()
