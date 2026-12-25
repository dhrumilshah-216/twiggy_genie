from typing import Any
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


class MCPClientError(Exception):
    """Raised when an MCP connection or tool call fails."""


class MCPClientBridge:
    """Connects to the remote Streamable HTTP MCP server on behalf of an authenticated user."""

    def __init__(
        self,
        mcp_url: str,
        bearer_token: str,
        timeout_seconds: float = 20.0,
        http_client_factory: Any = None,
    ):
        self.mcp_url = mcp_url
        self.bearer_token = bearer_token
        self.timeout_seconds = timeout_seconds
        self.http_client_factory = http_client_factory

    def _build_http_client(self) -> httpx.AsyncClient:
        if self.http_client_factory is not None:
            return self.http_client_factory(self.bearer_token)
        return httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self.bearer_token}"},
            timeout=self.timeout_seconds,
        )

    async def list_tools(self) -> list[dict[str, Any]]:
        try:
            async with self._build_http_client() as http_client:
                async with streamable_http_client(self.mcp_url, http_client=http_client) as (
                    read_stream,
                    write_stream,
                    _,
                ):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        resp = await session.list_tools()
                        return [
                            {
                                "name": t.name,
                                "description": t.description or "",
                                "inputSchema": t.inputSchema or {"type": "object", "properties": {}},
                            }
                            for t in resp.tools
                        ]
        except httpx.TimeoutException as exc:
            raise MCPClientError("MCP server timed out while listing tools") from exc
        except Exception as exc:
            raise MCPClientError(f"MCP connection error: {exc}") from exc

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        args = arguments or {}
        try:
            async with self._build_http_client() as http_client:
                async with streamable_http_client(self.mcp_url, http_client=http_client) as (
                    read_stream,
                    write_stream,
                    _,
                ):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        result = await session.call_tool(name, args)
                        text_parts = [
                            getattr(c, "text", str(c))
                            for c in (result.content or [])
                        ]
                        raw_text = "\n".join(text_parts)
                        structured = getattr(result, "structuredContent", None)
                        data = (
                            structured.get("result")
                            if isinstance(structured, dict) and "result" in structured
                            else raw_text
                        )
                        return {
                            "is_error": bool(result.isError),
                            "data": data,
                            "summary": raw_text[:500] if raw_text else "OK",
                        }
        except httpx.TimeoutException as exc:
            raise MCPClientError(f"MCP tool '{name}' timed out") from exc
        except Exception as exc:
            raise MCPClientError(f"MCP tool '{name}' failed: {exc}") from exc
