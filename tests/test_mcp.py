import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from twiggy import config

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order",
         "track_order", "cancel_order"}


def test_mcp_requires_bearer(http):
    for headers in ({}, {"Authorization": "Bearer nope"}):
        assert http.post("/mcp", headers=headers, json={}).status_code == 401


async def _flow(headers):
    async with httpx2.AsyncClient(headers=headers, timeout=30) as web:
        async with Client(streamable_http_client(config.mcp_url(), http_client=web)) as client:
            tools = (await client.list_tools()).tools
            assert {t.name for t in tools} == TOOLS
            assert all(t.input_schema and t.output_schema for t in tools)
            assert not (await client.call_tool("get_menu", {"restaurant_id": "R001"})).is_error
            assert not (await client.call_tool("add_to_cart", {"dish_id": "D0001"})).is_error
            refused = await client.call_tool("place_order", {"confirmation_id": "made-up"})
            assert refused.is_error and "INVALID_CONFIRMATION" in refused.content[0].text
            preview = (await client.call_tool("preview_order", {})).structured_content
            order = (await client.call_tool("place_order",
                                            {"confirmation_id": preview["confirmation_id"]})).structured_content
            tracked = await client.call_tool("track_order", {"order_id": order["order_id"]})
            assert tracked.structured_content["status"] == "PLACED"
            cancelled = await client.call_tool("cancel_order", {"order_id": order["order_id"]})
            assert cancelled.structured_content["status"] == "CANCELLED"


def test_mcp_client_end_to_end(make_user):
    import asyncio
    asyncio.run(_flow(make_user()))
