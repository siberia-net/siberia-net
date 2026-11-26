"""SIBERIA / NET · Detection Lab — отдельное учебное приложение.

Запуск: streamlit run lab/app.py
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from lab.detector import MODELS, TARGET_CLASSES, load_detector  # noqa: E402
from ui import theme  # noqa: E402

UPLOAD_DIR = ROOT / "data" / "lab_uploads"
RESULT_DIR = ROOT / "data" / "lab_results"


@st.cache_resource(show_spinner=False)
def _detector(model_key: str, threshold: float):
    return load_detector(model_key, threshold)


def _save_upload(uploaded) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    data = uploaded.getvalue()
    digest = hashlib.sha256(data).hexdigest()[:12]
    suffix = Path(uploaded.name).suffix.lower() or ".jpg"
    path = UPLOAD_DIR / f"{Path(uploaded.name).stem[:40]}_{digest}{suffix}"
    path.write_bytes(data)
    return path


def _render_run(label: str, detector, path: Path, image, max_objects: int = 25) -> dict:
    import psutil

    process = psutil.Process()
    before = process.memory_info().rss
    result = detector.predict(image)
    after = process.memory_info().rss
    result["ram_delta_mb"] = round(max(0.0, (after - before) / 1e6), 1)
    result["model"] = detector.info()
    total = len(result["detections"])
    visible = result["detections"][:max_objects]
    annotated = detector.annotate(image, visible)
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULT_DIR / f"{path.stem}_{detector.model_key}.jpg"
    annotated.save(out, quality=90)
    result["annotated_path"] = str(out)
    st.markdown(f"**{label}** · `{detector.model_id}` · {result['latency_ms']} ms · RAM Δ {result['ram_delta_mb']} MB")
    if total > len(visible):
        st.caption(f"Показано {len(visible)} из {total} по confidence; порог можно изменить.")
    left, right = st.columns(2)
    with left:
        st.caption("ОРИГИНАЛ")
        st.image(image, use_container_width=True)
    with right:
        st.caption("РЕЗУЛЬТАТ")
        st.image(annotated, use_container_width=True)
    if visible:
        st.dataframe(
            [
                {
                    "класс": d.class_name,
                    "confidence": f"{d.confidence:.1%}",
                    "bbox": f"{d.x1:.0f},{d.y1:.0f} → {d.x2:.0f},{d.y2:.0f}",
                }
                for d in visible
            ],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.info("Объектов выбранных категорий не найдено.")
    return result


def main() -> None:
    st.set_page_config(page_title="SIBERIA / NET · Detection Lab", layout="wide")
    theme.inject()
    st.markdown(
        """
<div class="sn-header">
  <div>
    <div class="sn-wordmark">SIBERIA <em>/</em> NET · DETECTION LAB</div>
    <div class="sn-sub">учебный модуль компьютерного зрения · COCO · только наземные фото</div>
  </div>
  <div class="sn-chips"><span class="sn-chip ok">LOCAL</span><span class="sn-chip">NO TRACKING</span><span class="sn-chip warn">LAB</span></div>
</div>
""",
        unsafe_allow_html=True,
    )
    st.caption(
        "Категории: person, car, truck, bus, motorcycle, bicycle. Только готовые модели "
        "Apache-2.0, реальные bounding boxes, без распознавания лиц, трекинга и геолокации."
    )

    with st.sidebar:
        st.subheader("Параметры")
        model_key = st.selectbox(
            "Модель", list(MODELS), format_func=lambda x: f"{x} · {MODELS[x]}"
        )
        threshold = st.slider("Порог confidence", 0.05, 0.95, 0.50, 0.05)
        max_objects = st.slider("Показать объектов", 5, 60, 20, 5)
        compare = st.checkbox("Сравнить tiny и small", value=False)

    uploaded = st.file_uploader(
        "Фотография (jpg/png/webp)",
        type=["jpg", "jpeg", "png", "webp", "bmp"],
        accept_multiple_files=False,
    )
    if not uploaded:
        st.markdown(
            '<div class="sn-empty">Загрузите наземную фотографию. Модуль не сохраняет '
            "результаты в память проекта и не связан с DefectReport.</div>",
            unsafe_allow_html=True,
        )
        return

    path = _save_upload(uploaded)
    from PIL import Image

    image = Image.open(path).convert("RGB")
    st.caption(f"{uploaded.name} · {image.width}×{image.height}")

    if st.button("Запустить детекцию", type="primary"):
        detector = _detector(model_key, threshold)
        primary = _render_run(model_key, detector, path, image, max_objects)
        if compare:
            other = "yolos-small" if model_key == "yolos-tiny" else "yolos-tiny"
            st.divider()
            other_detector = _detector(other, threshold)
            secondary = _render_run(other, other_detector, path, image, max_objects)
            st.markdown("**Сравнение**")
            st.table(
                [
                    {
                        "модель": primary["model"]["model_id"],
                        "detections": len(primary["detections"]),
                        "latency_ms": primary["latency_ms"],
                        "RAM Δ MB": primary["ram_delta_mb"],
                    },
                    {
                        "модель": secondary["model"]["model_id"],
                        "detections": len(secondary["detections"]),
                        "latency_ms": secondary["latency_ms"],
                        "RAM Δ MB": secondary["ram_delta_mb"],
                    },
                ]
            )
            st.caption(
                "Сравнение на одном кадре — не benchmark качества. Для метрик нужен "
                "размеченный набор и precision/recall по классам."
            )

    st.markdown(
        """
<div class="sn-footer">
  <span>SIBERIA / NET · Detection Lab</span>
  <span>учебный модуль · без трекинга, лиц и геолокации</span>
</div>
""",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
