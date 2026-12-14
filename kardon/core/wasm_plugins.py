"""Ограниченное исполнение WASM-расширений.

WASM-модуль не получает сеть, файловую систему, окружение или системные
вызовы. Разрешён только экспорт ``memory`` и ``transform(len) -> len``:
вход лежит по смещению 1024, результат — с начала памяти.

Ограничения: размер входа, топливо Wasmtime (останавливает бесконечные
циклы), проверка экспортов и запрет импортов. Модуль компилируется один раз.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

MAX_INPUT = 96 * 1024
INPUT_OFFSET = 1024
FUEL = 40_000_000


def _wasmtime():
    import wasmtime

    return wasmtime


def run(module_path: Path, text: str) -> dict:
    data = (text or "").encode("utf-8")
    if len(data) > MAX_INPUT:
        raise ValueError(f"Документ больше {MAX_INPUT // 1024} КБ.")
    wasmtime = _wasmtime()
    path = Path(module_path)
    if not path.exists():
        raise FileNotFoundError("Файл WASM-расширения не найден.")
    config = wasmtime.Config()
    config.consume_fuel = True
    try:
        config.max_wasm_stack = 512 * 1024
    except AttributeError:
        pass
    engine = wasmtime.Engine(config)
    module = wasmtime.Module.from_file(engine, str(path))
    imports = list(module.imports)
    if imports:
        raise ValueError("WASM-расширение не должно импортировать функции.")
    store = wasmtime.Store(engine)
    store.set_fuel(FUEL)
    instance = wasmtime.Instance(store, module, [])
    exports = instance.exports(store)
    memory = exports.get("memory")
    transform = exports.get("transform")
    if memory is None or transform is None:
        raise ValueError("WASM-расширение должно экспортировать memory и transform.")
    pages = memory.size(store)
    if pages > 16:
        raise ValueError("WASM-расширение запрашивает больше 1 МБ памяти.")
    if len(data) + INPUT_OFFSET > pages * 65536:
        raise ValueError("Документ не помещается в память WASM-расширения.")
    memory.write(store, data, INPUT_OFFSET)
    try:
        length = int(transform(store, len(data)))
    except Exception as exc:  # noqa: BLE001 - trap/timeout from wasmtime
        raise ValueError(f"WASM-расширение остановлено: {exc}") from exc
    if length < 0 or length > pages * 65536:
        raise ValueError("WASM-расширение вернуло недопустимую длину.")
    output = bytes(memory.read(store, 0, length))
    return {
        "content": output.decode("utf-8", "replace"),
        "input_bytes": len(data),
        "output_bytes": len(output),
        "sha256": hashlib.sha256(output).hexdigest(),
        "pages": pages,
        "fuel": FUEL,
    }
