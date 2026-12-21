"""Live integration check: independent real MCP calls, no Ollama needed."""
import asyncio
import json
import sys
from agents.orchestrator import run_agent


async def main():
    results = await asyncio.gather(
        run_agent("weather",{"city":"Astana","day":"today"}),
        run_agent("news",{"topic":"artificial intelligence","language":"en"}))
    for result in results:
        print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    passed = all("data" in r for r in results) and bool(results[1].get("data",{}).get("articles"))
    print("LIVE SMOKE PASSED" if passed else "LIVE SMOKE FAILED: see individual sources above.")
    return 0 if passed else 1


if __name__ == "__main__":
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8",errors="replace")
    raise SystemExit(asyncio.run(main()))
