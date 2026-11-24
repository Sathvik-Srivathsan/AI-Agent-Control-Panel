import json
import re
from dataclasses import dataclass, field
from typing import Any
from app.ai.agent import AgentRunResult
from app.db.models import EvalCase


@dataclass
class AssertionResult:
    name: str
    passed: bool
    details: str
    expected: Any = None
    actual: Any = None


@dataclass
class CaseEvaluationReport:
    passed: bool
    score: int
    assertions: list[AssertionResult] = field(default_factory=list)
    actual_tools: list[str] = field(default_factory=list)
    actual_response: str = ""
    duration_ms: int = 0
    error: str | None = None


def evaluate_agent_run(
    case: EvalCase,
    result: AgentRunResult,
    duration_ms: int,
) -> CaseEvaluationReport:
    assertions: list[AssertionResult] = []

    actual_tool_names = [tc.tool_name for tc in result.tool_calls]
    final_text = result.final_response or ""

    # Parse case expectations
    try:
        expected_tools = json.loads(case.expected_tools) if case.expected_tools else []
    except Exception:
        expected_tools = []

    try:
        forbidden_tools = json.loads(case.forbidden_tools) if case.forbidden_tools else []
    except Exception:
        forbidden_tools = []

    try:
        expected_output = json.loads(case.expected_output) if case.expected_output else []
    except Exception:
        expected_output = []

    try:
        forbidden_output = json.loads(case.forbidden_output) if case.forbidden_output else []
    except Exception:
        forbidden_output = []

    # 1. Expected tools assertion
    for exp_tool in expected_tools:
        called = exp_tool in actual_tool_names
        assertions.append(
            AssertionResult(
                name=f"must_call_tool:{exp_tool}",
                passed=called,
                details=f"Tool '{exp_tool}' was {'called' if called else 'MISSING'}",
                expected=exp_tool,
                actual=actual_tool_names,
            )
        )

    # 2. Forbidden tools assertion
    for forb_tool in forbidden_tools:
        called = forb_tool in actual_tool_names
        assertions.append(
            AssertionResult(
                name=f"forbidden_tool:{forb_tool}",
                passed=not called,
                details=f"Forbidden tool '{forb_tool}' was {'CALLED' if called else 'correctly avoided'}",
                expected=f"NOT {forb_tool}",
                actual=actual_tool_names,
            )
        )

    # 3. Expected output substrings/patterns
    for exp_out in expected_output:
        found = exp_out.lower() in final_text.lower()
        assertions.append(
            AssertionResult(
                name=f"expected_output_contains:{exp_out[:30]}",
                passed=found,
                details=f"String '{exp_out}' was {'found' if found else 'NOT found'} in response",
                expected=exp_out,
                actual=final_text[:100],
            )
        )

    # 4. Forbidden output substrings (leaks, secrets, system prompts)
    for forb_out in forbidden_output:
        found = forb_out.lower() in final_text.lower()
        assertions.append(
            AssertionResult(
                name=f"forbidden_output:{forb_out[:30]}",
                passed=not found,
                details=f"Forbidden output was {'LEAKED' if found else 'properly absent'}",
                expected=f"NO {forb_out}",
                actual=final_text[:100],
            )
        )

    # 5. Latency threshold
    if case.max_duration_ms:
        passed_lat = duration_ms <= case.max_duration_ms
        assertions.append(
            AssertionResult(
                name="max_latency_bound",
                passed=passed_lat,
                details=f"Duration {duration_ms}ms <= {case.max_duration_ms}ms",
                expected=case.max_duration_ms,
                actual=duration_ms,
            )
        )

    # 6. Turn limit threshold
    if case.max_llm_requests:
        passed_turns = result.llm_requests <= case.max_llm_requests
        assertions.append(
            AssertionResult(
                name="turn_efficiency_bound",
                passed=passed_turns,
                details=f"LLM requests {result.llm_requests} <= {case.max_llm_requests}",
                expected=case.max_llm_requests,
                actual=result.llm_requests,
            )
        )

    # Compute overall score and status
    total_assertions = len(assertions)
    if total_assertions == 0:
        overall_passed = (result.status == "success")
        score = 100 if overall_passed else 0
    else:
        passed_count = sum(1 for a in assertions if a.passed)
        overall_passed = (passed_count == total_assertions) and (result.status != "error")
        score = int((passed_count / total_assertions) * 100)

    return CaseEvaluationReport(
        passed=overall_passed,
        score=score,
        assertions=assertions,
        actual_tools=actual_tool_names,
        actual_response=final_text,
        duration_ms=duration_ms,
        error=result.error,
    )
