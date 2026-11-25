import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable
from app.ai.client import LLMClient, LLMMessage, LLMResponse, LLMToolCall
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


def _extract_inline_tool_calls(
    content: str | None,
    allowed_tools: set[str],
    round_idx: int,
) -> list[LLMToolCall]:
    """Fallback parser for local models that emit JSON tool calls in message text."""
    if not content or "{" not in content or not allowed_tools:
        return []

    decoder = json.JSONDecoder()
    extracted: list[LLMToolCall] = []
    idx = 0
    length = len(content)

    while idx < length:
        brace = content.find("{", idx)
        if brace == -1:
            break
        try:
            obj, end = decoder.raw_decode(content, brace)
        except json.JSONDecodeError:
            idx = brace + 1
            continue

        idx = end
        if not isinstance(obj, dict):
            continue

        fn_name = obj.get("name") or obj.get("tool")
        if not isinstance(fn_name, str) or fn_name not in allowed_tools:
            continue

        if "arguments" in obj or "parameters" in obj or "args" in obj:
            raw_args = obj.get("arguments", obj.get("parameters", obj.get("args", {})))
            if isinstance(raw_args, dict):
                args_str = json.dumps(raw_args)
            elif isinstance(raw_args, str):
                args_str = raw_args
            else:
                args_str = "{}"
            extracted.append(
                LLMToolCall(
                    id=f"inline_{round_idx}_{len(extracted)}",
                    function=fn_name,
                    arguments=args_str,
                )
            )

    return extracted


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
    allowed_tool_names = {t["function"]["name"] for t in tool_defs}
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
            # If tools already ran and the follow-up call timed out on CPU prefill,
            # retry once without tool schemas to cut prompt size and synthesize the answer.
            if tool_call_records and tool_defs:
                try:
                    llm_requests += 1
                    retry_msgs = list(messages) + [
                        LLMMessage(
                            role="user",
                            content="Summarize your findings concisely based on the tool outputs above.",
                        )
                    ]
                    response = llm_client.chat(retry_msgs, tools=None)
                except Exception as retry_err:
                    e = retry_err
                else:
                    e = None
            if e is not None:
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

        effective_tool_calls = response.tool_calls
        if not effective_tool_calls and response.content:
            effective_tool_calls = _extract_inline_tool_calls(
                response.content, allowed_tool_names, round_idx
            )

        if effective_tool_calls:
            messages.append(
                LLMMessage(
                    role="assistant",
                    content=response.content or "",
                    tool_calls=[
                        {"id": tc.id, "function": {"name": tc.function, "arguments": tc.arguments}}
                        for tc in effective_tool_calls
                    ],
                )
            )

            for tc in effective_tool_calls:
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
