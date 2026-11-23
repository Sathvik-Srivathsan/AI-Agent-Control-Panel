import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable
from app.ai.client import LLMClient, LLMMessage, LLMResponse
from app.ai.prompts import build_system_prompt, build_tool_definitions
from app.tools.registry import execute_tool, list_tools
from app.db.models import Agent


MAX_TOOL_ROUNDS = 10


@dataclass
class ToolCallRecord:
    tool_name: str
    arguments: str
    result: str
    status: str
    duration_ms: int


@dataclass
class AgentRunResult:
    final_response: str
    status: str
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    llm_requests: int = 0
    messages: list[LLMMessage] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    error: str | None = None


def _estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 4)


def run_agent(
    agent: Agent,
    prompt: str,
    llm_client: LLMClient,
    history: list[LLMMessage] | None = None,
    on_event: Callable[[str, dict], None] | None = None,
) -> AgentRunResult:
    system_msg = LLMMessage(role="system", content=build_system_prompt(agent))

    messages: list[LLMMessage] = [system_msg]
    if history:
        for m in history:
            if m.role != "system":
                messages.append(m)
    messages.append(LLMMessage(role="user", content=prompt))

    tools_spec = getattr(agent, "tools", None)
    tool_defs = build_tool_definitions(tools_spec)
    tool_call_records: list[ToolCallRecord] = []
    llm_requests = 0
    prompt_tokens = 0
    completion_tokens = 0

    if on_event:
        on_event("start", {"agent": agent.name, "prompt": prompt})

    for round_idx in range(MAX_TOOL_ROUNDS):
        try:
            llm_requests += 1
            if on_event:
                on_event("llm_request", {"round": round_idx + 1, "llm_requests": llm_requests})

            response: LLMResponse = llm_client.chat(messages, tools=tool_defs)
        except Exception as e:
            err_msg = str(e)
            if on_event:
                on_event("error", {"error": err_msg})
            return AgentRunResult(
                final_response="",
                status="error",
                tool_calls=tool_call_records,
                llm_requests=llm_requests,
                messages=messages,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                error=err_msg,
            )

        usage = response.raw.get("usage") if isinstance(response.raw, dict) else None
        if usage:
            prompt_tokens += usage.get("prompt_tokens", 0)
            completion_tokens += usage.get("completion_tokens", 0)
        else:
            in_chars = sum(len(m.content or "") for m in messages)
            out_chars = len(response.content or "")
            prompt_tokens += _estimate_tokens(str(in_chars))
            completion_tokens += _estimate_tokens(str(out_chars))

        if response.tool_calls:
            messages.append(
                LLMMessage(
                    role="assistant",
                    content=response.content or "",
                    tool_calls=[
                        {"id": tc.id, "function": {"name": tc.function, "arguments": tc.arguments}}
                        for tc in response.tool_calls
                    ],
                )
            )

            for tc in response.tool_calls:
                if on_event:
                    on_event("tool_call_start", {"tool": tc.function, "arguments": tc.arguments})

                start = time.time()
                try:
                    args = json.loads(tc.arguments)
                except json.JSONDecodeError:
                    args = {}

                try:
                    result = execute_tool(tc.function, args)
                    status = "success"
                except Exception as e:
                    result = f"Error: {e}"
                    status = "error"

                duration_ms = int((time.time() - start) * 1000)
                tool_call_records.append(
                    ToolCallRecord(
                        tool_name=tc.function,
                        arguments=json.dumps(args),
                        result=result,
                        status=status,
                        duration_ms=duration_ms,
                    )
                )

                if on_event:
                    on_event(
                        "tool_call_end",
                        {
                            "tool": tc.function,
                            "status": status,
                            "result": result,
                            "duration_ms": duration_ms,
                        },
                    )

                messages.append(
                    LLMMessage(
                        role="tool",
                        content=result,
                        tool_call_id=tc.id,
                    )
                )
        else:
            final_resp = response.content or ""
            if on_event:
                on_event("final_response", {"response": final_resp, "status": "success"})
            return AgentRunResult(
                final_response=final_resp,
                status="success",
                tool_calls=tool_call_records,
                llm_requests=llm_requests,
                messages=messages,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
            )

    final_resp = response.content or ""
    if on_event:
        on_event("final_response", {"response": final_resp, "status": "max_turns_exceeded"})
    return AgentRunResult(
        final_response=final_resp,
        status="max_turns_exceeded",
        tool_calls=tool_call_records,
        llm_requests=llm_requests,
        messages=messages,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
    )
