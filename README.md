# Twiggy Genie

**AI-powered Indian food delivery assistant over MCP (Model Context Protocol).**

---

## 1. Project Overview & Problem Statement

Twiggy Genie enables users to discover restaurants, browse menus, manage a cart, and place or track food orders through natural-language conversation—both in a dedicated Next.js web interface and from external AI assistants (such as VS Code GitHub Copilot Chat) over a remote Streamable HTTP MCP server. All dietary (`veg`, `jain`, `eggetarian`, `nonveg`), allergen, budget, restaurant-status, and order-confirmation safeguards are enforced deterministically on the backend.

## 2. Main Capabilities

- **Persistent Accounts & Anonymous Eval Sessions**: Email/password registration (`scrypt` salted hashes), login with token rotation, logout revocation, anonymous-to-registered upgrade (`/api/auth/upgrade`), and `/api/eval/token` for automated evaluation.
- **Commerce Engine**: 120 seeded restaurants (`R001`–`R120`) and 3,000 dishes (`D0001`–`D3000`), Haversine ETA calculation, transparent delivery fees, single-restaurant cart, expiring `OrderConfirmation` bound to `cart_state_hash`, ₹2,000+ renewed approval, and background order progression (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`).
- **Remote Streamable HTTP MCP Server (`/mcp`)**: Exposes 8 authenticated commerce tools over the official `mcp` Python SDK.
- **Gemini AI Agent (`POST /api/chat`)**: Streams SSE responses and tool-call traces while orchestrating the MCP server via `MCPClientBridge`.
- **Next.js Frontend**: Responsive Sign In / Sign Up / Upgrade, Profile, Genie Chat with Live Cart Panel, browser-based Voice Input (`en-IN` / `hi-IN`) & automatic sentence-by-sentence Voice Output, and Order Tracking.

## 3. Technology Stack

- **Backend**: Python 3.10.11, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic 2, `mcp` 1.30.0, `google-genai`, `psycopg[binary]`, `pytest`
- **Frontend**: Next.js 16.5.3 (App Router), React, TypeScript, Tailwind CSS
- **Databases**: SQLite (local development), Neon PostgreSQL (production)
- **Hosting**: Render (backend + MCP), Vercel (frontend)

## 4. Architecture Overview

The Next.js frontend communicates with the FastAPI backend via REST and SSE. The Gemini agent (`POST /api/chat`) orchestrates tool calls through `MCPClientBridge` to the `/mcp` Streamable HTTP endpoint using the authenticated user's Bearer token. Both REST and MCP layers delegate to shared backend commerce services backed by SQLite/PostgreSQL. See [ARCHITECTURE.md](ARCHITECTURE.md) for full details.

## 5. Prerequisites

- Python 3.10+
- Node.js 20+ and npm
- Gemini API key (optional for REST/MCP/eval; required for `/api/chat`)

## 6. Local Setup & Installation

```powershell
# 1. Clone repository
git clone https://github.com/dhrumilshah-216/twiggy_genie.git
cd twiggy_genie

# 2. Backend virtual environment & dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 3. Environment configuration
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY if using /api/chat

# 4. Frontend dependencies
cd frontend
Copy-Item .env.example .env.local
npm install
cd ..
```

## 7. Running Locally

**Backend (FastAPI + MCP):**
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

**Frontend (Next.js):**
```powershell
cd frontend
npm run dev
```
Open `http://localhost:3000`.

## 8. Database Setup & Migrations

- **Local development**: `AUTO_MIGRATE_ON_STARTUP=true` (default) automatically creates tables, runs `run_auth_migrations`, and idempotently seeds `data/seed/restaurants.json` (120) and `data/seed/dishes.json` (3,000).
- **Production / Alembic**:
  ```powershell
  .\.venv\Scripts\python.exe -m alembic upgrade head
  .\.venv\Scripts\python.exe -m backend.app.deploy_init
  ```

## 9. Environment Variables

| Variable | Side | Default (Local) | Description |
|---|---|---|---|
| `DATABASE_URL` | Backend | `sqlite:///./twiggy_genie.db` | SQLite or PostgreSQL (`postgresql+psycopg://...`) URL |
| `GEMINI_API_KEY` | Backend | `""` | Google Gemini API key |
| `GEMINI_MODEL` | Backend | `gemini-2.5-flash` | Gemini model ID |
| `CORS_ORIGINS` | Backend | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated allowed origins |
| `AUTO_MIGRATE_ON_STARTUP` | Backend | `true` | Set `false` in production (handled by `deploy_init`) |
| `MCP_SERVER_URL` | Backend | `http://127.0.0.1:${PORT:-8000}/mcp` | Internal MCP endpoint URL |
| `NEXT_PUBLIC_API_URL` | Frontend | `http://localhost:8000` | Backend base URL (required in production) |

## 10. Tests & Evaluation Results

**Executed on 2026-12-27:**
- **Backend & MCP Suite** (`.\.venv\Scripts\python.exe -m pytest backend/tests -v`): **34 passed, 0 failed, 0 skipped**
- **Frontend Lint & Build** (`cd frontend; npm run lint; npm run build`): **0 lint errors, 0 TypeScript errors, production build succeeded**
- **Evaluation Script** (`.\.venv\Scripts\python.exe -m backend.eval.run_eval`): **30 scenarios run**, 100% task success rate, 0% constraint violation rate, 6.53 avg tool calls, 364.16 ms avg latency, \$0.00 LLM cost (deterministic MCP evaluation).

## 11. Demo / Test Login

No hardcoded demo accounts are shipped. Create an account on the Sign Up tab at `https://twiggy-genie-snowy-ten.vercel.app` or generate an evaluation token via `POST /api/eval/token`.

## 12. Feature Status

| Feature | Status |
|---|---|
| Email/password auth, token rotation, logout, upgrade | Implemented and verified |
| Restaurant search, ETA, diet/allergen guards, cart, orders | Implemented and verified |
| Remote Streamable HTTP MCP server (`/mcp`, 8 tools) | Implemented and verified |
| Gemini AI agent (`POST /api/chat` SSE) | Implemented and verified (mocked Gemini in unit tests) |
| Next.js frontend (Auth, Profile, Chat, Orders) | Implemented and verified (lint + build + live homepage) |
| Browser Voice Input & Auto-Speak Output (Web Speech API) | Implemented; frontend lint & build verified (live browser playback unverified in CLI) |
| Live Neon PostgreSQL + Render + Vercel deployment | Deployed; `/health` and homepage verified |

## 13. Known Limitations

- Render free-tier cold starts may take 30–60 seconds on the first request after inactivity.
- Chat session history (`_SESSION_HISTORY`) is stored in-memory per process.
- Order status progression uses in-process `threading.Timer` rather than a distributed task queue.
- Browser voice input (`SpeechRecognition` / `webkitSpeechRecognition`) and speech synthesis (`window.speechSynthesis`) depend on browser support (best supported in Chromium-based browsers and Edge; unavailable or limited in some headless/Firefox environments).

## 14. Deployment & API Links

- **Frontend (Vercel)**: `https://twiggy-genie-snowy-ten.vercel.app`
- **Backend & MCP (Render)**: `https://twiggy-genie-zcqp.onrender.com`
- **Health Check**: `https://twiggy-genie-zcqp.onrender.com/health`
- **OpenAPI Docs**: `https://twiggy-genie-zcqp.onrender.com/docs`

---

## 15. Complete MCP Integration Guide

Twiggy Genie exposes its 8 commerce tools over **Streamable HTTP** at `https://twiggy-genie-zcqp.onrender.com/mcp` using **Bearer token authentication** (not OAuth).

### Step 1: Generate a User-Specific Bearer Token
```powershell
Invoke-RestMethod -Method Post `
  -Uri https://twiggy-genie-zcqp.onrender.com/api/eval/token `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":600}'
```
Copy the returned `token` value.

### Step 2: Configure VS Code GitHub Copilot Chat (`.mcp.json`)
Create `.mcp.json` in your workspace (do not commit real tokens):
```json
{
  "inputs": [
    {
      "id": "twiggy-token",
      "type": "promptString",
      "description": "Twiggy Genie Bearer Token",
      "password": true
    }
  ],
  "servers": {
    "twiggy-genie": {
      "type": "http",
      "url": "https://twiggy-genie-zcqp.onrender.com/mcp",
      "headers": {
        "Authorization": "Bearer ${input:twiggy-token}"
      }
    }
  }
}
```
Restart/reconnect the MCP server in VS Code, enter your token when prompted, and inspect the 8 available tools.

### Step 3: Example Prompts & Safe Testing
- Discovery: *"Search open South Indian restaurants in Bengaluru"* (`search_restaurants`)
- Menu: *"Show me the menu for R001"* (`get_menu`)
- Cart: *"Add 1 Mysore Masala Dosa (D0001) to my cart"* (`add_to_cart`, `view_cart`)
- Order Confirmation: *"Preview my order"* (`preview_order` returns `confirmation_id`), then *"Confirm and place the order"* (`place_order`)
- Tracking/Cancel: *"Track my order"* (`track_order`), *"Cancel my order"* (`cancel_order`)

### Troubleshooting
- **401 Unauthorized**: Verify `Authorization: Bearer <token>` header; if you logged out or logged in again, your previous token was rotated/revoked.
- **Render Cold Start**: If the first request times out, wait 30–60s and retry or hit `/health` first.

---

## 16. API Endpoint Inventory

| Method | Path | Authentication | Purpose | Request | Response |
|---|---|---|---|---|---|
| `GET` | `/health` | None | Health check | — | `{"status":"ok"}` |
| `POST` | `/api/eval/token` | None | Create eval user & token | `EvalTokenRequest` | `{"token":"..."}` (`201`) |
| `POST` | `/api/auth/signup` | None | Register account | `SignUpRequest` | `AuthResponse` (`201`) |
| `POST` | `/api/auth/login` | None | Login & rotate token | `LoginRequest` | `AuthResponse` (`200`) |
| `POST` | `/api/auth/logout` | Bearer | Revoke current token | — | `{"status":"logged_out"}` |
| `POST` | `/api/auth/upgrade` | Bearer | Upgrade eval user | `UpgradeRequest` | `AuthResponse` (`200`) |
| `GET` | `/api/profile` | Bearer | Get user profile | — | `ProfileResponse` |
| `PATCH` | `/api/profile` | Bearer | Update user profile | `ProfileUpdateRequest` | `ProfileResponse` |
| `GET` | `/api/restaurants` | None | Search restaurants | Query filters | `list[RestaurantResponse]` |
| `GET` | `/api/restaurants/{restaurant_id}` | None | Get restaurant | Path param | `RestaurantResponse` |
| `GET` | `/api/restaurants/{restaurant_id}/menu` | None | Get restaurant menu | Path param | `list[DishResponse]` |
| `GET` | `/api/cart` | Bearer | View active cart | — | `CartResponse` |
| `POST` | `/api/cart/items` | Bearer | Add item to cart | `CartItemAddRequest` | `CartResponse` |
| `PATCH` | `/api/cart/items/{dish_id}` | Bearer | Update item quantity | `CartItemUpdateRequest` | `CartResponse` |
| `DELETE` | `/api/cart/items/{dish_id}` | Bearer | Remove item | Path param | `CartResponse` |
| `DELETE` | `/api/cart` | Bearer | Clear cart | — | `CartResponse` |
| `POST` | `/api/orders/preview` | Bearer | Preview & get confirmation | — | `OrderPreviewResponse` |
| `POST` | `/api/orders` | Bearer | Place confirmed order | `PlaceOrderRequest` | `OrderResponse` (`201`) |
| `GET` | `/api/orders` | Bearer | List user orders | — | `list[OrderResponse]` |
| `GET` | `/api/orders/{order_id}` | Bearer | Track order | Path param | `OrderResponse` |
| `POST` | `/api/orders/{order_id}/cancel` | Bearer | Cancel eligible order | Path param | `OrderResponse` |
| `POST` | `/api/chat` | Bearer | Streaming Genie chat | `ChatRequest` | `text/event-stream` |
| `GET` | `/api/chat/{session_id}` | Bearer | Get session history | Path param | `{"session_id","messages"}` |
| `GET/POST/DELETE` | `/mcp` & `/mcp/` | Bearer | Streamable HTTP MCP | JSON-RPC / MCP | MCP Streamable HTTP |

---

## 17. MCP Tool Inventory

| Tool Name | Required Params | Optional Params | Purpose |
|---|---|---|---|
| `search_restaurants` | — | `city`, `cuisine`, `veg_type`, `min_rating`, `max_price_band`, `max_eta_minutes` | Search open, orderable restaurants |
| `get_menu` | `restaurant_id` | — | List dishes for a restaurant |
| `add_to_cart` | `dish_id` | `quantity` (default 1) | Add dish after diet/allergen/open checks |
| `view_cart` | — | — | View active cart and totals |
| `preview_order` | — | — | Generate expiring `confirmation_id` |
| `place_order` | `confirmation_id` | `high_value_approved` (default false) | Place order after revalidating all checks |
| `track_order` | `order_id` | — | Track order status |
| `cancel_order` | `order_id` | — | Cancel `PLACED` or `ACCEPTED` order |


