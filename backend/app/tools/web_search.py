import time
import urllib.parse
from html.parser import HTMLParser
import httpx
from app.tools.registry import register_tool
from app.core.config import settings

_CACHE: dict[str, tuple[float, str]] = {}
CACHE_TTL = 300  # 5 minutes


class DDGHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results: list[dict[str, str]] = []
        self._current: dict[str, str] | None = None
        self._in_title = False
        self._in_snippet = False

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        classes = attr_dict.get("class", "").split()
        if tag == "a" and "result__snippet" in classes:
            self._in_snippet = True
        elif tag == "a" and "result__url" in classes:
            pass
        elif tag == "a" and "result__a" in classes:
            href = attr_dict.get("href", "")
            if "uddg=" in href:
                parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                href = parsed.get("uddg", [href])[0]
            self._current = {"title": "", "url": href, "snippet": ""}
            self._in_title = True

    def handle_endtag(self, tag):
        if self._in_title and tag == "a":
            self._in_title = False
        elif self._in_snippet and tag in ("a", "td", "div"):
            self._in_snippet = False
            if self._current and self._current.get("snippet"):
                self.results.append(self._current)
                self._current = None

    def handle_data(self, data):
        if self._in_title and self._current is not None:
            self._current["title"] += data
        elif self._in_snippet and self._current is not None:
            self._current["snippet"] += data


def _search_tavily(query: str, max_results: int) -> str:
    headers = {"Authorization": f"Bearer {settings.TAVILY_API_KEY}"}
    payload = {
        "query": query,
        "max_results": max_results,
        "search_depth": "basic",
    }
    with httpx.Client(timeout=10.0) as client:
        res = client.post("https://api.tavily.com/search", json=payload, headers=headers)
        res.raise_for_status()
        data = res.json()

    results = data.get("results", [])
    if not results:
        return f"No web search results found for: '{query}'"

    lines = []
    for i, item in enumerate(results[:max_results], 1):
        title = item.get("title", "No Title").strip()
        url = item.get("url", "").strip()
        snippet = item.get("content", "").strip()
        lines.append(f"[{i}] {title} — {url}\n{snippet}\n")
    return "\n".join(lines).strip()


def _search_duckduckgo(query: str, max_results: int) -> str:
    url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    with httpx.Client(timeout=10.0, follow_redirects=True) as client:
        res = client.get(url, headers=headers)
        res.raise_for_status()
        html = res.text

    parser = DDGHTMLParser()
    parser.feed(html)
    results = parser.results

    if not results:
        return f"No web search results found for: '{query}'"

    lines = []
    for i, item in enumerate(results[:max_results], 1):
        title = item.get("title", "").strip()
        link = item.get("url", "").strip()
        snippet = item.get("snippet", "").strip()
        lines.append(f"[{i}] {title} — {link}\n{snippet}\n")
    return "\n".join(lines).strip()


@register_tool("web_search")
def web_search(query: str, max_results: int = 5) -> str:
    max_results = max(1, min(int(max_results), 10))
    cache_key = f"{query}:{max_results}"
    now = time.time()

    if cache_key in _CACHE:
        ts, cached_result = _CACHE[cache_key]
        if now - ts < CACHE_TTL:
            return cached_result

    try:
        tavily_key = getattr(settings, "TAVILY_API_KEY", "")
        if tavily_key:
            result = _search_tavily(query, max_results)
        else:
            result = _search_duckduckgo(query, max_results)
    except Exception as e:
        result = f"web_search error: {str(e)}"

    _CACHE[cache_key] = (now, result)
    return result
