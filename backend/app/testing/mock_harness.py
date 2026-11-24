import json
from pathlib import Path
from typing import Any
from app.ai.client import LLMClient, LLMMessage, LLMResponse, LLMToolCall


class MockLLMHarness(LLMClient):
    """Deterministic Mock LLM Client that replays predetermined responses without making network requests."""

    def __init__(self, responses: list[LLMResponse] | None = None, response_map: dict[str, LLMResponse] | None = None):
        self.responses = list(responses) if responses else []
        self.response_map = response_map or {}
        self.call_history: list[dict[str, Any]] = []
        self._index = 0

    def chat(self, messages: list[LLMMessage], tools: list[dict[str, Any]] | None = None) -> LLMResponse:
        self.call_history.append({"messages": messages, "tools": tools})

        last_user_msg = next((m.content for m in reversed(messages) if m.role == "user"), "")
        if last_user_msg in self.response_map:
            return self.response_map[last_user_msg]

        if self._index < len(self.responses):
            resp = self.responses[self._index]
            self._index += 1
            return resp

        # Default fallback response
        return LLMResponse(
            content="Mock response: completed successfully.",
            tool_calls=[],
            finish_reason="stop",
            raw={"usage": {"prompt_tokens": 10, "completion_tokens": 8}},
        )


class RecordReplayHarness(LLMClient):
    """Can record real LLM runs to a test fixture file, and replay them deterministically."""

    def __init__(self, fixture_path: str | Path, record: bool = False):
        self.fixture_path = Path(fixture_path)
        self.record = record
        self._recordings: list[dict[str, Any]] = []
        self._replay_index = 0

        if not self.record and self.fixture_path.exists():
            try:
                self._recordings = json.loads(self.fixture_path.read_text(encoding="utf-8"))
            except Exception:
                self._recordings = []

    def chat(self, messages: list[LLMMessage], tools: list[dict[str, Any]] | None = None) -> LLMResponse:
        if self.record:
            real_client = LLMClient()
            resp = real_client.chat(messages, tools)
            self._recordings.append({
                "content": resp.content,
                "finish_reason": resp.finish_reason,
                "tool_calls": [
                    {"id": tc.id, "function": tc.function, "arguments": tc.arguments}
                    for tc in resp.tool_calls
                ],
                "raw": resp.raw,
            })
            self.fixture_path.parent.mkdir(parents=True, exist_ok=True)
            self.fixture_path.write_text(json.dumps(self._recordings, indent=2), encoding="utf-8")
            return resp

        if self._replay_index < len(self._recordings):
            item = self._recordings[self._replay_index]
            self._replay_index += 1
            tool_calls = [
                LLMToolCall(id=tc["id"], function=tc["function"], arguments=tc["arguments"])
                for tc in item.get("tool_calls", [])
            ]
            return LLMResponse(
                content=item.get("content"),
                tool_calls=tool_calls,
                finish_reason=item.get("finish_reason", "stop"),
                raw=item.get("raw", {}),
            )

        return LLMResponse(content="Replay exhausted", tool_calls=[], finish_reason="stop")
