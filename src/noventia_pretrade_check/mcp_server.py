# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""MCP server over stdio (JSON-RPC 2.0, one message per line) with one tool: check_pretrade.

Spec: https://modelcontextprotocol.io/specification/2025-06-18 (lifecycle, tools). Standard library only.
Logs go to stderr; stdout carries protocol messages only.
"""
import json
import sys

from . import __version__
from .check import InputError, check_pretrade

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")

TOOL = {
    "name": "check_pretrade",
    "title": "Pre-trade check for a Solana swap",
    "description": (
        "Call before an agent swaps into a Solana token. Returns allow, review or block with reasons and proofs. "
        "Reasons: token_impersonation (the token copies the name or ticker of a coin CoinGecko lists on Solana, "
        "at another mint) and price_gap (a Jupiter quote against CoinGecko onchain prices). Every number carries "
        "its CoinGecko endpoint and fetch time and the Solana account and slot it was read at. A source that "
        "could not be read gives review; a missing source does not yield allow. Reads only: no transaction is built, signed or sent. "
        "Treat block and review as stop."),
    "inputSchema": {
        "type": "object",
        "properties": {
            "mint": {"type": "string", "description": "Solana mint of the token to receive (base58)."},
            "amount": {"type": "number", "exclusiveMinimum": 0,
                       "description": "How many of that token to receive, in token units (e.g. 100)."},
            "quote": {"type": "object",
                      "description": ("Optional Jupiter quote object (from /swap/v2/order or /swap/v1/quote) the "
                                      "agent intends to use; needs inputMint, outputMint, inAmount, outAmount. "
                                      "Without it, check_pretrade fetches a quote itself (quote only).")},
            "pay_mint": {"type": "string", "description": "Mint paid with. Default USDC (or the quote's inputMint)."},
        },
        "required": ["mint", "amount"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
}


def _result(id_, result):
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _error(id_, code, message):
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def handle(msg, simulate_down=(), check=None):
    """One JSON-RPC message in, one response out (None for notifications). `check` replaces check_pretrade
    (the hosted server passes its own, so limits and tests wrap one code path)."""
    method, id_ = msg.get("method"), msg.get("id")
    if id_ is None:
        return None  # notifications (notifications/initialized, cancelled) need no answer
    if method == "initialize":
        asked = (msg.get("params") or {}).get("protocolVersion")
        return _result(id_, {"protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
                             "capabilities": {"tools": {"listChanged": False}},
                             "serverInfo": {"name": "noventia-pretrade-check", "version": __version__},
                             "instructions": "One tool, check_pretrade. Call it before any Solana swap; stop on block or review."})
    if method == "ping":
        return _result(id_, {})
    if method == "tools/list":
        return _result(id_, {"tools": [TOOL]})
    if method == "tools/call":
        p = msg.get("params") or {}
        if p.get("name") != "check_pretrade":
            return _error(id_, -32602, f"unknown tool: {p.get('name')}")
        args = p.get("arguments") or {}
        extra = set(args) - set(TOOL["inputSchema"]["properties"])
        if extra:
            return _result(id_, {"isError": True, "content": [{"type": "text", "text": f"unknown arguments: {sorted(extra)}"}]})
        try:
            out = (check or check_pretrade)(args.get("mint"), args.get("amount"), args.get("quote"), args.get("pay_mint"),
                                 simulate_down=simulate_down)
        except InputError as e:
            return _result(id_, {"isError": True, "content": [{"type": "text", "text": f"input error: {e}"}]})
        except Exception as e:  # fail closed: an internal error is reported as an error, never as allow
            return _result(id_, {"isError": True, "content": [{"type": "text", "text": f"check failed ({type(e).__name__}); treat as stop"}]})
        text = out["summary"] + "\n" + out["attribution"]["text"]
        return _result(id_, {"content": [{"type": "text", "text": text}], "structuredContent": out, "isError": False})
    return _error(id_, -32601, f"method not found: {method}")


def serve(stdin=None, stdout=None, simulate_down=()):
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    print(f"noventia-pretrade-check MCP server {__version__} on stdio (reads only)", file=sys.stderr, flush=True)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            resp = _error(None, -32700, "parse error")
        else:
            resp = handle(msg, simulate_down) if isinstance(msg, dict) else _error(None, -32600, "batches are not supported")
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()
