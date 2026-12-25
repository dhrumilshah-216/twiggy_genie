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
