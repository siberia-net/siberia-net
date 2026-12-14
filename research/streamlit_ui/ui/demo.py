"""Демонстрационные метки карты. Не являются данными наблюдения."""

from __future__ import annotations

STATUS_META = {
    "active": ("Активен", "green"),
    "charging": ("Зарядка", "amber"),
    "failed": ("Отказ", "red"),
    "compromised": ("Компрометация", "red"),
}

MARKERS = [
    {"id": "DEMO-01", "area": "Участок 1", "lat": 56.488, "lon": 84.948, "status": "active"},
    {"id": "DEMO-02", "area": "Участок 2", "lat": 56.842, "lon": 86.231, "status": "charging"},
    {"id": "DEMO-03", "area": "Участок 3", "lat": 58.313, "lon": 82.908, "status": "failed"},
    {"id": "DEMO-04", "area": "Участок 4", "lat": 57.012, "lon": 79.672, "status": "compromised"},
    {"id": "DEMO-05", "area": "Участок 5", "lat": 58.695, "lon": 81.512, "status": "active"},
]
