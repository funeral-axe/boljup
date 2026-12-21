import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from agents import orchestrator as o
from services.contracts import ToolFailure


class RoutingTests(unittest.TestCase):
    def test_weather(self):
        self.assertEqual(o.fallback("Weather in Astana?",{})["city"],"Astana")

    def test_country(self):
        self.assertEqual(o.fallback("Weather in Paris, France?",{})["city"],"Paris, France")

    def test_followup_tomorrow(self):
        self.assertEqual(o.fallback("And tomorrow?",{"intent":"weather","city":"Astana"}),
                         {"intent":"weather","city":"Astana","day":"tomorrow","topic":""})

    def test_new_weather_does_not_reuse_stale_city(self):
        self.assertEqual(o.fallback("What's the weather?",{"intent":"weather","city":"London"})["city"],"")

    def test_pending_city(self):
        memory = o.next_memory({},o.fallback("Weather?",{}))
        self.assertEqual(o.fallback("Astana",memory)["city"],"Astana")

    def test_pending_tomorrow(self):
        memory = o.next_memory({},o.fallback("Will it rain tomorrow?",{}))
        self.assertEqual(o.fallback("Astana",memory)["day"],"tomorrow")

    def test_news(self):
        self.assertEqual(o.fallback("Latest AI news",{})["topic"],"AI")

    def test_news_followup(self):
        self.assertEqual(o.fallback("And about Python?",{"intent":"news","topic":"AI"})["topic"],"Python")

    def test_fresh_headlines_reset_topic(self):
        p = o.fallback("Latest headlines",{"intent":"news","topic":"AI"})
        self.assertEqual(o.next_memory({"topic":"AI"},p)["topic"],"")

    def test_both(self):
        p = o.fallback("Weather in Astana and AI news",{})
        self.assertEqual((p["intent"],p["city"],p["topic"]),("both","Astana","AI"))

    def test_both_followup_tomorrow_only_weather(self):
        p = o.fallback("And tomorrow?",{"intent":"both","city":"London","topic":"AI"})
        self.assertEqual(p["intent"],"weather")

    def test_russian(self):
        p = o.fallback("Какая погода в Астане завтра?",{})
        self.assertEqual((p["city"],p["day"]),("Астане","tomorrow"))

    def test_unrelated(self):
        self.assertEqual(o.fallback("2+2",{})["intent"],"other")

    def test_model_plan_validation(self):
        with self.assertRaises(ValueError):
            o.validate_plan({"intent":"system_command"})

    def test_no_news_city_leak(self):
        p = o.fallback("Latest AI news",{"intent":"weather","city":"Astana"})
        self.assertEqual(p["city"],"")


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_partial(self):
        async def fake(service,args):
            if service=="weather":
                raise ToolFailure("upstream_unavailable",True)
            return {"articles":[]}
        r = await o.execute({"intent":"both","city":"Astana","day":"today","topic":"AI"},"en",transport=fake)
        self.assertEqual(r[0]["attempts"],2)
        self.assertIn("error",r[0])
        self.assertIn("data",r[1])

    async def test_news_failure_keeps_weather(self):
        async def fake(service,args):
            if service=="news":
                raise ToolFailure("upstream_timeout",True)
            return {"city":"Astana"}
        r = await o.execute({"intent":"both","city":"Astana","day":"today","topic":"AI"},"en",transport=fake)
        self.assertIn("data",r[0])
        self.assertEqual(r[1]["error"],"upstream_timeout")

    async def test_unknown_city_no_retry(self):
        fake = AsyncMock(side_effect=ToolFailure("city_not_found"))
        r = await o.run_agent("weather",{},transport=fake)
        self.assertEqual(r["attempts"],1)
        self.assertEqual(r["error"],"city_not_found")
        self.assertEqual(fake.await_count,1)

    async def test_retry_recovers(self):
        fake = AsyncMock(side_effect=[ToolFailure("tool_timeout",True),{"city":"Astana"}])
        r = await o.run_agent("weather",{},transport=fake)
        self.assertEqual(r["attempts"],2)
        self.assertEqual(r["data"]["city"],"Astana")

    async def test_parallel(self):
        both = asyncio.Event()
        started = []
        async def fake(service,args):
            started.append(service)
            if len(started)==2: both.set()
            await asyncio.wait_for(both.wait(),1)
            return {"service":service}
        results = await o.execute({"intent":"both","city":"Astana","day":"today","topic":"AI"},"en",transport=fake)
        self.assertTrue(all("data" in r for r in results))

    async def test_unavailable_model_falls_back(self):
        with patch.object(o,"model_plan",AsyncMock(side_effect=ConnectionError)):
            result = await o.answer_async("Weather in Astana?",{},transport=AsyncMock(return_value={}))
        self.assertEqual(result["router"],"Rule fallback")
        self.assertEqual(result["notice"],"router_unavailable")

    async def test_progress_and_no_fake_news(self):
        events = []
        r = await o.answer_async("Latest news",{},events.append,False,AsyncMock(return_value={"articles":[]}))
        self.assertEqual(r["results"][0]["data"]["articles"],[])
        self.assertEqual([x["stage"] for x in events],["planning","planned","tool_start","tool_done","complete"])

    async def test_unsupported_date(self):
        r = await o.answer_async("Weather in Astana next week?",{},use_model=False,transport=AsyncMock())
        self.assertEqual(r["notice"],"unsupported_day")
        self.assertEqual(r["results"],[])

    async def test_other_no_tool(self):
        fake = AsyncMock()
        await o.answer_async("2+2",{},use_model=False,transport=fake)
        fake.assert_not_awaited()

    async def test_missing_city_no_tool(self):
        fake = AsyncMock()
        r = await o.answer_async("Weather?",{},use_model=False,transport=fake)
        fake.assert_not_awaited()
        self.assertTrue(r["memory"]["pending_city"])

    async def test_model_cannot_change_explicit_city(self):
        with patch.object(o,"model_plan",AsyncMock(return_value={"intent":"weather","city":"Athens","day":"today","topic":""})):
            p,_,_ = await o.plan("Weather in Atlantis?",{})
        self.assertEqual(p["city"],"Atlantis")


if __name__=="__main__":
    unittest.main()
