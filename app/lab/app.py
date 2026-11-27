"""SIBERIA / NET · Detection Lab — отдельный учебный модуль.

Standalone: streamlit run lab/app.py
Embedded: вызывается из ui/app.py как раздел «Обнаружение объектов».
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from lab.detector import MODELS, TARGET_CLASSES, load_detector  # noqa: E402
from ui import components, theme  # noqa: E402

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


def _render_run(label: str, detector, path: Path, image, max_objects: int = 20) -> dict:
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
    st.markdown(f"**Объектов: {total} · {result['latency_ms']} мс**")
    if total > len(visible):
        st.caption(f"Показано {len(visible)} из {total} по уверенности; порог можно изменить.")
    counts = result["counts"]
    summary = " · ".join(f"{name}: {n}" for name, n in counts.items() if n)
    if summary:
        st.caption(summary)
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
                    "уверенность": f"{d.confidence:.0%}",
                    "область": f"{d.x1:.0f},{d.y1:.0f} → {d.x2:.0f},{d.y2:.0f}",
                }
                for d in visible
            ],
            hide_index=True,
            use_container_width=True,
        )
        st.download_button(
            "Скачать размеченное фото",
            data=out.read_bytes(),
            file_name=f"SIBERIA-NET-objects-{path.stem}.jpg",
            mime="image/jpeg",
            key=f"dl_lab_{detector.model_key}_{path.stem}",
        )
    else:
        st.info("Объектов выбранных категорий не найдено.")
    with st.expander("Технические сведения", expanded=False):
        st.caption(
            f"Модель: {detector.model_id} · лицензия {detector.info()['license']} · "
            f"порог {detector.threshold} · RAM Δ {result['ram_delta_mb']} МБ · "
            f"файл {out}"
        )
    return result


def render(standalone: bool = False) -> None:
    if standalone:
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
    else:
        components.section("01", "Обнаружение объектов", "отдельный модуль · COCO")
    st.caption(
        "Категории: person, car, truck, bus, motorcycle, bicycle. Готовые модели "
        "Apache-2.0, реальные bounding boxes, без распознавания лиц, трекинга и геолокации. "
        "Результаты не попадают в архив, DefectReport или карту."
    )

    with st.expander("Настройки", expanded=False):
        c1, c2, c3, c4 = st.columns([1.3, 1, 1, 1])
        model_key = c1.selectbox(
            "Модель", list(MODELS), format_func=lambda x: f"{x} · {MODELS[x]}"
        )
        threshold = c2.slider("Порог уверенности", 0.05, 0.95, 0.50, 0.05)
        max_objects = c3.slider("Показать объектов", 5, 60, 20, 5)
        compare = c4.checkbox("Сравнить tiny и small", value=False)

    uploaded = st.file_uploader(
        "Фотография (jpg/png/webp)",
        type=["jpg", "jpeg", "png", "webp", "bmp"],
        accept_multiple_files=False,
        key="lab_uploader",
    )
    if not uploaded:
        components.empty(
            "Загрузите наземную фотографию. Модуль не сохраняет результаты в память "
            "проекта и не связан с DefectReport."
        )
    else:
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
                secondary = _render_run(
                    other, _detector(other, threshold), path, image, max_objects
                )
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

    if standalone:
        st.markdown(
            """
<div class="sn-footer">
  <span>SIBERIA / NET · Detection Lab</span>
  <span>учебный модуль · без трекинга, лиц и геолокации</span>
</div>
""",
            unsafe_allow_html=True,
        )


def main() -> None:
    st.set_page_config(page_title="SIBERIA / NET · Detection Lab", layout="wide")
    theme.inject()
    render(standalone=True)


if __name__ == "__main__":
    main()
