import unittest
from services.mcp_client import call
from services.contracts import ToolFailure

CONFIG = {"probe":{"module":"tests.mcp_fixture","tool":"probe"}}

class MCPTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_stdio_roundtrip(self):
        result = await call("probe",{"mode":"ok"},config=CONFIG,timeout=12)
        self.assertEqual(result,{"mode":"ok"})

    async def test_structured_tool_error(self):
        with self.assertRaisesRegex(ToolFailure,"city_not_found") as ex:
            await call("probe",{"mode":"fail"},config=CONFIG,timeout=12)
        self.assertFalse(ex.exception.retryable)

    async def test_real_stdio_timeout(self):
        with self.assertRaisesRegex(ToolFailure,"tool_timeout"):
            await call("probe",{"mode":"slow"},config=CONFIG,timeout=4)

    async def test_missing_server(self):
        cfg = {"probe":{"module":"tests.nonexistent_server","tool":"probe"}}
        with self.assertRaises(ToolFailure):
            await call("probe",{},config=cfg,timeout=5)
