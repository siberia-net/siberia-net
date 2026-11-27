"""MCP protocol smoke test: start the server over stdio, list and call tools.

Run: python scripts/mcp_smoke.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parents[2]
PY = ROOT / ".venv" / "Scripts" / "python.exe"
if not PY.exists():
    PY = Path(sys.executable)
DB = Path(tempfile.gettempdir()) / f"siberia_mcp_{uuid.uuid4().hex[:8]}.db"

REQUIRED = {
    "project_memory_search",
    "project_memory_read",
    "project_memory_save",
    "project_memory_status",
    "project_memory_checkpoint",
    "project_memory_reindex",
    "project_code_search",
}


def _text(result) -> str:
    parts = []
    for item in getattr(result, "content", []) or []:
        if getattr(item, "type", None) == "text":
            parts.append(item.text)
    return "\n".join(parts)


async def main() -> int:
    env = dict(os.environ, SIBERIA_MEMORY_DB=str(DB), PYTHONPATH=str(ROOT / "development_tools"))
    params = StdioServerParameters(
        command=str(PY), args=["-m", "memory.server"], cwd=str(ROOT), env=env
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            info = getattr(init, "server_info", None) or getattr(init, "serverInfo", None)
            print("server:", info.name, info.version)

            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            print("tools:", sorted(names))
            missing = REQUIRED - names
            if missing:
                print("FAIL: missing tools:", missing)
                return 1

            saved = json.loads(
                _text(
                    await session.call_tool(
                        "project_memory_save",
                        {
                            "kind": "decision",
                            "title": "MCP smoke decision",
                            "body": "MCP stdio transport stores and returns decisions.",
                            "status": "APPROVED",
                            "tags": "mcp,smoke",
                        },
                    )
                )
            )
            print("save:", saved["id"], "degraded=", saved["degraded"])

            found = json.loads(
                _text(
                    await session.call_tool(
                        "project_memory_search",
                        {"query": "stdio transport decision", "limit": 3},
                    )
                )
            )
            ids = [r.get("id") for r in found["results"] if r["type"] == "memory"]
            print("search:", found["mode"], "degraded=", found["degraded"], "ids=", ids)
            if saved["id"] not in ids:
                print("FAIL: save -> search round trip failed")
                return 1

            status = json.loads(_text(await session.call_tool("project_memory_status", {})))
            print("status: entries=", status["entries"], "ollama=", status["ollama"]["healthy"])

            idx = json.loads(
                _text(
                    await session.call_tool(
                        "project_memory_reindex", {"paths": ["memory/search.py"]}
                    )
                )
            )
            print("reindex:", idx["chunks"], "chunks, degraded=", idx["degraded"])

            code = json.loads(
                _text(
                    await session.call_tool(
                        "project_code_search",
                        {"query": "hybrid retrieval reciprocal rank fusion", "limit": 3},
                    )
                )
            )
            print("code search results:", code["count"])
            if code["count"] == 0:
                print("FAIL: code index is empty; run memory index first")
                return 1

            cp = json.loads(
                _text(
                    await session.call_tool(
                        "project_memory_checkpoint",
                        {
                            "goal": "mcp smoke",
                            "work_done": "protocol handshake, save, search, code search",
                            "next_step": "wire into opencode project config",
                            "verification": "all MCP calls returned expected data",
                        },
                    )
                )
            )
            print("checkpoint:", cp["checkpoint_id"])
    print("PASS: MCP stdio server works; db:", DB)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
