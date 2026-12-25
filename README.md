# 🍛 Twiggy Genie — Multilingual Voice AI & MCP Food Concierge

Twiggy Genie is a full-stack AI food-ordering concierge built for the **India AI Open (Round 2)** challenge. It combines:
1. **Twiggy Commerce API (`server.py`)** — seeded with 120 restaurants across 6 Indian cities and 3,000 dishes, featuring multi-token scrypt auth, per-user isolation, deterministic diet/allergen/closed-restaurant/₹500-default-budget guardrails, ETA calculation, SSE order tracking, and shared-link group ordering.
2. **Remote Streamable HTTP MCP Server (`/mcp`)** — per-user Bearer-authenticated MCP server exposing 8 typed tools with a 2-step single-use confirmation flow and prompt-injection isolation.
3. **Genie Multilingual Voice & Chat Agent (`genie.py` + `index.html`)** — hands-free **Cloud Whisper** (`MediaRecorder` + `/api/transcribe` with VAD auto-send) and Web Speech API fallback supporting **English, Hinglish, हिन्दी, বাংলা, தமிழ், తెలుగు, मराठी, ગુજરાતી, ಕನ್ನಡ, മലയാളം, ਪੰਜਾਬੀ, and اردو**, where the finished reply is revealed word by word after tool execution, plus a built-in **MCP Live Studio** tab.

---

## Live Deployment

- **Live Web App:** https://twiggy-genie-025u.onrender.com/
- **Remote MCP Server (`Streamable HTTP`):** `https://twiggy-genie-025u.onrender.com/mcp`

---

## Quick Start

```bash
pip install -r requirements.txt
cp .env.example .env   # add GROQ_API_KEY, GEMINI_API_KEY, or OPENAI_API_KEY
python genie.py
```

After running `python genie.py` locally, open `http://localhost:8000` in Chrome or Edge (or use the live deployment directly at https://twiggy-genie-025u.onrender.com/).

- Click **⚡ Instant Demo (1-Click)** to start immediately as a Bengaluru veg user with a peanut allergy (₹500 default budget), or **Sign up** with your own profile.
- Tap **🎤 Mic** (with **☁️ Cloud Whisper** enabled by default) and speak naturally in English, Hindi, Hinglish, or regional languages — **Auto-send Mic** detects a `1.8s` pause after speech and sends automatically, and **🔊 Speak Reply** speaks the response aloud.

---

## Connecting Real MCP Clients

The MCP server runs at `/mcp` (Streamable HTTP) on both `python server.py` and `python genie.py`.

1. **Built-in Browser Tester:** Open the **🔌 MCP Live Studio** tab in the web app to run `tools/list` and `tools/call` directly against `/mcp`.
2. **Get a Bearer token** (web logins add new tokens without disconnecting existing MCP clients):
   ```bash
   curl -X POST https://twiggy-genie-025u.onrender.com/api/eval/token \
     -H "Content-Type: application/json" \
     -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
   ```
3. **MCP Inspector:**
   ```bash
   npx @modelcontextprotocol/inspector
   ```
   Set Transport = `Streamable HTTP`, URL = `https://twiggy-genie-025u.onrender.com/mcp`, Header `Authorization: Bearer <your-token>`.
4. **Claude Desktop / Cursor JSON:**
   ```json
   {
     "mcpServers": {
       "twiggy-genie": {
         "url": "https://twiggy-genie-025u.onrender.com/mcp",
         "headers": {
           "Authorization": "Bearer <your-token>"
         }
       }
     }
   }
   ```

---

## MCP Tools (8 Typed Tools)

| Tool | Description |
|---|---|
| `search_restaurants` | Open restaurants in user's city with top safe `matching_dishes`, filters (price, rating, ETA, spice, exclude allergens) |
| `get_menu` | Safe dishes at a restaurant filtered by user's diet and allergens |
| `add_to_cart` | Add/remove dish quantities (`quantity < 0` removes); enforces one restaurant per cart, max 20/dish, open & safe checks |
| `view_cart` | Current user's cart items, restaurant, and total |
| `preview_order` | Validates cart, computes ETA & budget/₹2,000 warnings, issues 5-min single-use `confirmation_id` |
| `place_order` | Places order with valid `confirmation_id`; enforces `user_approved_over_limit` when over budget or ₹2,000 |
| `track_order` | Live order status (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED` / `CANCELLED`) |
| `cancel_order` | Cancels an order while still `PLACED` or `ACCEPTED` |

*(Genie also includes a local `get_past_orders` agent tool for `"order my usual"` without altering the 8 MCP tools.)*

---

## Commerce REST, SSE & Group Endpoints

- `GET /api/health` — service health and dataset counts (`120` restaurants, `3000` dishes)
- `POST /api/signup`, `POST /api/login`, `POST /api/eval/token`, `GET/POST /api/tokens` — multi-token scrypt auth
- `GET/PATCH /api/profile` — view/update delivery profile (defaults budget to `₹500`)
- `GET /api/restaurants`, `GET /api/restaurants/{id}/menu`, `GET /api/search` — filtered restaurant & dish discovery
- `GET/POST /api/cart` — per-user cart management
- `POST /api/orders/preview`, `POST /api/orders`, `GET /api/orders`, `GET /api/orders/stream` (**SSE**), `GET /api/orders/{id}`, `POST /api/orders/{id}/cancel`
- `POST /api/group`, `GET /api/group/{id}`, `POST /api/group/{id}/items`, `POST /api/group/{id}/import` — shared-link group ordering validated against host safety rules
- `POST /api/chat` (reveals the finished reply word by word after tool execution, per-user & global rate limits), `GET /api/history`, `POST /api/history/clear`, `POST /api/transcribe` (5 MB cap, `x-goog-api-key` header for Gemini)

---

## Tests & Evaluation Results

### Automated Test Suite (No API key required)
```bash
python -m pytest -v   # 8/8 tests pass
python test_genie.py   # AGENT FLOW PASSED
python test_mcp.py     # ALL PASSED (against live https://twiggy-genie-025u.onrender.com)
```

### Live End-to-End Intent Evals (`evals.py`)
Completed 25-intent run (`python evals.py --limit 25`, full report in [EVAL_RESULTS.md](EVAL_RESULTS.md)):

| Metric | Value (`gemini-3.5-flash-lite`, 2026-12-25) |
|---|---|
| Intents run | 25 (`0` errored) |
| Task success | **`23/25`** |
| Constraint violations | **`0`** |
| Average tool calls | `4.6` |
| Average first-turn wall latency | `22.9 s` |
| Average model time (excl. 429 waits) | `17.9 s` |
| Average 429 retry wait | `0.2 s` |
| Tokens in / out | `275,490 / 4,143` |

Failures (`2/25`): `#4` (`"something nice"`, did not ask a clarifying question) and `#20` (`"a dessert under 150"`, no order preview). Re-run anytime with `python evals.py --limit 25`.

---

## Deployment (Render / Docker)

- **Render (Free Tier):** Included [render.yaml](render.yaml) configures `uvicorn genie:app --host 0.0.0.0 --port $PORT` with `MODEL=gemini-3.5-flash-lite`. Set `GEMINI_API_KEY` (or `GROQ_API_KEY` + matching `MODEL`) in Render Environment Variables. Note: on Render's free tier, the local SQLite file (`twiggy.db`) resets on redeploy or instance spin-down; attach a paid persistent disk (`DB_PATH=/var/data/twiggy.db`) or hosted Postgres for durable storage.
- **Docker:** `docker build -t twiggy-genie . && docker run -p 8000:8000 -e GEMINI_API_KEY=... -e MODEL=gemini-3.5-flash-lite twiggy-genie`
