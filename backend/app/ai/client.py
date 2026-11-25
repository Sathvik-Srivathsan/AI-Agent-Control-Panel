from dataclasses import dataclass, field
import json
from typing import Any
import httpx
from app.core.config import settings


@dataclass
class LLMMessage:
    role: str
    content: str
    tool_calls: list[dict[str, Any]] | None = None
    tool_call_id: str | None = None


@dataclass
class LLMToolCall:
    id: str
    function: str
    arguments: str


@dataclass
class LLMResponse:
    content: str | None
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    finish_reason: str | None = None
    raw: dict = field(default_factory=dict)


class LLMClient:
    def __init__(self, stream: bool = False):
        self.base_url = settings.OMNIROUTE_BASE_URL.rstrip("/")
        self.api_key = settings.OMNIROUTE_API_KEY
        self.model = settings.MODEL
        self.stream = stream

    @staticmethod
    def _serialize_messages(messages: list[LLMMessage]) -> list[dict[str, Any]]:
        """Serialize messages preserving tool_calls and tool_call_id fields."""
        serialized = []
        for m in messages:
            msg: dict[str, Any] = {"role": m.role, "content": m.content or ""}
            if m.tool_calls:
                msg["tool_calls"] = [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": tc["function"],
                    }
                    for tc in m.tool_calls
                ]
            if m.tool_call_id:
                msg["tool_call_id"] = m.tool_call_id
            serialized.append(msg)
        return serialized

    def chat(
        self,
        messages: list[LLMMessage],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": self._serialize_messages(messages),
        }
        if tools:
            payload["tools"] = tools

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        if self.stream:
            return self._chat_stream(payload, headers)

        with httpx.Client(timeout=120.0) as client:
            response = client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()

        data = response.json()
        choice = data["choices"][0]
        message = choice["message"]

        tool_calls = []
        for idx, tc in enumerate(message.get("tool_calls") or []):
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments", "{}")
            if isinstance(raw_args, dict):
                raw_args = json.dumps(raw_args)
            elif raw_args is None:
                raw_args = "{}"
            tool_calls.append(
                LLMToolCall(
                    id=tc.get("id") or f"call_{idx}",
                    function=fn.get("name", ""),
                    arguments=raw_args,
                )
            )

        return LLMResponse(
            content=message.get("content"),
            tool_calls=tool_calls,
            finish_reason=choice.get("finish_reason"),
            raw=data,
        )

    def _chat_stream(self, payload: dict[str, Any], headers: dict[str, str]) -> LLMResponse:
        """Stream from OmniRoute to avoid upstream non-streaming 15s queue timeouts on local CPU."""
        stream_payload = {**payload, "stream": True}
        content_parts: list[str] = []
        tool_acc: dict[int, dict[str, str]] = {}
        finish_reason: str | None = None
        usage: dict[str, Any] | None = None

        with httpx.Client(timeout=120.0) as client:
            with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=stream_payload,
                headers=headers,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    if chunk.get("error"):
                        err_obj = chunk["error"]
                        err_msg = err_obj.get("message", str(err_obj)) if isinstance(err_obj, dict) else str(err_obj)
                        raise RuntimeError(f"LLM stream error: {err_msg}")

                    if chunk.get("usage"):
                        usage = chunk["usage"]
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue

                    choice = choices[0]
                    if choice.get("finish_reason"):
                        finish_reason = choice["finish_reason"]

                    delta = choice.get("delta") or {}
                    if delta.get("content"):
                        content_parts.append(delta["content"])

                    for tc in delta.get("tool_calls") or []:
                        idx = tc.get("index", 0)
                        entry = tool_acc.setdefault(
                            idx,
                            {"id": tc.get("id") or f"call_{idx}", "name": "", "arguments": ""},
                        )
                        if tc.get("id"):
                            entry["id"] = tc["id"]
                        fn = tc.get("function") or {}
                        if fn.get("name"):
                            entry["name"] += fn["name"]
                        if fn.get("arguments") is not None:
                            arg_part = fn["arguments"]
                            if isinstance(arg_part, dict):
                                entry["arguments"] = json.dumps(arg_part)
                            else:
                                entry["arguments"] += str(arg_part)

        tool_calls = [
            LLMToolCall(
                id=tool_acc[idx]["id"],
                function=tool_acc[idx]["name"],
                arguments=tool_acc[idx]["arguments"] or "{}",
            )
            for idx in sorted(tool_acc.keys())
            if tool_acc[idx]["name"]
        ]
        full_content = "".join(content_parts) if content_parts else None
        if full_content is None and not tool_calls:
            raise RuntimeError("Empty response received from LLM gateway (upstream may have timed out)")
        raw = {"usage": usage} if usage else {}
        return LLMResponse(
            content=full_content,
            tool_calls=tool_calls,
            finish_reason=finish_reason,
            raw=raw,
        )


llm_client = LLMClient()
