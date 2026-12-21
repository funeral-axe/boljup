"""MCP stdio integration. Each attempt has a deadline including initialization."""
import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path
from services.contracts import ToolFailure

ROOT = Path(__file__).resolve().parents[1]
TOOL_TIMEOUT = 15.0


async def _invoke(cfg, arguments, timeout):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    import anyio
    params = StdioServerParameters(command=sys.executable, args=["-m", cfg["module"]], cwd=str(ROOT))
    # Keep the timeout in the same task as the AnyIO transport context.
    with anyio.fail_after(timeout):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=timeout)) as session:
                await session.initialize()
                advertised = await session.list_tools()
                if cfg["tool"] not in [t.name for t in advertised.tools]:
                    raise ToolFailure("tool_not_found")
                result = await session.call_tool(cfg["tool"], arguments)
                if result.isError:
                    raise ToolFailure("tool_error")
                payload = result.structuredContent
                if payload is None:
                    payload = json.loads(next(x.text for x in result.content if x.type == "text"))
                if not isinstance(payload, dict) or not isinstance(payload.get("ok"), bool):
                    raise ToolFailure("invalid_response")
                if not payload["ok"]:
                    raise ToolFailure(str(payload.get("code", "tool_error")), payload.get("retryable") is True)
                if not isinstance(payload.get("data"), dict):
                    raise ToolFailure("invalid_response")
                return payload["data"]


def _nested_failure(exc):
    if isinstance(exc, ToolFailure):
        return exc
    # AnyIO can wrap errors from a task group; compatible with Python 3.10.
    for child in getattr(exc, "exceptions", []):
        found = _nested_failure(child)
        if found:
            return found
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        return ToolFailure("tool_timeout", True)
    return None


async def call(service, arguments, *, timeout=TOOL_TIMEOUT, config=None):
    cfg = (config if config is not None else json.loads(
        (ROOT / "mcp_config/servers.json").read_text(encoding="utf-8")))[service]
    try:
        return await _invoke(cfg, arguments, timeout)
    except Exception as exc:
        raise (_nested_failure(exc) or ToolFailure("mcp_unavailable", True)) from exc
