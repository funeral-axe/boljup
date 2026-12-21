"""Streamlit rendering tests with explicit synthetic fixtures (never live data)."""
import unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from services.contracts import ToolFailure

APP = str(Path(__file__).resolve().parents[1]/"app.py")


def weather_fixture(args):
    return {"city":args["city"],"country":"Kazakhstan","timezone":"Asia/Almaty",
            "daily":{"time":"2026-12-21","weather_code":3,"temperature_2m_max":-5,
                     "temperature_2m_min":-15,"precipitation_probability_max":20},
            "current":None if args["day"]=="tomorrow" else {"time":"2026-12-21T13:00",
                "temperature_2m":-10,"weather_code":3,"apparent_temperature":-15,"wind_speed_10m":5},
            "source":"https://open-meteo.com/"}


class UITests(unittest.TestCase):
    def app(self):
        app = AppTest.from_file(APP,default_timeout=15).run()
        self.assertFalse(app.exception)
        app.toggle[0].set_value(False).run()
        return app

    def test_multiturn_render(self):
        async def fake(service,args):
            return weather_fixture(args)
        with patch("agents.orchestrator.call",fake):
            app = self.app()
            app.chat_input[0].set_value("Weather in Astana?").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[0].value,"-10 °C")
            app.chat_input[0].set_value("And tomorrow?").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[-3].label,"Maximum")
            self.assertEqual(app.session_state["memory"]["city"],"Astana")

    def test_partial_renders_warning_and_metrics(self):
        async def fake(service,args):
            if service=="news":
                raise ToolFailure("upstream_unavailable",True)
            return weather_fixture(args)
        with patch("agents.orchestrator.call",fake):
            app = self.app()
            app.chat_input[0].set_value("Weather in Astana and AI news").run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.metric),3)
            self.assertTrue(any("temporarily unavailable" in x.value for x in app.warning))
            self.assertTrue(any("Partial response" in x.value for x in app.info))

    def test_no_matching_news(self):
        async def fake(service,args):
            return {"topic":args["topic"],"articles":[],"fetched_at":datetime.now(timezone.utc).isoformat()}
        with patch("agents.orchestrator.call",fake):
            app = self.app()
            app.chat_input[0].set_value("News about xyz123").run()
            self.assertFalse(app.exception)
            self.assertTrue(any("No matching articles" in x.value for x in app.info))
