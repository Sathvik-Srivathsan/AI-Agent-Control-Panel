# Web Search for the Local Agent — PLANNING ONLY (no implementation yet)

> **Status: PLAN ONLY.** This file describes a future feature. Nothing here has been
> implemented, and nothing is implemented by reading this file. Implementation will
> only happen after a separate, explicit green light.

---

## 1. Why the agent currently cannot search the web

Our live chain is `App → OmniRoute (20128) → Ollama (11434) → qwen2.5:1.5b`.

- `qwen2.5:1.5b` is a **small, local, offline** model. Its knowledge was frozen at
  training time; it has **no built-in browsing, search, or live-data capability**.
- The model can only do two things: produce text, and (because we enable OpenAI-style
  **function calling**) request calls to **tools that we ourselves register**.
- OmniRoute is a **gateway**: it routes completions to a provider. It does not give the
  model internet access by itself.
- Therefore the only way to give the agent live/fresh information is for **us** to add a
  `web_search` tool that the model can call, and for that tool to hit a search service.

## 2. TL;DR recommendation

Add a new registered tool `web_search(query, max_results)` in
`backend/app/tools/web_search.py`, discovered through the existing
`backend/app/tools/registry.py` pattern, advertised to the model via
`backend/app/ai/prompts.py:build_tool_definitions()`. The tool calls a free/low-cost
search API (Tavily free tier is the smoothest OpenAI-style choice; DuckDuckGo HTML
scrape is the zero-key fallback). No dependency changes to the agent loop, no schema
changes, and everything keeps working with the current `App → OmniRoute → Ollama` chain.

## 3. How it plugs into the existing flow (no architecture change)

Current flow per LLM turn:

```
agent.py run_agent()
  └─ LLMClient.chat(messages, tools=build_tool_definitions())
       └─ OmniRoute /chat/completions → Ollama
            └─ qwen decides: plain text  OR  tool_calls=[{name,arguments}, ...]
  └─ agent executes each tool call via execute_tool(name, arguments)
       (= registry.get_tool(name)(**arguments))
  └─ returns tool result as a "tool" role message → repeat until finish
```

Adding `web_search` is exactly one more entry in the registry + one more function
definition. `execute_tool("web_search", {...})` will work untouched. The model sees the
tool definition in `tools=[]`, and — when it chooses to — emits a call the same way it
emits `list_files`/`read_file` calls today. Nothing in `agent.py`, `client.py`, or the DB
changes.

## 4. Recommended implementation — Option A (registry tool)

### Files touched

| File | Change |
|---|---|
| `backend/app/tools/web_search.py` (new) | `@register_tool("web_search")` function with provider abstraction |
| `backend/app/ai/prompts.py` | Add `web_search` entry to `build_tool_definitions()` |
| `backend/app/core/config.py` | Optional: `WEB_SEARCH_PROVIDER`, `TAVILY_API_KEY`, `SEARCH_CACHE_TTL` env vars |
| `backend/tests/test_web_search.py` (new) | Tests with a **mocked** HTTP/search response |
| `backend/tests/test_ai.py` | Update tool-definition count/names assertions (2 → 3) |
| `frontend/src/pages/AgentDetail.jsx` | Cosmetic only: mention web search is available (optional) |

### Tool definition (OpenAI function schema)

```json
{
  "type": "function",
  "function": {
    "name": "web_search",
    "description": "Search the web for current information. Use when you need fresh, up-to-date, or factual data not in your training. Returns a list of results with titles, URLs, and snippets.",
    "parameters": {
      "type": "object",
      "properties": {
        "query": { "type": "string", "description": "The search query. Keep it specific." },
        "max_results": { "type": "integer", "description": "Max results to return (1-5, default 5)." }
      },
      "required": ["query"]
    }
  }
}
```

### Provider backends (pick one, easy to swap)

| Provider | Key needed? | Notes |
|---|---|---|
| **Tavily** (recommended) | API key (free tier ~1000/month) | Purpose-built for LLM agents; `POST https://api.tavily.com/search` with `{query, max_results, search_depth:"basic"}` returns clean `results[{title,url,content}]`. JSON API, stable. |
| **DuckDuckGo HTML** (zero-key fallback) | None | Scrape `https://html.duckduckgo.com/html/?q=...` with a UA header, parse `result__a` / `result__snippet` with `html.parser` (stdlib only). No key, rate limits, markup can change. |
| **Brave Search API** | API key (free 2000/month) | Good quality, `GET https://api.search.brave.com/res/v1/web/search`. |
| **SearXNG self-hosted** | None (self-run) | Run a Docker/`uv` instance; hit its JSON API. Adds infra to manage; spec says no Docker. |
| **OmniRoute Search providers** | OmniRoute key | Gateway-side searching; not an OpenAI-compatible well-trodden path yet — verify exact endpoint before committing. |

Recommended build order for `web_search.py`:
1. Interface `SearchProvider.search(query, max_results) -> dict` 
2. `TavilyProvider` (default when `TAVILY_API_KEY` set)
3. `DuckDuckGoHTMLProvider` (fallback when no key)

### Behavior contract (what the tool must do)

- **Result truncation:** cap total returned characters (e.g. ~1500 per result, ~8000
  total) so a small model's context window isn't flooded. Return a short list.
- **Clean JSON-style plain text** output, e.g. one result per line
  `[1] Title — URL` followed by snippet. Keep it greppable; small models parse better
  with explicit structure.
- **Error handling:** network failure / 429 / invalid query returns a bounded error
  string (`"web_search error: ..."`) — the existing loop already surfaces tool errors to
  the model via the `tool`-role message, so the model can retry or apologize. The agent
  still records the tool call as `status="error"`.
- **Caching (optional, recommended):** in-memory dict `query → (timestamp, results)` with
  TTL (default ~5 min) to stay inside free-tier quotas. `dict` is fine; no new deps.
- **No shell execution, no URL fetching beyond the search provider.** Never treat a
  result URL as safe-to-fetch input; the tool does NOT follow links.

### Security notes

- The search service runs at the tool layer. Only the search API is contacted, never
  arbitrary user-supplied URLs.
- The API key (`TAVILY_API_KEY`) lives in `.env` (gitignored) and is read via settings —
  the same pattern as `OMNIROUTE_API_KEY`. Never returned by any endpoint.
- Snippets from search results are returned as plain text to the model only — not
  rendered as HTML in the UI.

### Small-model caveats (important)

`qwen2.5:1.5b` reliably calls the two existing tools, but tool-calling quality degrades
as you add tools. Notes:
- Give the description a clear "when to use" clause so the model doesn't over-search.
- Expect occasional malformed `arguments`; the loop already wraps tool execution in
  try/except (JSON parse failures become `error` records — verify how `execute_tool` is
  invoked in `agent.py`; JSON-decode currently happens in `agent.py`).
- Test with 1-2 tool definitions enabled before enabling `web_search` on the code agent.

### Testing plan (mocked, no live network)

- `test_web_search.py`:
  - `mock` the HTTP call (patch the provider's client) → assert the returned string
    contains the title/URL/snippet and honors `max_results`.
  - Provider fallback: no `TAVILY_API_KEY` → `DuckDuckGoHTMLProvider` is chosen
    (assert by patching provider factory).
  - Truncation: oversized snippet set → returned string is within the cap.
  - Error path: provider raises `HTTPError` → tool returns a bounded `web_search error: ...`
    string (does not crash `execute_tool`).
  - Registry: `get_tool("web_search")` exists and is callable.
  - `test_ai.py`: update `len(tools) == 2` → `3` and names assertion.
- No test ever calls a real search API.

## 5. Option B — OmniRoute search providers

If OmniRoute exposes a native search capability (a "search provider" that the model can
invoke through the gateway rather than through our own tool), then we could add it
without writing a scraper. Actionable next step: inspect OmniRoute's dashboard/API docs
for "search" or "tools" sections. If it exists and is OpenAI-tool-compatible, we can
reuse it inside `build_tool_definitions()` the same way. This is **unverified**; the
plan defaults to Option A.

## 6. Option C — self-hosted SearXNG

Best result quality and privacy, but it means running another service (Docker or a
Python instance) — contradicts the "no Docker, keep it light" guardrail and adds a
second always-on process to `start-all`. Keep as a future option only.

## 7. Option D — swap in a search-capable cloud model via OmniRoute

Not reAsked: the user wants the local Qwen experience. Happens automatically later; not
part of this plan.

## 8. Out of scope / deliberately deferred

- Clicking/following result links (deep reading) — separate feature.
- RAG / embeddings for the workspace — separate feature.
- Caching to disk / persistent search history — optional later.
- Any infrastructure (Docker, separate search service by default).

## 9. Implementation phases (to execute ONLY after green light)

1. **P1 – Stub + tests:** `web_search.py` with mocked providers, registry wiring,
   tool definition, tests green. No real network call yet.
2. **P2 – Tavily provider:** add `TAVILY_API_KEY` to `.env` (user creates key), enable
   real provider, manual smoke test through the UI.
3. **P3 – Fallback:** DuckDuckGo HTML provider when no key; verify on qwen2.5:1.5b that
   it actually triggers.
4. **P4 – Polish:** TTL cache, truncation tuning, UI wording.

## 10. Open questions for the user

- Which provider? Tavily free key (recommended), DuckDuckGo no-key scrape, Brave, or
  "check OmniRoute search first"?
- Should the plan pivot to Option B if OmniRoute exposes search natively?
- Do you want search available to the **Code Assistant** agent, or a **new agent**
  (e.g. "Research Assistant") instead?

---

*This file is temporary and may be deleted once the feature is approved and the plan is
finalized/burned into a proper spec.*