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
