# Twiggy Genie

### Order food from any AI assistant, over MCP

## Running the Backend

1. Create and activate a virtual environment, then install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```
2. Copy `.env.example` to `.env` if needed:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Start the FastAPI server (seeds the database automatically on startup):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
   ```

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
```

## Connecting via MCP Inspector

- **Transport**: Streamable HTTP
- **URL**: `http://localhost:8000/mcp`
- **Header**: `Authorization: Bearer <token>` (obtain a token from `POST /api/eval/token`)
- **Tools**: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

## Running the Frontend

```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run dev
```

## Test-Token & Login Instructions

1. Generate a fresh user and bearer token:
   ```powershell
   Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/eval/token `
     -ContentType "application/json" `
     -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":600}'
   ```
2. Use the returned `token` in `Authorization: Bearer <token>` or paste it into the "Sign In with Token" box on the frontend (`http://localhost:3000`).

## API & MCP Tools

- **REST**: `GET /health`, `POST /api/eval/token`, `GET/PATCH /api/profile`, `GET /api/restaurants`, `GET /api/restaurants/{id}`, `GET /api/restaurants/{id}/menu`, `GET/POST/PATCH/DELETE /api/cart/*`, `POST /api/orders/preview`, `POST/GET /api/orders`, `POST /api/orders/{id}/cancel`, `POST /api/chat` (SSE), `GET /api/chat/{session_id}`.
- **MCP (`/mcp`, Streamable HTTP)**: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

## Feature Status

- Backend API, SQLite/PostgreSQL models, idempotent JSON seeder (120 restaurants, 3,000 dishes): **Complete**
- Cart, ordering, ETA, pricing, ₹2000+ approval, confirmation safeguards, order simulator: **Complete**
- Remote Streamable HTTP MCP server (`/mcp`) with Bearer auth: **Complete**
- Gemini AI ordering agent (`POST /api/chat` SSE + MCP client bridge): **Complete**
- Next.js App Router + TypeScript + Tailwind CSS frontend: **Complete**
- Deployment configs (`render.yaml`, `frontend/vercel.json`): **Ready for manual deploy**

## Actual Evaluation Results

Measured by running `.\.venv\Scripts\python.exe -m backend.eval.run_eval` against `data/seed/intents.json`:
- **Scenarios Run**: 30
- **Task Success Rate**: 100.0% (1.0)
- **Constraint Violation Rate**: 0.0% (0.0)
- **Average Tool Calls**: 6.53
- **Average Latency**: 238.56 ms
- **Estimated LLM Cost**: \$0.00 (deterministic MCP evaluation)

## AI Usage Disclosure

Built with AI-assisted coding (Antigravity / Gemini) for architecture scaffolding, FastAPI/MCP/Next.js implementation, and test generation. All tests, builds, and evaluation metrics were executed and verified locally.
