"""Единый источник версии KARDON.

Меняйте версию только здесь и синхронизируйте упаковку командой
``python tools/sync_version.py``. Тест ``tests/test_version.py`` проверяет,
что frontend, Cargo, Tauri и установщик используют одно значение.
"""

from __future__ import annotations

__version__ = "2.0.0-rc.2"
