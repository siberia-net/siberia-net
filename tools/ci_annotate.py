"""Превратить JUnit XML pytest в GitHub annotations.

CI сохраняет полный отчёт как артефакт, а этот скрипт выводит компактные
ошибки в интерфейс GitHub, чтобы причина падения была видна без скачивания логов.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

LIMIT = 1800


def main(path: str) -> int:
    report = Path(path)
    if not report.exists():
        print("::error::pytest did not produce a JUnit report")
        return 1
    root = ET.parse(report).getroot()
    failures = 0
    for case in root.iter("testcase"):
        problem = case.find("failure") or case.find("error")
        if problem is None:
            continue
        failures += 1
        file_name = case.get("file") or "tests"
        line = case.get("line") or "1"
        name = case.get("name") or "test"
        message = (problem.get("message") or problem.text or "failed").strip()
        message = message[:LIMIT].replace("\n", " ")
        message = message.replace("%", "%25").replace("\r", "%0D")
        print(f"::error file={file_name},line={line},title={name}::{message}")
    if failures:
        print(f"::error::{failures} test(s) failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "test-results.xml"))
