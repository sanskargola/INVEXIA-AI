"""INVEXIA Portfolio MCP Server backed by atomic MySQL 8 Paper Broker endpoints."""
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
        "name": "get_summary",
        "description": "Get virtual cash, reserved margin, equity, open positions, and open orders.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "place_order",
        "description": "Place a MARKET or LIMIT paper order against live NSE/BSE quotes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "side": {"type": "string", "enum": ["BUY", "SELL"]},
                "quantity": {"type": "integer", "minimum": 1},
                "order_type": {"type": "string", "enum": ["MARKET", "LIMIT"], "default": "MARKET"},
                "product_type": {"type": "string", "enum": ["CNC", "MIS"], "default": "CNC"},
                "limit_price": {"type": "number"},
            },
            "required": ["symbol", "side", "quantity"],
        },
    },
    {
        "name": "get_orders",
        "description": "List recent orders.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "cancel_order",
        "description": "Cancel an OPEN order by ID and release held balance.",
        "inputSchema": {
            "type": "object",
            "properties": {"order_id": {"type": "integer"}},
            "required": ["order_id"],
        },
    },
]


def _client() -> httpx.Client:
    headers = {"Authorization": f"Bearer {_TOKEN}"} if _TOKEN else {}
    return httpx.Client(base_url=API_BASE, headers=headers, timeout=15)


def handle_tool(name: str, args: dict) -> Any:
    with _client() as client:
        if name == "get_summary":
            r = client.get("/paper/summary")
        elif name == "place_order":
            r = client.post(
                "/paper/orders",
                json={
                    "symbol": args["symbol"].upper(),
                    "exchange": args.get("exchange", "NSE"),
                    "side": args["side"].upper(),
                    "quantity": args["quantity"],
                    "order_type": args.get("order_type", "MARKET").upper(),
                    "product_type": args.get("product_type", "CNC").upper(),
                    "limit_price": args.get("limit_price"),
                },
            )
        elif name == "get_orders":
            r = client.get("/paper/orders")
        elif name == "cancel_order":
            r = client.post(f"/paper/orders/{args['order_id']}/cancel")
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
