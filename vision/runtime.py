"""Выбор провайдера ONNX Runtime с корректным CPU fallback.

Если установлен onnxruntime-gpu и CUDA/cuDNN доступны, используется
CUDAExecutionProvider; иначе — CPUExecutionProvider. Модели не загружаются
одновременно: каждая сессия создаётся лениво.
"""

from __future__ import annotations


def onnx_providers() -> list[str]:
    try:
        import onnxruntime as ort
    except ImportError:
        return ["CPUExecutionProvider"]
    available = set(ort.get_available_providers())
    providers = []
    if "CUDAExecutionProvider" in available:
        providers.append("CUDAExecutionProvider")
    providers.append("CPUExecutionProvider")
    return providers


def describe_runtime() -> dict:
    try:
        import onnxruntime as ort

        available = ort.get_available_providers()
    except ImportError:
        available = []
    return {
        "onnx_providers": onnx_providers(),
        "onnx_available": available,
        "gpu": "CUDAExecutionProvider" in available,
    }
