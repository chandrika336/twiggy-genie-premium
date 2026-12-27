"""Genie reaches commerce only through the public MCP tools, over Streamable HTTP."""
import contextlib
import time

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from .. import config


class ToolFailed(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.code = message.split(":")[0].split()[-1] if ":" in message else "ERROR"


class Tools:
    def __init__(self, client: Client, emit):
        self.client, self.emit = client, emit

    async def list(self):
        return (await self.client.list_tools()).tools

    async def call(self, name: str, /, **args) -> dict:
        args = {k: v for k, v in args.items() if v is not None}
        started = time.perf_counter()
        result = await self.client.call_tool(name, args)
        data = result.structured_content
        text = " ".join(getattr(c, "text", "") for c in result.content)
        await self.emit({"type": "tool", "name": name, "args": args, "ok": not result.is_error,
                         "summary": text[:200] if result.is_error else summarize(name, data or {}),
                         "ms": round((time.perf_counter() - started) * 1000)})
        if result.is_error:
            raise ToolFailed(text)
        return data


def summarize(name: str, data: dict) -> str:
    if name == "search_restaurants":
        return f"{data.get('total_found', 0)} restaurants match"
    if name == "get_menu":
        return f"{len(data.get('dishes', []))} dishes"
    if name in ("add_to_cart", "view_cart"):
        return f"cart total ₹{data.get('total', 0)}"
    if name == "preview_order":
        return f"preview ready, ₹{data['cart']['total']}"
    return f"order {data.get('status', '')}"


@contextlib.asynccontextmanager
async def connect(token: str, emit):
    async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=60) as http:
        async with Client(streamable_http_client(config.mcp_url(), http_client=http)) as client:
            yield Tools(client, emit)
