"""INVEXIA Market Data MCP Server backed by live FastAPI NSE/BSE endpoints."""
from __future__ import annotations

import json
import os
import sys
from typing import Any

import httpx

API_BASE = os.environ.get("INVEXIA_API_BASE", "http://localhost:8000/api/v1")

TOOL_SCHEMAS = [
    {
        "name": "get_quote",
        "description": "Get live NSE/BSE/INDEX quote and market session status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "exchange": {"type": "string", "enum": ["NSE", "BSE", "INDEX"], "default": "NSE"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_ohlcv",
        "description": "Get split-adjusted historical OHLCV candles from MySQL/live feed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "interval": {"type": "string", "enum": ["1m", "5m", "15m", "1h", "1d"], "default": "1d"},
                "period": {"type": "string", "default": "6mo"},
                "exchange": {"type": "string", "default": "NSE"},
            },
            "required": ["symbol"],
        },
    },
    {
        "name": "get_sentiment",
        "description": "Get live headline & momentum sentiment signal for an NSE/BSE symbol.",
        "inputSchema": {
            "type": "object",
            "properties": {"symbol": {"type": "string"}, "exchange": {"type": "string", "default": "NSE"}},
            "required": ["symbol"],
        },
    },
    {
        "name": "get_fundamentals",
        "description": "Get live fundamental valuation ratios for an NSE/BSE symbol.",
        "inputSchema": {
            "type": "object",
            "properties": {"symbol": {"type": "string"}, "exchange": {"type": "string", "default": "NSE"}},
            "required": ["symbol"],
        },
    },
    {
        "name": "search_symbols",
        "description": "Search live NSE/BSE equities.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
]


def _get(path: str, params: dict | None = None) -> Any:
    with httpx.Client(base_url=API_BASE, timeout=15) as client:
        r = client.get(path, params=params)
        r.raise_for_status()
        return r.json()


def handle_tool(name: str, args: dict) -> Any:
    ex = args.get("exchange", "NSE")
    if name == "get_quote":
        return _get(f"/stocks/{args['symbol']}/quote", params={"exchange": ex})
    if name == "get_ohlcv":
        return _get(
            f"/charts/{args['symbol']}/ohlcv",
            params={"interval": args.get("interval", "1d"), "period": args.get("period", "6mo"), "exchange": ex},
        )
    if name == "get_sentiment":
        return _get(f"/analytics/{args['symbol']}/sentiment", params={"exchange": ex})
    if name == "get_fundamentals":
        return _get(f"/analytics/{args['symbol']}/fundamentals", params={"exchange": ex})
    if name == "search_symbols":
        return _get("/stocks/search", params={"q": args["query"], "limit": 10})
    raise ValueError(f"Unknown tool: {name!r}")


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
