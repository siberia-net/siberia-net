"""Анализ изображений: загрузка, inference, сравнение, сохранение в архив."""

from __future__ import annotations

import hashlib
from pathlib import Path

import streamlit as st

from schemas import FrameAnalysis
from ui import components
from vision import model_registry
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


def _run(
    files, threshold: float, source_id: str, reuse: bool, model_id: str, use_fire_smoke: bool
) -> None:
    import storage
    from vision.pipeline import analysis_config_key

    key = analysis_config_key(
        threshold=threshold, use_fire_smoke=use_fire_smoke, model_id=model_id
    )
    results: list[dict] = []
    errors: list[str] = []
    notes: list[str] = []
    progress = st.progress(0.0)
    for index, uploaded in enumerate(files):
        try:
            path = _persist(uploaded)
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            existing = (
                storage.find_by_sha(sha, analysis_key=key)
                if reuse
                else None
            )
            if existing is not None:
                results.append(existing.to_dict())
                notes.append(
                    f"{uploaded.name}: использован существующий результат "
                    f"{existing.analysis_id} ({existing.model.architecture or existing.model.model_id})"
                )
            else:
                analysis = analyze_image(
                    path,
                    source_id=source_id,
                    threshold=threshold,
                    model_id=model_id,
                    use_fire_smoke=use_fire_smoke,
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
    components.section("01", "Загрузка кадров", "jpg · png · webp · tif")
    files = st.file_uploader(
        "Перетащите изображения",
        type=["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"],
        accept_multiple_files=True,
        key="analysis_uploader",
        label_visibility="collapsed",
    )

    try:
        models = model_registry.available_models(task="binary_image_classification")
        default_id = model_registry.default_model_id()
    except model_registry.RegistryError:
        models = []
        default_id = "pyronear/rexnet1_0x"
    model_id = default_id
    if models:
        by_id = {m["model_id"]: m for m in models}
        ids = list(by_id)
        default_index = ids.index(default_id) if default_id in ids else 0
        model_id = st.selectbox(
            "Модель анализа",
            ids,
            index=default_index,
            format_func=lambda x: (
                f"{by_id[x]['architecture']}  ·  {by_id[x]['verification_status']}  ·  "
                f"{by_id[x]['size_bytes'] / 1_048_576:.1f} MB"
            ),
        )
        entry = by_id[model_id]
        st.caption(
            f"{model_id} · версия {entry.get('version', '—')} · "
            f"лицензия {entry.get('weights_license', '—')}"
        )
        bench = entry.get("benchmark_results") or {}
        if bench.get("openfire") and bench.get("aerial"):
            st.caption(
                f"Smoke benchmark: OpenFire F1 {bench['openfire']['f1']:.3f} · "
                f"аэро F1 {bench['aerial']['f1']:.3f}. Не промышленная валидация."
            )
    else:
        st.warning("Нет локальных весов. Запустите: python scripts/fetch_model.py --all")

    c1, c2, c3 = st.columns([1.2, 1.2, 1])
    threshold = c1.slider("Порог вероятности", 0.05, 0.95, 0.50, 0.05)
    source_id = c2.text_input("Метка источника", "offline-frame")
    reuse = st.checkbox(
        "Не анализировать повторно тот же кадр, модели и пороги",
        value=True,
        help="Если результат уже есть в архиве для этой конфигурации, будет открыт он без нового inference.",
    )
    try:
        registry = model_registry.load_registry()
        fs_entry = model_registry.get_model(registry.get("default_fire_smoke_model_id"))
        fs_available = model_registry.weights_present(fs_entry)
    except model_registry.RegistryError:
        fs_entry = None
        fs_available = False
    use_fire_smoke = st.checkbox(
        "4-class огонь/дым"
        + (f" ({fs_entry['architecture']})" if fs_entry else ""),
        value=fs_available,
        disabled=not fs_available,
        help=(
            "Независимая ViT-модель: none/fire/smoke/fire_and_smoke. "
            "При низкой уверенности или расхождении с wildfire-моделью результат будет uncertain."
        ),
    )
    if fs_entry:
        fs_bench = (fs_entry.get("benchmark_results") or {}).get("dfire_4class") or {}
        st.caption(
            f"{fs_entry['model_id']} · v{fs_entry.get('version', '—')} · "
            f"smoke benchmark macro F1 {fs_bench.get('macro_f1', '—')} · "
            f"лицензия {fs_entry.get('weights_license', '—')}"
        )
    c3.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    if c3.button("Запустить анализ", type="primary", disabled=not files):
        _run(files, threshold, source_id, reuse, model_id, use_fire_smoke)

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
