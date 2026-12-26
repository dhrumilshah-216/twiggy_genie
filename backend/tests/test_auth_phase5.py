import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from backend.app.main import create_app


def test_profile_updates_persist_across_login_rotation(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Neha",
            "email": "neha@example.com",
            "password": "Password123!",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["gluten"],
            "budget": 500,
        },
    )
    assert signup.status_code == 201
    tok1 = signup.json()["token"]

    patch = client.patch(
        "/api/profile",
        headers={"Authorization": f"Bearer {tok1}"},
        json={"address": "MG Road, Bengaluru", "budget": 900},
    )
    assert patch.status_code == 200

    login = client.post(
        "/api/auth/login",
        json={"email": "neha@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    tok2 = login.json()["token"]

    prof = client.get("/api/profile", headers={"Authorization": f"Bearer {tok2}"})
    assert prof.status_code == 200
    assert prof.json()["address"] == "MG Road, Bengaluru"
    assert prof.json()["budget"] == 900.0


@pytest.mark.anyio
async def test_registered_account_works_with_mcp_and_revoked_on_logout(client, engine, monkeypatch):
    from sqlalchemy.orm import sessionmaker
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr("backend.app.main.SessionLocal", TestSession)
    monkeypatch.setattr("backend.app.mcp_server.SessionLocal", TestSession)

    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Vikram",
            "email": "vikram@example.com",
            "password": "Password123!",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": [],
            "budget": 1000,
        },
    )
    token = signup.json()["token"]

    app = create_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
            headers={"Authorization": f"Bearer {token}"},
        ) as http_client:
            async with streamable_http_client("http://localhost:8000/mcp", http_client=http_client) as (
                read_s,
                write_s,
                _,
            ):
                async with ClientSession(read_s, write_s) as session:
                    await session.initialize()
                    res = await session.call_tool("view_cart", {})
                    assert res.isError is False

    # Logout revokes token for both REST and MCP
    logout = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 200

    mcp_after = client.post(
        "/mcp",
        headers={"Authorization": f"Bearer {token}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert mcp_after.status_code == 401
