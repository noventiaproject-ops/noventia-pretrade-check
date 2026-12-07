#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Noventia
"""Calls the check_pretrade MCP server through the official MCP Python SDK (pip install mcp), to show that a
standard MCP client can list and call the tool. Optional: the package itself does not need the SDK.

    pip install mcp
    python scripts/mcp_sdk_client.py HBiHPHC6JFCE3cfCrERiFnJUVTzGErhZm9RmsTtzDJUb 100
"""
import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

def g(obj, *names):
    """Field by name across SDK versions (camelCase in 1.x, snake_case in 2.x)."""
    for n in names:
        if hasattr(obj, n):
            return getattr(obj, n)
    return None


SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")


async def main(mint, amount):
    params = StdioServerParameters(command=sys.executable, args=["-m", "noventia_pretrade_check", "mcp"],
                                   env={**os.environ, "PYTHONPATH": SRC})
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            info = g(init, "server_info", "serverInfo")
            print(f"server: {info.name} {info.version}, protocol {g(init, 'protocol_version', 'protocolVersion')}")
            tools = await session.list_tools()
            for t in tools.tools:
                print(f"tool: {t.name}  readOnlyHint={g(t.annotations, 'read_only_hint', 'readOnlyHint') if t.annotations else None}")
            res = await session.call_tool("check_pretrade", {"mint": mint, "amount": float(amount)})
            sc = g(res, "structured_content", "structuredContent")
            print(f"isError: {g(res, 'is_error', 'isError')}")
            print(f"verdict: {sc['verdict']}  complete: {sc['complete']}")
            for r in sc["reasons"]:
                print(f"  {r['decision']:6s} {r['code']}: {r['text']}")
            print("text content:", res.content[0].text.replace("\n", " | "))
            print(json.dumps({k: sc[k] for k in ("checkedAt", "coingeckoPlan", "transactions")}))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2]))
