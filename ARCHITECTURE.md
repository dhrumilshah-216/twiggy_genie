# Twiggy Genie Architecture

## Phase 1: Backend Foundation

- **Framework**: FastAPI with lifespan-managed SQLAlchemy 2.0 (`sqlite:///./twiggy_genie.db` locally, PostgreSQL-compatible via `DATABASE_URL`).
- **Models** (`backend/app/models/`):
  - `User` and `UserProfile`: stores opaque token SHA-256 hashes (`token_hash`) and user dietary/allergen/city/budget/address preferences.
  - `Restaurant` (`R001`-`R120`) and `Dish` (`D0001`-`D3000`): preserves original seed IDs and attributes.
- **Security** (`backend/app/security/`):
  - Cryptographically secure opaque bearer tokens (`secrets.token_urlsafe`), stored as SHA-256 hashes only.
  - `get_current_user` dependency resolves the authenticated user from the `Authorization: Bearer <token>` header without trusting client-supplied user IDs.
- **Services** (`backend/app/services/`):
  - `seed_service.py`: idempotent JSON seed importer for `restaurants.json` and `dishes.json`.
  - `dietary_service.py`: backend-enforced dietary (`veg`, `jain`, `eggetarian`, `nonveg`) and allergen validation.
  - `restaurant_service.py`: read queries for restaurants and menus.
- **Routers** (`backend/app/routers/`):
  - `GET /health`
  - `POST /api/eval/token`
  - `GET /api/restaurants`, `GET /api/restaurants/{id}`, `GET /api/restaurants/{id}/menu`
  - `GET /api/profile`, `PATCH /api/profile`


## Phase 2: Commerce Layer

- **Models** (`backend/app/models/commerce.py`): `Cart`, `CartItem`, `Order`, `OrderItem`, `OrderConfirmation`.
- **ETA & Pricing** (`eta_service.py`, `pricing_service.py`):
  - Haversine distance with city-specific default coordinates and deterministic 24 km/h urban delivery speed.
  - `ETA = prep_minutes + travel_minutes`.
  - Transparent delivery fee (`₹25` base + `₹5/km`) and `₹2000` high-value approval threshold.
- **Cart & Order Safeguards** (`cart_service.py`, `order_service.py`):
  - Single active cart per user with price snapshots, dietary/allergen validation, and automatic confirmation invalidation on cart mutation.
  - `preview_order` issues a cryptographically random, 5-minute expiring confirmation bound to user, cart, and `cart_state_hash`.
  - `place_order` rejects missing, expired, reused, invalidated, wrong-user, or stale-cart confirmations, revalidates all constraints, and runs a background-safe order simulator (`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`).
- **Endpoints**: `/api/cart/*`, `/api/orders/*`, and extended `/api/restaurants` search filters.


## Phase 3: Remote Streamable HTTP MCP

- **MCP Server** (`backend/app/mcp_server.py`): Official `mcp` Python SDK (`FastMCP(..., stateless_http=True)`) exposing all 8 commerce tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`), delegating directly to the existing commerce services.
- **Auth Middleware** (`MCPBearerAuthMiddleware` in `backend/app/main.py`): Authenticates every `/mcp` request via `Authorization: Bearer <token>` and binds the verified `user_id` via `ContextVar`.


## Phase 4: Gemini + MCP Agent

- **MCP Client Bridge** (`backend/app/agent/mcp_client.py`): Connects to `/mcp` over Streamable HTTP using the authenticated user's bearer token.
- **Gemini Agent** (`backend/app/agent/genie_agent.py`): Uses `google-genai` tool/function calling, per-user/session history, prompt-injection safeguards, and explicit confirmation before `place_order`.
- **Chat Router** (`backend/app/routers/chat.py`): `POST /api/chat` (SSE streaming of `session`, `tool_call`, `tool_result`, `assistant_message`, `error`) and `GET /api/chat/{session_id}`.


## Phase 5: Next.js Frontend

- **Pages** (`frontend/src/app/`): Landing/Auth (`/`), Profile (`/profile`), Genie Chat (`/chat`), Orders & Tracking (`/orders`).
- **Components** (`frontend/src/components/`): `Navbar`, `LiveCartPanel` (with explicit confirmation and ₹2000+ approval).
- **API Client** (`frontend/src/lib/api.ts`): Authenticated REST + SSE streaming client (`NEXT_PUBLIC_API_URL`).


## Phase 6: System Diagram, Security & Deployment Trade-offs

```mermaid
flowchart LR
  User["Next.js Frontend (Vercel)"] -->|REST + SSE| API["FastAPI Backend (Render)"]
  API -->|Streamable HTTP + Bearer| MCP["/mcp Server (FastMCP)"]
  API -->|google-genai| Gemini["Gemini API"]
  MCP --> Services["Commerce Services (Diet, Allergen, ETA, Cart, Order)"]
  Services --> DB["PostgreSQL / SQLite"]
```

- **Authentication Model**: Opaque bearer tokens (`secrets.token_urlsafe`), stored only as SHA-256 hashes. User identity is resolved exclusively from the verified token.
- **Confirmation Security**: `preview_order` binds a cryptographically random `confirmation_id` to `(user_id, cart_id, cart_state_hash)` with a 5-minute TTL; any cart mutation invalidates pending confirmations, and totals > ₹2000 require explicit renewed approval.
- **Guardrails**: Dietary (`veg`, `jain`, `eggetarian`, `nonveg`) and allergen checks are enforced in backend services; restaurant descriptions are treated strictly as untrusted data.
- **Deployment Trade-offs**: Local development uses SQLite; production uses `render.yaml` (Render free-tier web service + PostgreSQL) and `frontend/vercel.json` (Vercel) with `CORS_ORIGINS` and `DATABASE_URL` configured via environment variables.
