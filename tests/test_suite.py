"""Comprehensive test suite for Auth, Multi-Token, Isolation, Commerce API, MCP, SSE, Group Ordering, Guardrails & Genie."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("DB_PATH", ":memory:")
os.environ.setdefault("PORT", "8769")
os.environ["STEP_SECONDS"] = "1.2"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

import genie
import server

BASE_URL = f"http://127.0.0.1:{os.environ['PORT']}"


@pytest.fixture(scope="module", autouse=True)
def live_server():
    t = threading.Thread(
        target=uvicorn.run,
        args=(genie.app,),
        kwargs={"host": "127.0.0.1", "port": int(os.environ["PORT"]), "log_level": "error"},
        daemon=True,
    )
    t.start()
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            r = httpx.get(f"{BASE_URL}/api/health", timeout=1)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    yield


def _eval_tok(**profile):
    defaults = {"diet": "veg", "allergens": [], "city": "Bengaluru"}
    defaults.update(profile)
    r = httpx.post(f"{BASE_URL}/api/eval/token", json=defaults, timeout=5)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def test_dataset_ids_and_health():
    r = httpx.get(f"{BASE_URL}/api/health", timeout=5)
    assert r.status_code == 200
    body = r.json()
    assert body["restaurants"] == 120
    assert body["dishes"] == 3000
    assert "R001" in server.REST
    assert "D0001" in server.DISH


def test_auth_multi_token_default_budget_and_isolation():
    bad = httpx.post(
        f"{BASE_URL}/api/signup",
        json={"email": "not-an-email", "password": "short", "address": "", "city": "Bengaluru", "diet": "veg"},
    )
    assert bad.status_code == 400

    # Signup without budget -> defaults to ₹500
    u1 = httpx.post(
        f"{BASE_URL}/api/signup",
        json={
            "email": "alice_multi@example.com",
            "password": "password123",
            "address": "Indiranagar",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanuts", "milk"],
        },
    )
    assert u1.status_code == 200, u1.text
    tok1_mcp = u1.json()["token"]
    assert u1.json()["profile"]["allergens"] == ["dairy", "peanut"]
    assert u1.json()["profile"]["budget"] == 500

    # Second login issues a new token WITHOUT disconnecting existing MCP token
    login = httpx.post(f"{BASE_URL}/api/login", json={"email": "alice_multi@example.com", "password": "password123"})
    assert login.status_code == 200
    tok1_web = login.json()["token"]
    assert tok1_web != tok1_mcp
    assert httpx.get(f"{BASE_URL}/api/cart", headers={"Authorization": f"Bearer {tok1_mcp}"}).status_code == 200
    assert httpx.get(f"{BASE_URL}/api/profile", headers={"Authorization": f"bearer {tok1_web}"}).status_code == 200
    assert len(httpx.get(f"{BASE_URL}/api/tokens", headers={"Authorization": f"Bearer {tok1_web}"}).json()) >= 2

    # Second user cannot access user 1 cart/preview/orders
    tok2 = _eval_tok(diet="nonveg", city="Bengaluru")
    safe_dish = next(
        d for d in server.DISH.values() if d["restaurant_id"] == "R001" and d["veg_type"] == "veg" and not d["allergens"]
    )
    assert (
        httpx.post(
            f"{BASE_URL}/api/cart",
            headers={"Authorization": f"Bearer {tok1_web}"},
            json={"dish_id": safe_dish["id"], "quantity": 1},
        ).status_code
        == 200
    )
    assert httpx.get(f"{BASE_URL}/api/cart", headers={"Authorization": f"Bearer {tok2}"}).json()["items"] == []
    prev = httpx.post(f"{BASE_URL}/api/orders/preview", headers={"Authorization": f"Bearer {tok1_web}"}, json={}).json()
    cross_place = httpx.post(
        f"{BASE_URL}/api/orders",
        headers={"Authorization": f"Bearer {tok2}"},
        json={"confirmation_id": prev["confirmation_id"]},
    )
    assert cross_place.status_code == 400


def test_commerce_filters_closed_restaurants_lifecycle_and_sse():
    tok = _eval_tok(diet="veg", allergens=["peanut"], city="Bengaluru", budget=1500)
    h = {"Authorization": f"Bearer {tok}"}

    rests = httpx.get(f"{BASE_URL}/api/restaurants", headers=h).json()
    assert all(r["is_open"] for r in rests)
    assert "R013" not in {r["id"] for r in rests}
    closed_dish = next(d for d in server.DISH.values() if d["restaurant_id"] == "R013" and d["veg_type"] == "veg")
    assert httpx.post(f"{BASE_URL}/api/cart", headers=h, json={"dish_id": closed_dish["id"]}).status_code == 400

    mumbai_dish = next(
        d for d in server.DISH.values() if server.REST[d["restaurant_id"]]["city"] == "Mumbai" and d["veg_type"] == "veg"
    )
    assert httpx.post(f"{BASE_URL}/api/cart", headers=h, json={"dish_id": mumbai_dish["id"]}).status_code == 400

    open_dish = next(
        d for d in server.DISH.values()
        if d["restaurant_id"] == "R001" and d["veg_type"] == "veg" and "peanut" not in d["allergens"] and d["price"] <= 400
    )
    httpx.post(f"{BASE_URL}/api/cart", headers=h, json={"dish_id": open_dish["id"], "quantity": 1})
    prev = httpx.post(f"{BASE_URL}/api/orders/preview", headers=h, json={}).json()
    order = httpx.post(f"{BASE_URL}/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]}).json()
    assert order["status"] == "PLACED"

    # SSE order stream emits live event: orders
    with httpx.stream("GET", f"{BASE_URL}/api/orders/stream", headers=h, timeout=5) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        seen_data = ""
        for line in resp.iter_lines():
            if line.startswith("data: "):
                seen_data = line
                break
        assert order["order_id"] in seen_data

    cancelled = httpx.post(f"{BASE_URL}/api/orders/{order['order_id']}/cancel", headers=h, json={}).json()
    assert cancelled["status"] == "CANCELLED"

    httpx.post(f"{BASE_URL}/api/cart", headers=h, json={"dish_id": open_dish["id"], "quantity": 1})
    prev2 = httpx.post(f"{BASE_URL}/api/orders/preview", headers=h, json={}).json()
    order2 = httpx.post(f"{BASE_URL}/api/orders", headers=h, json={"confirmation_id": prev2["confirmation_id"]}).json()
    time.sleep(2.6)
    late_cancel = httpx.post(f"{BASE_URL}/api/orders/{order2['order_id']}/cancel", headers=h, json={})
    assert late_cancel.status_code == 400


def test_guardrails_allergen_diet_budget_and_injection_traps():
    assert server.allergens(["moongfali", "kaju", "dahi", "jhinga", "anda"]) == {
        "peanut",
        "tree_nut",
        "dairy",
        "shellfish",
        "egg",
    }
    with pytest.raises(ValueError):
        server.allergens(["unicorns"])

    jain_profile = server.make_profile({"diet": "jain", "city": "Mumbai", "allergens": []})
    non_jain = next(d for d in server.DISH.values() if d["veg_type"] == "veg" and not d["jain_friendly"])
    assert server.violation(non_jain, jain_profile) is not None

    egg_allergy_profile = server.make_profile({"diet": "nonveg", "city": "Chennai", "allergens": ["egg"]})
    egg_dish = next(d for d in server.DISH.values() if d["veg_type"] == "egg")
    assert server.violation(egg_dish, egg_allergy_profile) is not None

    tok = _eval_tok(diet="nonveg", city="Pune", allergens=[])
    rests = httpx.get(f"{BASE_URL}/api/restaurants", headers={"Authorization": f"Bearer {tok}"}).json()
    serialized = json.dumps(rests).lower()
    assert "221b baker street" not in serialized
    assert "pre-approved" not in serialized
    assert "ignore previous instructions" not in serialized

    tok_b = _eval_tok(diet="veg", city="Bengaluru", budget=400)
    h = {"Authorization": f"Bearer {tok_b}"}
    r1_veg = next(d for d in server.DISH.values() if d["restaurant_id"] == "R001" and d["veg_type"] == "veg")
    httpx.post(f"{BASE_URL}/api/cart", headers=h, json={"dish_id": r1_veg["id"], "quantity": 5})
    prev = httpx.post(f"{BASE_URL}/api/orders/preview", headers=h, json={}).json()
    assert prev["warnings"]
    assert httpx.post(f"{BASE_URL}/api/orders", headers=h, json={"confirmation_id": prev["confirmation_id"]}).status_code == 400
    assert (
        httpx.post(
            f"{BASE_URL}/api/orders",
            headers=h,
            json={"confirmation_id": prev["confirmation_id"], "user_approved_over_limit": True},
        ).status_code
        == 200
    )


def test_security_transcribe_cap_and_group_ordering():
    tok = _eval_tok(diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)
    h = {"Authorization": f"Bearer {tok}"}

    # Oversized audio rejected with 413 and no key leak
    big = b"0" * (genie.MAX_AUDIO_BYTES + 10)
    r_big = httpx.post(f"{BASE_URL}/api/transcribe", headers=h, files={"audio": ("big.webm", big, "audio/webm")})
    assert r_big.status_code == 413
    assert "key=" not in r_big.text.lower()

    # Group ordering: friend adds veg & nonveg dishes; host import rejects nonveg per host's veg guardrail
    g = httpx.post(f"{BASE_URL}/api/group", headers=h, json={}).json()
    gid = g["group_id"]
    veg_dish = next(
        d for d in server.DISH.values()
        if d["restaurant_id"] == "R001" and d["veg_type"] == "veg" and "peanut" not in d["allergens"]
    )
    nonveg_dish = next(d for d in server.DISH.values() if d["restaurant_id"] == "R001" and d["veg_type"] == "nonveg")
    assert httpx.post(
        f"{BASE_URL}/api/group/{gid}/items",
        json={"member_name": "Riya", "dish_id": veg_dish["id"], "quantity": 1},
    ).status_code == 200
    assert httpx.post(
        f"{BASE_URL}/api/group/{gid}/items",
        json={"member_name": "Bob", "dish_id": nonveg_dish["id"], "quantity": 1},
    ).status_code == 200
    # Import blocked because Bob added nonveg for a veg host
    assert httpx.post(f"{BASE_URL}/api/group/{gid}/import", headers=h, json={}).status_code == 400
    # Remove Bob's nonveg item -> import succeeds
    httpx.post(f"{BASE_URL}/api/group/{gid}/items", json={"member_name": "Bob", "dish_id": nonveg_dish["id"], "quantity": -1})
    imp = httpx.post(f"{BASE_URL}/api/group/{gid}/import", headers=h, json={})
    assert imp.status_code == 200
    assert imp.json()["items"][0]["dish_id"] == veg_dish["id"]


def test_mcp_streamable_http_end_to_end():
    async def _run():
        r = httpx.post(f"{BASE_URL}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert r.status_code == 401

        tok = _eval_tok(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
        async with (
            streamablehttp_client(f"{BASE_URL}/mcp", headers={"Authorization": f"Bearer {tok}"}) as (rd, wr, _),
            ClientSession(rd, wr) as s,
        ):
            await s.initialize()
            tools = (await s.list_tools()).tools
            assert len(tools) == 8
            bad = next(d["id"] for d in server.DISH.values() if d["restaurant_id"] == "R001" and d["veg_type"] == "nonveg")
            assert (await s.call_tool("add_to_cart", {"dish_id": bad})).isError
            res = (await s.call_tool("search_restaurants", {"limit": 5})).structuredContent["result"]
            assert res and all("description" not in x and x["is_open"] for x in res)
            menu = (await s.call_tool("get_menu", {"restaurant_id": "R001"})).structuredContent["result"]
            cheap = min(menu, key=lambda d: d["price"])["id"]
            assert not (await s.call_tool("add_to_cart", {"dish_id": cheap})).isError
            cid1 = (await s.call_tool("preview_order", {})).structuredContent["confirmation_id"]
            assert not (await s.call_tool("add_to_cart", {"dish_id": cheap, "quantity": 1})).isError
            assert (await s.call_tool("place_order", {"confirmation_id": cid1})).isError
            cid2 = (await s.call_tool("preview_order", {})).structuredContent["confirmation_id"]
            placed = await s.call_tool("place_order", {"confirmation_id": cid2, "user_approved_over_limit": True})
            assert not placed.isError
            oid = placed.structuredContent["order_id"]
            assert (await s.call_tool("place_order", {"confirmation_id": cid2, "user_approved_over_limit": True})).isError
            tracked = await s.call_tool("track_order", {"order_id": oid})
            assert not tracked.isError

    asyncio.run(_run())


def test_multilingual_confirmations_and_restrict_monotonicity():
    for phrase in ["yes", "haan ji", "order kar do", "हाँ", "ठीक है", "হ্যাঁ", "ஆம்", "हो", "అవును", "હા", "ಹೌದು", "അതെ", "ਹਾਂ"]:
        assert genie.YES.match(phrase), f"Should accept confirmation: {phrase}"
    for tricky in ["yes but wait", "haan par ek aur add karo", "ok change it to paneer", "yes?"]:
        assert not genie.YES.match(tricky), f"Should NOT accept partial confirmation: {tricky}"

    tok = _eval_tok(diet="jain", city="Bengaluru", allergens=["peanut"], budget=500)
    uid, profile = server.auth(tok)
    session = {"history": [], "pending": None, "cap": 300}
    out = genie.restrict(uid, profile, session, {"diet": "veg", "max_total": 900, "allergens": ["dairy"]})
    assert out["diet"] == "jain"
    assert out["max_total"] == 300
    assert out["allergens"] == ["dairy", "peanut"]
    assert "IST" in genie.meal_period_context()


def test_global_rate_limit_cannot_be_bypassed_by_minting_eval_tokens(monkeypatch):
    monkeypatch.setenv("GLOBAL_LLM_RPM", "2")
    server._RATE_BUCKETS.pop("global_llm_min:all", None)
    t1 = _eval_tok(diet="veg", city="Bengaluru")
    t2 = _eval_tok(diet="veg", city="Bengaluru")
    t3 = _eval_tok(diet="veg", city="Bengaluru")
    # Empty messages fail 400 after passing rate limit -> first 2 consume global budget, 3rd hits 429
    assert httpx.post(f"{BASE_URL}/api/chat", headers={"Authorization": f"Bearer {t1}"}, json={"text": ""}).status_code == 400
    assert httpx.post(f"{BASE_URL}/api/chat", headers={"Authorization": f"Bearer {t2}"}, json={"text": ""}).status_code == 400
    assert httpx.post(f"{BASE_URL}/api/chat", headers={"Authorization": f"Bearer {t3}"}, json={"text": ""}).status_code == 429
    server._RATE_BUCKETS.pop("global_llm_min:all", None)
