import json
import httpx
from app.tools.registry import register_tool


@register_tool("http_request")
def http_request(
    url: str,
    method: str = "GET",
    headers: dict | None = None,
    body: str | None = None,
) -> str:
    """Executes an HTTP request to inspect an API or web service and returns response status and content."""
    method = method.upper()
    if method not in ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD"):
        return f"Error: Unsupported HTTP method '{method}'"

    req_headers = headers or {}
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.request(method, url, headers=req_headers, content=body)
            text_out = resp.text
            if len(text_out) > 4000:
                text_out = text_out[:4000] + "\n...(content truncated)"
            return f"Status: {resp.status_code}\nContent-Type: {resp.headers.get('content-type', '')}\n\n{text_out}"
    except Exception as e:
        return f"HTTP request failed: {str(e)}"
