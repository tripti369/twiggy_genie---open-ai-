"""Agent flow test with a scripted model (no API key needed): python test_genie.py"""
import asyncio, json, os, threading, time
os.environ.update(PORT="8765", DB_PATH=":memory:")
import uvicorn, genie, server
dish = next(d for d in server.DISH.values() if d["restaurant_id"] == "R001" and d["veg_type"] == "veg" and d["price"] < 400)
steps = [("add_to_cart", {"dish_id": dish["id"]}), ("preview_order", {}), None] * 2

async def fake(messages, tools):
    assert "place_order" not in [t["function"]["name"] for t in tools]
    s = steps.pop(0)
    if not s: return {"role": "assistant", "content": "Confirm?"}
    return {"role": "assistant", "tool_calls": [{"id": "1", "type": "function", "function": {"name": s[0], "arguments": json.dumps(s[1])}}]}
genie.llm = fake

async def main():
    tok = server.eval_token({"diet": "veg", "city": "Bengaluru", "budget": 1000}, None)["token"]
    run = lambda t: collect(genie.agent(tok, t))
    await run("order it")
    await run("yes but wait")   # not a clean yes: model answers, nothing is ordered
    assert not server.q("select * from orders")
    await run("one more")
    await run("haan")
    assert len(server.q("select * from orders")) == 1
    print("AGENT FLOW PASSED")
async def collect(g): return [e async for e in g]

steps[3:3] = [None]
threading.Thread(target=uvicorn.run, args=(genie.app,), kwargs={"port": 8765, "log_level": "error"}, daemon=True).start()
time.sleep(2); asyncio.run(main())
