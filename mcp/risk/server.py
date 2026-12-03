"""INVEXIA Risk MCP Server backed by live parametric VaR & exposure endpoints."""
from __future__ import annotations

import json
import os
import sys
from typing import Any

import httpx

API_BASE = os.environ.get("INVEXIA_API_BASE", "http://localhost:8000/api/v1")
_TOKEN: str | None = os.environ.get("INVEXIA_API_TOKEN")

TOOL_SCHEMAS = [
    {
        "name": "get_risk_summary",
        "description": "Get live 95%/99% parametric 1D VaR, drawdown, cash buffer, and position concentration.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "kill_all_algos",
        "description": "Trigger immediate emergency kill-switch across all active algo deployments.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _client() -> httpx.Client:
    headers = {"Authorization": f"Bearer {_TOKEN}"} if _TOKEN else {}
    return httpx.Client(base_url=API_BASE, headers=headers, timeout=15)


def handle_tool(name: str, _args: dict) -> Any:
    with _client() as client:
        if name == "get_risk_summary":
            r = client.get("/paper/risk")
        elif name == "kill_all_algos":
            r = client.post("/algo/deployments/kill-all")
        else:
            raise ValueError(f"Unknown tool: {name!r}")
        r.raise_for_status()
        return r.json()


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        req_id = req.get("id")
        method = req.get("method", "")
        if method == "tools/list":
            res = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOL_SCHEMAS}}
        elif method == "tools/call":
            p = req.get("params", {})
            out = handle_tool(p.get("name", ""), p.get("arguments", {}))
            res = {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(out, indent=2)}]}}
        else:
            res = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not supported: {method}"}}
        sys.stdout.write(json.dumps(res) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
