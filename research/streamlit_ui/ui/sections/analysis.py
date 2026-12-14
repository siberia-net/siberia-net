"""Анализ фотографии: загрузка, вывод моделей и отчёт."""

from __future__ import annotations

import hashlib
from pathlib import Path

import streamlit as st

from kardon.core.schemas import FrameAnalysis
from research.streamlit_ui.ui import components
from kardon.vision import model_registry
from kardon.vision.pipeline import analyze_image, reset_model_cache

ROOT = Path(__file__).resolve().parents[4]
UPLOAD_DIR = ROOT / "data" / "uploads"


def _persist(uploaded) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    data = uploaded.getvalue()
    digest = hashlib.sha256(data).hexdigest()[:12]
    suffix = Path(uploaded.name).suffix.lower() or ".jpg"
    path = UPLOAD_DIR / f"{Path(uploaded.name).stem[:40]}_{digest}{suffix}"
    path.write_bytes(data)
    return path


def _run(
    files,
    threshold: float,
    source_id: str,
    reuse: bool,
    model_id: str,
    use_fire_smoke: bool,
    use_fire_detector: bool,
    use_semantic_vegetation: bool,
) -> None:
    from kardon.core import storage
    from kardon.vision.pipeline import analysis_config_key

    key = analysis_config_key(
        threshold=threshold,
        use_fire_smoke=use_fire_smoke,
        use_fire_detector=use_fire_detector,
        model_id=model_id,
    )
    results: list[dict] = []
    errors: list[str] = []
    notes: list[str] = []
    progress = st.progress(0.0)
    for index, uploaded in enumerate(files):
        try:
            path = _persist(uploaded)
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            existing = storage.find_by_sha(sha, analysis_key=key) if reuse else None
            if existing is not None:
                results.append(existing.to_dict())
                notes.append(f"{uploaded.name}: открыт сохранённый результат")
            else:
                analysis = analyze_image(
                    path,
                    source_id=source_id,
                    threshold=threshold,
                    model_id=model_id,
                    use_fire_smoke=use_fire_smoke,
                    use_fire_detector=use_fire_detector,
                    use_semantic_vegetation=use_semantic_vegetation,
                )
                results.append(analysis.to_dict())
        except Exception as exc:
            errors.append(f"{uploaded.name}: {exc}")
        progress.progress((index + 1) / len(files))
    st.session_state["analysis_results"] = results
    st.session_state["analysis_errors"] = errors
    st.session_state["analysis_notes"] = notes
    st.rerun()


def render() -> None:
    components.section("01", "Фотография", "JPG · PNG · WebP · TIFF")
    files = st.file_uploader(
        "Фотография",
        type=["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"],
        accept_multiple_files=True,
        key="analysis_uploader",
        label_visibility="collapsed",
    )

    try:
        models = model_registry.available_models(task="binary_image_classification")
        default_id = model_registry.default_model_id()
        registry = model_registry.load_registry()
        fs_entry = model_registry.get_model(registry.get("default_fire_smoke_model_id"))
        fs_available = model_registry.weights_present(fs_entry)
    except model_registry.RegistryError:
        models, default_id, fs_entry, fs_available = [], "pyronear/rexnet1_0x", None, False

    model_id = default_id
    threshold = 0.50
    use_fire_smoke = fs_available
    reuse = True
    source_id = "offline-frame"
    detector_available = any(
        (ROOT / "models" / name).exists()
        for name in ("fire_smoke_retinanet.onnx", "fire_smoke_fasterrcnn.onnx")
    )
    segmentation_available = (ROOT / "models" / "dpt_large_ade20k.onnx").exists()
    use_fire_detector = detector_available
    use_semantic_vegetation = False
    with st.expander("Параметры анализа", expanded=False):
        if models:
            by_id = {m["model_id"]: m for m in models}
            ids = list(by_id)
            default_index = ids.index(default_id) if default_id in ids else 0
            model_id = st.selectbox(
                "Модель",
                ids,
                index=default_index,
                format_func=lambda x: f"{by_id[x]['architecture']}",
            )
        threshold = st.slider("Порог пожарной модели", 0.05, 0.95, 0.50, 0.05)
        use_fire_smoke = st.checkbox(
            "Различать огонь и дым",
            value=fs_available,
            disabled=not fs_available,
            help="Независимая 4-class модель. При неуверенности результат будет «нужна проверка».",
        )
        use_fire_detector = st.checkbox(
            "Рамки огня и дыма",
            value=detector_available,
            disabled=not detector_available,
            help=(
                "Учебный детектор, обученный на D-Fire. Рамки — предположение модели, "
                "а не подтверждённый очаг."
            ),
        )
        use_semantic_vegetation = st.checkbox(
            "Семантическая маска растительности",
            value=False,
            disabled=not segmentation_available,
            help=(
                "Семантическая сегментация DPT-Large (ADE20K). Медленнее обычного анализа; "
                "результат — доля растительности, не NDVI и не диагноз."
            ),
        )
        reuse = st.checkbox("Не анализировать повторно", value=True)
        source_id = st.text_input("Источник", "offline-frame")

    if st.button("Проанализировать", type="primary", disabled=not files):
        _run(
            files,
            threshold,
            source_id,
            reuse,
            model_id,
            use_fire_smoke,
            use_fire_detector,
            use_semantic_vegetation,
        )
    st.caption(
        "Анализ выполняется на этом компьютере. Классификатор оценивает кадр целиком, "
        "рамки строит отдельный детектор. При низкой уверенности нужна ручная проверка."
    )

    if files and not st.session_state.get("analysis_results"):
        previews = st.columns(min(4, len(files)))
        for index, uploaded in enumerate(files[:4]):
            with previews[index]:
                st.image(uploaded, caption=uploaded.name, width="stretch", alt=f"Фотография {uploaded.name}")

    for note in st.session_state.get("analysis_notes") or []:
        st.caption(note)
    for error in st.session_state.get("analysis_errors") or []:
        st.error(error)

    raw = st.session_state.get("analysis_results") or []
    if not raw:
        components.section("02", "Результат", "файлы не загружены")
        components.empty("<b>Загрузите фотографию</b> и нажмите «Проанализировать». Поддерживаются JPG, PNG, WebP и TIFF.")
        return

    components.section("02", "Результат", f"файлов: {len(raw)}")
    for index, item in enumerate(raw):
        analysis = FrameAnalysis.from_dict(item)
        with st.container():
            components.analysis_detail(analysis, key=f"run_{index}")
        st.write("")

    b1, b2 = st.columns([1, 4])
    if b1.button("Очистить"):
        st.session_state.pop("analysis_results", None)
        st.session_state.pop("analysis_errors", None)
        st.session_state.pop("analysis_notes", None)
        reset_model_cache()
        st.rerun()
    b2.caption("Результаты сохранены в архиве. PDF и JSON доступны в карточке результата.")
