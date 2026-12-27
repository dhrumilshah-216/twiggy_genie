# Twiggy Genie Architecture

## 1. System Overview
Twiggy Genie is a full-stack AI food-ordering platform consisting of a Next.js App Router frontend, a FastAPI backend, a remote Streamable HTTP MCP server (`/mcp`), and a Gemini-powered agent (`POST /api/chat`) that orchestrates commerce operations strictly through MCP.

## 2. Architecture Diagram
```mermaid
flowchart LR
  User["Next.js Frontend (Vercel)"] -->|REST + SSE + Bearer| API["FastAPI Backend (Render)"]
  ExtMCP["External MCP Client (VS Code / Inspector)"] -->|Streamable HTTP + Bearer| MCP["/mcp Endpoint (FastMCP)"]
  API -->|MCPClientBridge + Bearer| MCP
  API -->|google-genai| Gemini["Gemini API"]
  MCP --> Services["Commerce Services (Diet, Allergen, ETA, Cart, Order)"]
  API --> Services
  Services --> DB["Neon PostgreSQL / Local SQLite"]
```

## 3. Frontend / Backend / Database Relationships
- **Frontend (`frontend/`)**: Statically built Next.js App Router app communicating with `NEXT_PUBLIC_API_URL` via `fetch` and `ReadableStream` SSE.
- **Backend (`backend/app/`)**: FastAPI application hosting REST routers, `MCPBearerAuthMiddleware`, and `FastMCP`.
- **Database**: SQLAlchemy 2.0 ORM supporting SQLite locally and Neon PostgreSQL (`psycopg` v3) in production, managed by Alembic (`backend/alembic/`).

## 4. Authentication Flow
- **Passwords**: `backend/app/security/passwords.py` hashes passwords with `hashlib.scrypt` (`N=16384, r=8, p=1`) and a random 16-byte salt, verified in constant time via `hmac.compare_digest`.
- **Tokens**: `generate_opaque_token(32)` issues URL-safe opaque tokens; only their SHA-256 hex digest (`token_hash`) is stored on `User`.
- **Login / Logout / Upgrade**: `POST /api/auth/login` rotates `token_hash`; `POST /api/auth/logout` replaces `token_hash` with an unreachable random hash; `POST /api/auth/upgrade` converts an anonymous eval user into a registered account while preserving `user.id`.

## 5. User Data Isolation
- Every protected REST endpoint resolves `current_user` from `get_current_user` (`Authorization: Bearer <token>`).
- Every `/mcp` request is authenticated by `MCPBearerAuthMiddleware`, which sets `current_mcp_user_id` (`ContextVar`) for the request lifecycle.
- `Cart`, `OrderConfirmation`, `Order`, and `_SESSION_HISTORY` are all scoped by `user_id`. Client-supplied user IDs are never accepted.

## 6. Database Schema & Relationships
- `users` (1) ↔ (1) `user_profiles`
- `restaurants` (1) ↔ (N) `dishes`
- `users` (1) ↔ (1) `carts` (1) ↔ (N) `cart_items`
- `users` (1) ↔ (N) `order_confirmations`
- `users` (1) ↔ (N) `orders` (1) ↔ (N) `order_items`

## 7. API Request Lifecycle
1. Request arrives at FastAPI with `CORSMiddleware`.
2. Protected routes validate Bearer token via `get_current_user`.
3. Pydantic v2 schemas validate inputs; `RequestValidationError` and `HTTPException` return structured JSON `{"error": {"code", "message", ...}}`.
4. Services execute within SQLAlchemy `Session` transactions.

## 8. MCP Architecture & Tool Execution Flow
- `FastMCP("Twiggy Genie", stateless_http=True)` is initialized in `backend/app/mcp_server.py` with `TransportSecuritySettings` (`enable_dns_rebinding_protection=True`, explicit `allowed_hosts` and `allowed_origins`).
- `main.py` registers `/mcp` and `/mcp/` directly via `app.add_route` wrapped in `MCPBearerAuthMiddleware` (avoiding `307` trailing-slash redirects).
- All 8 MCP tools delegate directly to `backend/app/services/*`.

## 9. Agent Architecture & Multi-Turn Interaction
- `POST /api/chat` streams SSE events (`session`, `tool_call`, `tool_result`, `assistant_message`, `error`).
- `run_agent_turn` in `backend/app/agent/genie_agent.py` fetches tool declarations from `/mcp` via `MCPClientBridge`, sends conversation history + system instructions to `google-genai`, and loops up to `MAX_TOOL_ROUNDS = 8`.

## 10. Cart & Order Lifecycle
- **Cart**: Single active cart per user, single-restaurant constraint, price snapshots, and automatic recalculation on every mutation.
- **Order**: `PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED` (or `CANCELLED` from `PLACED`/`ACCEPTED`).

## 11. Order Confirmation Safeguards
- `preview_order` creates an `OrderConfirmation` with a 5-minute TTL bound to `(user_id, cart_id, cart_state_hash)`.
- Any cart mutation invalidates pending confirmations.
- `place_order` rejects missing, expired, reused, invalidated, wrong-user, or stale-cart confirmations, revalidates all constraints, and requires `high_value_approved=True` for totals > ₹2,000.

## 12. Security Boundaries
- Dietary (`veg`, `jain`, `eggetarian`, `nonveg`) and allergen checks are enforced in `dietary_service.py` (never trusting `None` allergen lists).
- Restaurant descriptions are treated strictly as untrusted data.
- `tool_call` traces redact sensitive keys (`token`, `authorization`, `password`, `secret`, `api_key`).

## 13. Error Handling
- Missing `GEMINI_API_KEY` yields a structured SSE `error` event without crashing.
- MCP timeouts and HTTP errors are caught by `MCPClientBridge` and surfaced cleanly.

## 14. Deployment Architecture
- **Render**: `render.yaml` runs `python -m backend.app.deploy_init && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'` with `AUTO_MIGRATE_ON_STARTUP=false`.
- **Vercel**: `frontend/vercel.json` builds Next.js with `NEXT_PUBLIC_API_URL` pointing to Render.

## 15. Technology Choices
- FastAPI + SQLAlchemy 2.0 + Alembic for typed, PostgreSQL-compatible persistence.
- `mcp` Python SDK (`stateless_http=True`) for standard Streamable HTTP compatibility.

## 16. Voice Interaction Flow (Frontend)
- Implemented in `frontend/src/lib/useVoiceChat.ts` and `frontend/src/app/chat/page.tsx` using native browser Web Speech APIs (no external voice APIs).
- **Voice Input**: `SpeechRecognition` / `webkitSpeechRecognition` (`en-IN`, `hi-IN`) inserts transcribed text into the chat input for user review/editing without auto-sending.
- **Voice Output**: `window.speechSynthesis` / `SpeechSynthesisUtterance` with `autoSpeak` enabled by default. `feedStreamText()` queues complete sentences as they arrive, strips Markdown syntax, stops previous playback on new messages or `Stop`, and preserves manual `Speak` / `Stop` controls on assistant messages.

## 17. Trade-offs & Limitations
- In-memory `_SESSION_HISTORY` and `threading.Timer` order simulator are single-instance and reset on Render free-tier restarts.
- Web Speech API availability and voice quality vary across browsers and operating systems.
