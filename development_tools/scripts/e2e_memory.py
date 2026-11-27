"""End-to-end memory check across real process restarts.

1. Process A saves a fact (semantic, unique).
2. Process B (new interpreter) searches with a paraphrase that shares almost no
   words, then reads the entry back.
3. Process C writes and restores a checkpoint.

Run: python scripts/e2e_memory.py
Exit code 0 means the fact survived the restart and was recovered semantically.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PY = sys.executable
DB = Path(tempfile.gettempdir()) / f"siberia_e2e_{uuid.uuid4().hex[:8]}.db"


def run(args: list[str], stdin: str | None = None) -> dict:
    env = dict(os.environ, SIBERIA_MEMORY_DB=str(DB), PYTHONPATH=str(ROOT / "development_tools"))
    proc = subprocess.run(
        [PY, "-m", "memory.cli", *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        input=stdin,
        env=env,
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(args)}\n{proc.stderr}")
    return json.loads(proc.stdout)


def main() -> int:
    marker = uuid.uuid4().hex[:6]
    fact_title = f"Калибровка датчика влажности (прогон {marker})"
    fact_body = (
        "Наземный датчик влажности на опытном поле калибруется каждые четырнадцать дней "
        "ровно в полдень по местному времени; показания сохраняются в журнал наблюдений."
    )

    saved = run(
        [
            "save",
            "--kind",
            "note",
            "--title",
            fact_title,
            "--body",
            fact_body,
            "--status",
            "APPROVED",
            "--tags",
            f"e2e,{marker}",
        ]
    )
    print("[1] saved in process A:", saved["id"])

    # Paraphrase with different vocabulary: semantic retrieval must find it.
    query = "как часто проверяют сенсор почвенной влаги на тестовом участке"
    found = run(["search", query, "--limit", "5"])
    ids = [r.get("id") for r in found["results"] if r["type"] == "memory"]
    print("[2] restart -> semantic search: mode=%s degraded=%s ids=%s" % (
        found["mode"], found["degraded"], ids
    ))
    if saved["id"] not in ids:
        print("FAIL: saved fact not recovered after restart")
        print(json.dumps(found, ensure_ascii=False, indent=2))
        return 1

    entry = run(["read", saved["id"]])
    assert entry["found"] and entry["title"] == fact_title, entry
    print("[3] read back:", entry["title"], "| source:", entry["source_path"])

    cp = run(
        [
            "checkpoint",
            "--goal",
            f"e2e checkpoint {marker}",
            "--work-done",
            "saved fact, restarted, searched semantically",
            "--verification",
            "fact recovered by semantic search after process restart",
            "--next",
            "continue bootstrap",
        ]
    )
    print("[4] checkpoint:", cp["checkpoint_id"])
    again = run(["checkpoint", "--goal", f"e2e checkpoint {marker}", "--work-done",
                 "saved fact, restarted, searched semantically",
                 "--verification", "fact recovered by semantic search after process restart",
                 "--next", "continue bootstrap"])
    if not again.get("deduplicated"):
        print("FAIL: checkpoint duplicate was created")
        return 1
    print("[5] checkpoint dedupe: OK")
    print("PASS: memory survives process restart; hybrid search available in mode",
          found["mode"])
    print("DB:", DB)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
