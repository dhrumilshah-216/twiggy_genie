import json
import anyio
import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from backend.app.main import create_app


def _parse_tool_json(result):
    assert result.isError is False, f"Unexpected tool error: {result.content}"
    if getattr(result, "structuredContent", None) and "result" in result.structuredContent:
        return result.structuredContent["result"]
    assert result.content, "Expected tool content"
    return json.loads(result.content[0].text)


def test_mcp_unauthenticated_rejected(client):
    resp = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp.status_code == 401

    bad = client.post(
        "/mcp",
        headers={"Authorization": "Bearer invalid-token"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert bad.status_code == 401


@pytest.mark.anyio
async def test_mcp_all_eight_tools_and_safeguards(client, engine, monkeypatch):
    from sqlalchemy.orm import sessionmaker
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr("backend.app.main.SessionLocal", TestSession)
    monkeypatch.setattr("backend.app.mcp_server.SessionLocal", TestSession)

    # Create two users via /api/eval/token
    tok_a = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["gluten"], "city": "Bengaluru", "budget": 5000},
    ).json()["token"]
    tok_b = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 5000},
    ).json()["token"]

    app = create_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://localhost:8000",
            headers={"Authorization": f"Bearer {tok_a}"},
        ) as http_a:
            async with streamable_http_client("http://localhost:8000/mcp", http_client=http_a) as (
                read_a,
                write_a,
                _,
            ):
                async with ClientSession(read_a, write_a) as session_a:
                    await session_a.initialize()

                    tools_resp = await session_a.list_tools()
                    tool_names = {t.name for t in tools_resp.tools}
                    assert tool_names == {
                        "search_restaurants",
                        "get_menu",
                        "add_to_cart",
                        "view_cart",
                        "preview_order",
                        "place_order",
                        "track_order",
                        "cancel_order",
                    }

                    # 1. search_restaurants
                    rests = _parse_tool_json(
                        await session_a.call_tool("search_restaurants", {"city": "Bengaluru"})
                    )
                    assert len(rests) > 0
                    assert all(r["is_open"] is True for r in rests)

                    # 2. get_menu
                    menu = _parse_tool_json(
                        await session_a.call_tool("get_menu", {"restaurant_id": "R001"})
                    )
                    assert len(menu) == 25

                    # Unsafe diet (D0002 is nonveg) -> MCP tool error
                    unsafe_diet = await session_a.call_tool(
                        "add_to_cart", {"dish_id": "D0002", "quantity": 1}
                    )
                    assert unsafe_diet.isError is True

                    # Unsafe allergen (D0003 has gluten) -> MCP tool error
                    unsafe_allergen = await session_a.call_tool(
                        "add_to_cart", {"dish_id": "D0003", "quantity": 1}
                    )
                    assert unsafe_allergen.isError is True

                    # 3. add_to_cart (D0001 is veg, no allergens)
                    cart = _parse_tool_json(
                        await session_a.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
                    )
                    assert cart["restaurant_id"] == "R001"
                    assert cart["subtotal"] == 343.0

                    # 4. view_cart
                    viewed = _parse_tool_json(await session_a.call_tool("view_cart", {}))
                    assert viewed["subtotal"] == 343.0

                    # 5. preview_order
                    prev1 = _parse_tool_json(await session_a.call_tool("preview_order", {}))
                    conf_id1 = prev1["confirmation_id"]

                    # Cart mutation invalidates conf_id1
                    await session_a.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
                    stale = await session_a.call_tool(
                        "place_order", {"confirmation_id": conf_id1}
                    )
                    assert stale.isError is True

                    # Fresh preview_order
                    prev2 = _parse_tool_json(await session_a.call_tool("preview_order", {}))
                    conf_id2 = prev2["confirmation_id"]

                    # Cross-user check with User B
                    async with httpx.AsyncClient(
                        transport=transport,
                        base_url="http://localhost:8000",
                        headers={"Authorization": f"Bearer {tok_b}"},
                    ) as http_b:
                        async with streamable_http_client(
                            "http://localhost:8000/mcp", http_client=http_b
                        ) as (read_b, write_b, _):
                            async with ClientSession(read_b, write_b) as session_b:
                                await session_b.initialize()
                                cross_place = await session_b.call_tool(
                                    "place_order", {"confirmation_id": conf_id2}
                                )
                                assert cross_place.isError is True

                    # 6. place_order
                    order = _parse_tool_json(
                        await session_a.call_tool("place_order", {"confirmation_id": conf_id2})
                    )
                    order_id = order["id"]
                    assert order["status"] == "PLACED"

                    # Replay fails
                    replay = await session_a.call_tool(
                        "place_order", {"confirmation_id": conf_id2}
                    )
                    assert replay.isError is True

                    # 7. track_order
                    tracked = _parse_tool_json(
                        await session_a.call_tool("track_order", {"order_id": order_id})
                    )
                    assert tracked["id"] == order_id

                    # 8. cancel_order
                    cancelled = _parse_tool_json(
                        await session_a.call_tool("cancel_order", {"order_id": order_id})
                    )
                    assert cancelled["status"] == "CANCELLED"
