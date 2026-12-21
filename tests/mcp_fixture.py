"""Local MCP test process. No network calls."""
import asyncio
from mcp.server.fastmcp import FastMCP
from services.contracts import ok, fail
mcp = FastMCP("Boljup test fixture")

@mcp.tool()
async def probe(mode: str = "ok") -> dict:
    if mode == "fail":
        return fail("city_not_found")
    if mode == "slow":
        await asyncio.sleep(30)
    return ok({"mode":mode})

if __name__ == "__main__":
    mcp.run(transport="stdio")
