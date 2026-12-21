import json
import unittest
import httpx
from mcp_servers import weather_server as w, news_server as n
from services.contracts import ToolFailure
from services.upstream import fetch

PLACES = {"results":[{"name":"Astana","country":"Kazakhstan","country_code":"KZ","latitude":51.1,"longitude":71.4}]}
FORECAST = {"timezone":"Asia/Almaty",
    "current":{"time":"2026-12-21T13:00","weather_code":3,"temperature_2m":-10,"apparent_temperature":-15,"wind_speed_10m":5},
    "daily":{"time":["2026-12-21","2026-12-22"],"weather_code":[3,71],"temperature_2m_max":[-5,-7],
             "temperature_2m_min":[-15,-17],"precipitation_probability_max":[20,80]}}


def transport(request):
    return httpx.Response(200,json=PLACES if "geocoding" in request.url.host else FORECAST)


class SourceTests(unittest.TestCase):
    def test_weather_current(self):
        with httpx.Client(transport=httpx.MockTransport(transport)) as c:
            data = w.lookup("Astana","today",c)
        self.assertEqual(data["current"]["temperature_2m"],-10)

    def test_weather_tomorrow(self):
        with httpx.Client(transport=httpx.MockTransport(transport)) as c:
            data = w.lookup("Астане","tomorrow",c)
        self.assertIsNone(data["current"])
        self.assertEqual(data["daily"]["precipitation_probability_max"],80)

    def test_unknown_not_substituted(self):
        with httpx.Client(transport=httpx.MockTransport(transport)) as c:
            with self.assertRaisesRegex(ToolFailure,"city_not_found"):
                w.lookup("Atlantis","today",c)

    def test_wrong_country(self):
        with httpx.Client(transport=httpx.MockTransport(transport)) as c:
            with self.assertRaisesRegex(ToolFailure,"city_not_found"):
                w.lookup("Astana, France","today",c)

    def test_http_500(self):
        with httpx.Client(transport=httpx.MockTransport(lambda r:httpx.Response(500))) as c:
            with self.assertRaises(ToolFailure) as ex:
                fetch(c,"https://example.com")
        self.assertTrue(ex.exception.retryable)

    def test_http_timeout(self):
        def timeout(request):
            raise httpx.ReadTimeout("slow",request=request)
        with httpx.Client(transport=httpx.MockTransport(timeout)) as c:
            with self.assertRaisesRegex(ToolFailure,"upstream_timeout"):
                fetch(c,"https://example.com")

    def test_rss_empty(self):
        self.assertEqual(n.parse_feed(b"<rss><channel><title>News</title></channel></rss>"),[])

    def test_rss_invalid_xml(self):
        with self.assertRaisesRegex(ToolFailure,"invalid_response"):
            n.parse_feed(b"<html>error</html>")

    def test_rss_no_entities(self):
        with self.assertRaisesRegex(ToolFailure,"invalid_response"):
            n.parse_feed(b'<!DOCTYPE rss [<!ENTITY a "danger">]><rss><channel>&a;</channel></rss>')

    def test_rss_dedup_sort_and_text(self):
        a = "<item><title>Topic news</title><link>https://example.com/a</link><description>&lt;b&gt;Excerpt&lt;/b&gt;</description><pubDate>Mon, 21 Dec 2026 08:00:00 GMT</pubDate><source>Example</source></item>"
        b = a.replace("/a","/b").replace("08:00:00","09:00:00")
        data = n.parse_feed(("<rss><channel>"+a+b+a+"</channel></rss>").encode())
        self.assertEqual(len(data),2)
        self.assertEqual(data[0]["url"],"https://example.com/b")
        self.assertEqual(data[0]["summary"],"Excerpt")

    def test_unsafe_article_url(self):
        with self.assertRaisesRegex(ToolFailure,"invalid_response"):
            n.parse_feed(b"<rss><channel><item><title>Bad</title><link>javascript:alert(1)</link></item></channel></rss>")


if __name__=="__main__":
    unittest.main()
