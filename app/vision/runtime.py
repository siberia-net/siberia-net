"""Выбор провайдера ONNX Runtime с корректным CPU fallback.

Если установлен onnxruntime-gpu и CUDA/cuDNN доступны, используется
CUDAExecutionProvider; иначе — CPUExecutionProvider. Модели не загружаются
одновременно: каждая сессия создаётся лениво.

GPU можно принудительно отключить: KARDON_DEVICE=cpu (старое SIBERIA_DEVICE поддерживается).
"""

from __future__ import annotations

import os

_preloaded = False


def _preload_gpu_dlls() -> None:
    """Windows: подхватить CUDA/cuDNN из pip-пакетов nvidia-* (без правки PATH)."""
    global _preloaded
    if _preloaded:
        return
    _preloaded = True
    try:
        import onnxruntime as ort

        preload = getattr(ort, "preload_dlls", None)
        if callable(preload):
            preload()
    except Exception:
        # Нет nvidia-пакетов или другая ОС — ORT просто останется на CPU.
        pass


def onnx_providers() -> list[str]:
    device = os.environ.get("KARDON_DEVICE") or os.environ.get("SIBERIA_DEVICE", "")
    if device.lower() == "cpu":
        return ["CPUExecutionProvider"]
    try:
        import onnxruntime as ort
    except ImportError:
        return ["CPUExecutionProvider"]
    _preload_gpu_dlls()
    available = set(ort.get_available_providers())
    providers = []
    if "CUDAExecutionProvider" in available:
        providers.append("CUDAExecutionProvider")
    if "DmlExecutionProvider" in available:
        providers.append("DmlExecutionProvider")
    providers.append("CPUExecutionProvider")
    return providers


def runtime_label(session) -> str:
    """Фактический провайдер сессии: cuda/dml/cpu (не обещание, а факт)."""
    try:
        active = session.get_providers()
    except Exception:
        return "onnxruntime-unknown"
    if "CUDAExecutionProvider" in active:
        return "onnxruntime-cuda"
    if "DmlExecutionProvider" in active:
        return "onnxruntime-directml"
    return "onnxruntime-cpu"


def describe_runtime() -> dict:
    try:
        import onnxruntime as ort

        _preload_gpu_dlls()
        available = ort.get_available_providers()
    except ImportError:
        available = []
    return {
        "onnx_providers": onnx_providers(),
        "onnx_available": available,
        "gpu": "CUDAExecutionProvider" in available,
    }
