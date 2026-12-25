"""Smoke test against a running server: python test_mcp.py"""
import asyncio, json, urllib.request
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
URL = "https://twiggy-genie-025u.onrender.com"

async def main():
    body = json.dumps({"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}).encode()
    tok = json.load(urllib.request.urlopen(urllib.request.Request(URL + "/api/eval/token", body, {"Content-Type": "application/json"})))["token"]
    async with streamablehttp_client(URL + "/mcp", headers={"Authorization": f"Bearer {tok}"}) as (r, w, _), ClientSession(r, w) as s:
        await s.initialize()
        assert len((await s.list_tools()).tools) == 8
        dishes = json.load(open("data/dishes.json"))
        bad = next(d["id"] for d in dishes if d["restaurant_id"] == "R001" and d["veg_type"] == "nonveg")
        assert (await s.call_tool("add_to_cart", {"dish_id": bad})).isError
        assert (await s.call_tool("place_order", {"confirmation_id": "fake"})).isError
        menu = (await s.call_tool("get_menu", {"restaurant_id": "R001"})).structuredContent["result"]
        cheap = min(menu, key=lambda d: d["price"])["id"]
        assert not (await s.call_tool("add_to_cart", {"dish_id": cheap})).isError
        cid = (await s.call_tool("preview_order", {})).structuredContent["confirmation_id"]
        assert not (await s.call_tool("place_order", {"confirmation_id": cid})).isError
        assert (await s.call_tool("place_order", {"confirmation_id": cid})).isError  # single use
    print("ALL PASSED")
asyncio.run(main())
