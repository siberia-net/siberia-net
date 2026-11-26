"""Анализ изображений: загрузка, inference, сравнение, сохранение в архив."""

from __future__ import annotations

import hashlib
from pathlib import Path

import streamlit as st

from schemas import FrameAnalysis
from ui import components
from vision.pipeline import analyze_image, reset_model_cache

ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = ROOT / "data" / "uploads"


def _persist(uploaded) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    data = uploaded.getvalue()
    digest = hashlib.sha256(data).hexdigest()[:12]
    suffix = Path(uploaded.name).suffix.lower() or ".jpg"
    path = UPLOAD_DIR / f"{Path(uploaded.name).stem[:40]}_{digest}{suffix}"
    path.write_bytes(data)
    return path


def _run(files, threshold: float, source_id: str, reuse: bool) -> None:
    import storage

    results: list[dict] = []
    errors: list[str] = []
    notes: list[str] = []
    progress = st.progress(0.0)
    for index, uploaded in enumerate(files):
        try:
            path = _persist(uploaded)
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            existing = storage.find_by_sha(sha, threshold=threshold) if reuse else None
            if existing is not None:
                results.append(existing.to_dict())
                notes.append(f"{uploaded.name}: использован существующий результат {existing.analysis_id}")
            else:
                analysis = analyze_image(path, source_id=source_id, threshold=threshold)
                results.append(analysis.to_dict())
        except Exception as exc:
            errors.append(f"{uploaded.name}: {exc}")
        progress.progress((index + 1) / len(files))
    st.session_state["analysis_results"] = results
    st.session_state["analysis_errors"] = errors
    st.session_state["analysis_notes"] = notes
    st.rerun()


def render() -> None:
    components.section("01", "Загрузка кадров", "jpg · png · webp · tif")
    files = st.file_uploader(
        "Перетащите изображения",
        type=["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"],
        accept_multiple_files=True,
        key="analysis_uploader",
        label_visibility="collapsed",
    )
    c1, c2, c3 = st.columns([1.2, 1.2, 1])
    threshold = c1.slider("Порог вероятности", 0.05, 0.95, 0.50, 0.05)
    source_id = c2.text_input("Метка источника", "offline-frame")
    reuse = st.checkbox(
        "Не анализировать повторно тот же кадр с тем же порогом",
        value=True,
        help="Если результат уже есть в архиве, будет открыт он без нового inference.",
    )
    c3.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if c3.button("Запустить анализ", type="primary", disabled=not files):
        _run(files, threshold, source_id, reuse)

    if files and not st.session_state.get("analysis_results"):
        st.caption(f"Выбрано файлов: {len(files)}")
        previews = st.columns(min(4, len(files)))
        for index, uploaded in enumerate(files[:4]):
            with previews[index]:
                st.image(uploaded, caption=uploaded.name, use_container_width=True)

    errors = st.session_state.get("analysis_errors") or []
    for note in st.session_state.get("analysis_notes") or []:
        st.caption(note)
    for error in errors:
        st.error(error)

    raw = st.session_state.get("analysis_results") or []
    if not raw:
        components.section("02", "Результат", "ожидание запуска")
        components.empty(
            "Загрузите кадр и запустите анализ. Результат сохранится в архив, "
            "PDF и JSON будут доступны сразу."
        )
        st.caption(
            "Модель классифицирует весь кадр. Локализация очага (bbox) в текущем "
            "контуре отсутствует — это ограничение зафиксировано в docs/REQUIREMENTS.md."
        )
        return

    components.section("02", "Результаты текущего запуска", f"{len(raw)} шт.")
    for index, item in enumerate(raw):
        analysis = FrameAnalysis.from_dict(item)
        with st.container(border=True):
            components.analysis_detail(analysis, key=f"run_{index}")
        st.write("")

    b1, b2 = st.columns([1, 4])
    if b1.button("Очистить результаты"):
        st.session_state.pop("analysis_results", None)
        st.session_state.pop("analysis_errors", None)
        st.session_state.pop("analysis_notes", None)
        reset_model_cache()
        st.rerun()
    b2.caption(
        "Все результаты уже сохранены в data/results.db и доступны в разделах "
        "«Архив» и «Отчёты»."
    )
