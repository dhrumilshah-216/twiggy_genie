import json
import uuid
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from backend.app.agent.genie_agent import get_session_history, run_agent_turn
from backend.app.agent.mcp_client import MCPClientBridge
from backend.app.config import get_settings
from backend.app.models.user import User
from backend.app.security.dependencies import get_current_user

router = APIRouter(prefix="/api/chat", tags=["chat"])
_bearer = HTTPBearer(auto_error=False)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=100)


@router.post("")
async def chat_stream(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
):
    """Stream Genie's assistant responses and tool-call trace over SSE."""
    settings = get_settings()
    session_id = payload.session_id or str(uuid.uuid4())
    raw_token = credentials.credentials if credentials else ""

    mcp_bridge = MCPClientBridge(
        mcp_url=settings.MCP_SERVER_URL,
        bearer_token=raw_token,
    )

    async def event_generator():
        yield f"data: {json.dumps({'type': 'session', 'session_id': session_id})}\n\n"
        async for event in run_agent_turn(
            user_id=current_user.id,
            session_id=session_id,
            user_message=payload.message,
            profile=current_user.profile,
            mcp_bridge=mcp_bridge,
        ):
            yield f"data: {json.dumps(event)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/{session_id}")
def get_chat_history(
    session_id: str,
    current_user: User = Depends(get_current_user),
):
    """Retrieve conversation history for the authenticated user's session."""
    return {
        "session_id": session_id,
        "messages": get_session_history(current_user.id, session_id),
    }
