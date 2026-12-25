import json
from types import SimpleNamespace
import httpx
import pytest
from google.genai import types

from backend.app.agent.genie_agent import (
    _sanitize_args,
    build_system_instruction,
    get_session_history,
    run_agent_turn,
)
from backend.app.agent.mcp_client import MCPClientBridge, MCPClientError
from backend.app.main import create_app


class _FakeModels:
    def __init__(self, scripted_responses):
        self._responses = list(scripted_responses)

    def generate_content(self, model, contents, config):
        if not self._responses:
            raise RuntimeError("No more scripted responses")
        return self._responses.pop(0)


class _FakeGeminiClient:
    def __init__(self, scripted_responses):
        self.models = _FakeModels(scripted_responses)


def _text_response(text: str):
    content = types.Content(role="model", parts=[types.Part.from_text(text=text)])
    return SimpleNamespace(candidates=[SimpleNamespace(content=content)])


def _tool_call_response(name: str, args: dict):
    part = types.Part.from_function_call(name=name, args=args)
    content = types.Content(role="model", parts=[part])
    return SimpleNamespace(candidates=[SimpleNamespace(content=content)])


def test_chat_requires_auth(client):
    resp = client.post("/api/chat", json={"message": "Order dosa"})
    assert resp.status_code == 401


def test_missing_gemini_api_key_returns_clear_error(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    from backend.app.config import get_settings
    get_settings.cache_clear()

    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    ).json()["token"]

    resp = client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {tok}"},
        json={"message": "Order dosa"},
    )
    assert resp.status_code == 200
    assert "GEMINI_API_KEY is not configured" in resp.text


def test_sanitize_args_and_system_instruction():
    sanitized = _sanitize_args({"dish_id": "D0001", "token": "secret-123"})
    assert sanitized == {"dish_id": "D0001", "token": "***"}

    instr = build_system_instruction(None)
    assert "untrusted data" in instr
    assert "preview_order" in instr


@pytest.mark.anyio
async def test_multi_turn_agent_with_real_mcp_and_confirmation(client, engine, monkeypatch):
    from sqlalchemy.orm import sessionmaker
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr("backend.app.main.SessionLocal", TestSession)
    monkeypatch.setattr("backend.app.mcp_server.SessionLocal", TestSession)

    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 2000},
    ).json()["token"]

    app = create_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        bridge = MCPClientBridge(
            mcp_url="http://localhost:8000/mcp",
            bearer_token=tok,
            http_client_factory=lambda t: httpx.AsyncClient(
                transport=transport,
                base_url="http://localhost:8000",
                headers={"Authorization": f"Bearer {t}"},
            ),
        )

        # Turn 1: Add D0001
        fake_gemini_1 = _FakeGeminiClient([
            _tool_call_response("add_to_cart", {"dish_id": "D0001", "quantity": 1}),
            _text_response("Added 1x Mysore Masala Dosa to your cart."),
        ])
        events_1 = [
            ev async for ev in run_agent_turn(
                user_id="u1", session_id="s1", user_message="Add Mysore Masala Dosa",
                profile=None, mcp_bridge=bridge, gemini_client=fake_gemini_1,
            )
        ]
        assert any(e["type"] == "tool_result" and e["tool"] == "add_to_cart" and e["status"] == "ok" for e in events_1)
        assert events_1[-1]["type"] == "assistant_message"

        # Turn 2: "make it two" + preview_order
        fake_gemini_2 = _FakeGeminiClient([
            _tool_call_response("add_to_cart", {"dish_id": "D0001", "quantity": 1}),
            _tool_call_response("preview_order", {}),
            _text_response("Your cart has 2x Mysore Masala Dosa. Reply yes to confirm."),
        ])
        events_2 = [
            ev async for ev in run_agent_turn(
                user_id="u1", session_id="s1", user_message="make it two and preview",
                profile=None, mcp_bridge=bridge, gemini_client=fake_gemini_2,
            )
        ]
        prev_event = next(e for e in events_2 if e["type"] == "tool_result" and e["tool"] == "preview_order")
        assert prev_event["status"] == "ok"
        conf_id = json.loads(prev_event["summary"])["confirmation_id"]

        # Turn 3: Explicit confirmation -> place_order
        fake_gemini_3 = _FakeGeminiClient([
            _tool_call_response("place_order", {"confirmation_id": conf_id}),
            _text_response("Order placed!"),
        ])
        events_3 = [
            ev async for ev in run_agent_turn(
                user_id="u1", session_id="s1", user_message="Yes, place the order",
                profile=None, mcp_bridge=bridge, gemini_client=fake_gemini_3,
            )
        ]
        place_event = next(e for e in events_3 if e["type"] == "tool_result" and e["tool"] == "place_order")
        assert place_event["status"] == "ok"
        assert len(get_session_history("u1", "s1")) == 6
        assert get_session_history("u2", "s1") == []
