"""Standalone read-only Google News RSS MCP server. No LLM sees feed content."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

import httpx
from mcp.server.fastmcp import FastMCP
from services.contracts import ToolFailure, ok, fail
from services.upstream import fetch

mcp = FastMCP("Google News RSS")
BASE = "https://news.google.com/rss"


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)


def clean(value):
    parser = PlainText()
    parser.feed(value or "")
    return " ".join(" ".join(parser.parts).split())


def timestamp(value):
    try:
        dt = parsedate_to_datetime(value)
        return dt.astimezone(timezone.utc).isoformat() if dt.tzinfo else ""
    except (ValueError, TypeError, OverflowError):
        return ""


def parse_feed(raw):
    # Reject DTD/entity declarations, cap response bytes at the HTTP boundary.
    # Google RSS is UTF-8; reject unexpected UTF-16 rather than parsing it.
    try:
        text = raw.decode("utf-8-sig")
        if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper() or "\x00" in text:
            raise ValueError("unexpected XML declaration")
        root = ET.fromstring(text)
        channel = root.find("channel")
        if root.tag != "rss" or channel is None:
            raise ValueError("unexpected feed format")
    except (ET.ParseError, UnicodeError, ValueError) as exc:
        raise ToolFailure("invalid_response") from exc
    articles, seen = [], set()
    for item in channel.findall("item"):
        title = clean(item.findtext("title"))
        url = (item.findtext("link") or "").strip()
        try:
            parsed = urlparse(url)
            valid_url = parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password
        except ValueError:
            valid_url = False
        if not title or not valid_url or url in seen:
            continue
        seen.add(url)
        excerpt = clean(item.findtext("description"))
        publisher = clean(item.findtext("source"))
        if excerpt.casefold() in {title.casefold(), (title + " " + publisher).casefold(), title.removesuffix(" - " + publisher).casefold() + " " + publisher.casefold()}:
            excerpt = ""
        articles.append({"title":title[:500], "summary":excerpt[:450],
                         "publisher":clean(item.findtext("source"))[:150],
                         "published":timestamp(item.findtext("pubDate")), "url":url})
    if channel.findall("item") and not articles:
        raise ToolFailure("invalid_response")
    articles.sort(key=lambda a:a["published"], reverse=True)
    return articles[:8]


@mcp.tool()
def search_news(topic: str = "", language: str = "en") -> dict:
    """Retrieve recent RSS headlines; topic search is restricted to the past week."""
    if len(topic) > 200 or language not in ("en", "ru"):
        return fail("invalid_request")
    locale = {"en":("en-US","US","US:en"), "ru":("ru","RU","RU:ru")}[language]
    params = dict(zip(("hl","gl","ceid"), locale))
    url = BASE
    if topic.strip():
        url += "/search"
        query = topic.strip()
        if query.casefold() == "python":
            query = "Python programming language"
        params["q"] = query + " when:7d"
    try:
        with httpx.Client(follow_redirects=True, max_redirects=3,
                          headers={"User-Agent":"Boljup-Educational/2.0"}) as client:
            articles = parse_feed(fetch(client, url, params))
        return ok({"topic":topic, "articles":articles, "source":"Google News RSS",
                   "source_url":str(httpx.URL(url, params=params)),
                   "fetched_at":datetime.now(timezone.utc).isoformat()})
    except ToolFailure as exc:
        return fail(exc.code, exc.retryable)


if __name__ == "__main__":
    mcp.run(transport="stdio")
