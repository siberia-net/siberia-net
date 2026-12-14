"""Optional local Ollama assistant. It never calls a cloud model."""

from __future__ import annotations

import os
import threading
import time

import httpx

from kardon.core import evidence

BASE = os.environ.get("KARDON_OLLAMA_URL", "http://127.0.0.1:11434")
PREFERRED = ("qwen3:4b", "qwen2.5-coder:3b", "qwen2.5:3b", "llama3.2:3b")
_CACHE: dict = {"at": 0.0, "status": None}
_LOCK = threading.Lock()


def status() -> dict:
    now = time.monotonic()
    with _LOCK:
        if _CACHE["status"] and now - _CACHE["at"] < 8:
            return _CACHE["status"]
    try:
        response = httpx.get(f"{BASE}/api/tags", timeout=2.5)
        response.raise_for_status()
        models = [entry.get("name", "") for entry in response.json().get("models", [])]
        selected = os.environ.get("KARDON_OLLAMA_MODEL", "")
        if selected not in models:
            selected = next((name for name in PREFERRED if name in models), models[0] if models else "")
        data = {"available": bool(models), "models": models, "model": selected, "url": BASE}
    except Exception as exc:  # noqa: BLE001
        data = {"available": False, "models": [], "model": "", "url": BASE, "error": str(exc)[:120]}
    with _LOCK:
        _CACHE.update({"at": now, "status": data})
    return data


def _fallback(question: str, context: str) -> str:
    lowered = question.lower()
    if "подпис" in lowered or "отчёт" in lowered:
        return (
            "Отчёт подписывается локальным ключом Ed25519. Проверка подписи доступна "
            "в карточке отчёта; если PDF изменился, проверка вернёт ошибку. Ключ хранится "
            "в профиле приложения и не покидает компьютер."
        )
    if "модел" in lowered or "точн" in lowered:
        return (
            "Результат модели — не операционное заключение. Смотрите на версию и SHA-256 "
            "модели, качество кадра, порог и список ограничений в паспорте снимка. "
            "Слабый дым, ночь и блики остаются типичными источниками ошибок."
        )
    return (
        "Локальный помощник Ollama недоступен, поэтому ниже — краткая справка без "
        "генерации. Откройте паспорт снимка: там есть модель, порог, качество кадра, "
        "решения проверки и цепочка аудита. Контекст: " + context[:700]
    )


def ask(question: str, context: str = "", model: str | None = None) -> dict:
    question = (question or "").strip()[:1200]
    if not question:
        return {"ok": False, "answer": "Задайте вопрос.", "source": "local"}
    state = status()
    if not state["available"]:
        return {"ok": False, "answer": _fallback(question, context), "source": "fallback"}
    selected = model or state["model"]
    prompt = (
        "Ты локальный помощник проекта KARDON. Отвечай по-русски, кратко и по делу. "
        "Не выдумывай числа, не обещай точность моделей и не давай команд управления "
        "аппаратами. Если данных нет, так и скажи.\n\n"
        f"Контекст проекта:\n{context[:6000]}\n\nВопрос: {question}"
    )
    try:
        response = httpx.post(
            f"{BASE}/api/generate",
            json={
                "model": selected,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.2, "num_predict": 420},
            },
            timeout=75,
        )
        response.raise_for_status()
        answer = (response.json().get("response") or "").strip()
        if not answer:
            return {"ok": False, "answer": _fallback(question, context), "source": "fallback"}
        return {"ok": True, "answer": answer, "source": "ollama", "model": selected}
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "answer": _fallback(question, context),
            "source": "fallback",
            "error": str(exc)[:160],
        }


def explain_analysis(analysis_id: str) -> dict:
    data = evidence.passport(analysis_id)
    if data is None:
        return {"ok": False, "answer": "Анализ не найден.", "source": "local"}
    context = (
        f"Снимок {analysis_id}. Категория: {data.get('category')}, "
        f"уверенность: {data.get('confidence')}, статус: {data.get('status')}. "
        f"Модель: {data.get('model')}. Качество: {data.get('quality')}. "
        "Ограничения: " + "; ".join(data.get("limitations") or [])[:1800]
    )
    return ask("Объясни результат и что важно проверить человеку.", context)
