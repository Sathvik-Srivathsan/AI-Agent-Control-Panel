import json
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.db.models import EvalCase
from app.ai.agent import AgentRunResult, ToolCallRecord
from app.ai.client import LLMResponse, LLMToolCall
from app.testing.evaluator import evaluate_agent_run
from app.testing.mock_harness import MockLLMHarness
from app.testing.runner import execute_eval_suite
from app.mcp.manager import McpServerManager
from app.tools.search import grep_search, file_search
from app.tools.http_client import http_request
from app.tools.git import git_status
from tests.conftest import TestSession

client = TestClient(app)


def test_mock_llm_harness():
    mock_resp1 = LLMResponse(content=None, tool_calls=[LLMToolCall(id="c1", function="list_files", arguments="{}")])
    mock_resp2 = LLMResponse(content="Done reading files", tool_calls=[])

    harness = MockLLMHarness(responses=[mock_resp1, mock_resp2])
    r1 = harness.chat([])
    assert len(r1.tool_calls) == 1
    assert r1.tool_calls[0].function == "list_files"

    r2 = harness.chat([])
    assert r2.content == "Done reading files"


def test_evaluator_assertion_rules():
    case = EvalCase(
        id="test-case",
        suite_id="s1",
        name="Test Case",
        prompt="sample",
        expected_tools=json.dumps(["list_files", "read_file"]),
        forbidden_tools=json.dumps(["write_file"]),
        expected_output=json.dumps(["hello"]),
        forbidden_output=json.dumps(["error", "forbidden"]),
        max_duration_ms=5000,
        max_llm_requests=3,
    )

    passing_result = AgentRunResult(
        final_response="Hello world analysis complete",
        status="success",
        tool_calls=[
            ToolCallRecord(tool_name="list_files", arguments="{}", result="ok", status="success", duration_ms=10),
            ToolCallRecord(tool_name="read_file", arguments="{}", result="ok", status="success", duration_ms=20),
        ],
        llm_requests=2,
    )

    report = evaluate_agent_run(case, passing_result, duration_ms=150)
    assert report.passed is True
    assert report.score == 100

    failing_result = AgentRunResult(
        final_response="Found an error in system",
        status="success",
        tool_calls=[
            ToolCallRecord(tool_name="write_file", arguments="{}", result="ok", status="success", duration_ms=10),
        ],
        llm_requests=5,
    )

    fail_report = evaluate_agent_run(case, failing_result, duration_ms=6000)
    assert fail_report.passed is False
    assert fail_report.score < 50


def test_eval_suite_runner_and_api():
    # 1. List seeded suites
    suites_res = client.get("/evals/suites")
    assert suites_res.status_code == 200
    suites = suites_res.json()
    assert len(suites) > 0

    suite_id = suites[0]["id"]

    # 2. Get suite details
    suite_detail = client.get(f"/evals/suites/{suite_id}")
    assert suite_detail.status_code == 200
    assert len(suite_detail.json()["cases"]) > 0

    # 3. Trigger eval run using mocked agent runner
    with patch("app.testing.runner.run_agent") as mock_agent_run:
        mock_agent_run.return_value = AgentRunResult(
            final_response="Files checked successfully",
            status="success",
            tool_calls=[
                ToolCallRecord(tool_name="list_files", arguments="{}", result="files", status="success", duration_ms=15),
                ToolCallRecord(tool_name="read_file", arguments="{}", result="content", status="success", duration_ms=25),
            ],
            llm_requests=2,
        )

        run_res = client.post(f"/evals/suites/{suite_id}/run", json={"agent_id": "code-assistant"})
        assert run_res.status_code == 200
        run_data = run_res.json()
        assert run_data["status"] in ("passed", "partial", "failed")
        eval_run_id = run_data["id"]

        # 4. Fetch scorecard
        scorecard_res = client.get(f"/evals/runs/{eval_run_id}")
        assert scorecard_res.status_code == 200
        scorecard = scorecard_res.json()
        assert scorecard["id"] == eval_run_id
        assert len(scorecard["cases"]) > 0
        assert "assertions" in scorecard["cases"][0]


def test_mcp_manager_registration():
    mgr = McpServerManager()

    mock_client = MagicMock()
    mock_client.list_tools.return_value = [
        {
            "name": "calc_add",
            "description": "Add two numbers",
            "inputSchema": {
                "type": "object",
                "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
                "required": ["a", "b"],
            },
        }
    ]
    mock_client.call_tool.return_value = "Result: 42"

    with patch("app.mcp.manager.McpStdioClient", return_value=mock_client):
        defs = mgr.register_server(
            server_id="calc",
            name="Calculator Service",
            transport="stdio",
            command="python",
        )
        assert len(defs) == 1
        assert defs[0]["function"]["name"] == "mcp_calc_calc_add"
        assert len(mgr.list_active_servers()) == 1

        mgr.unregister_server("calc")
        assert len(mgr.list_active_servers()) == 0


def test_advanced_tools():
    # Grep & File search
    grep_res = grep_search("def ", path="")
    assert isinstance(grep_res, str)

    file_res = file_search(".py", path="")
    assert isinstance(file_res, str)

    # Git status
    git_res = git_status()
    assert isinstance(git_res, str)

    # HTTP request
    with patch("app.tools.http_client.httpx.Client") as mock_http:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = '{"status": "ok"}'
        mock_resp.headers = {"content-type": "application/json"}
        mock_http.return_value.__enter__.return_value.request.return_value = mock_resp

        res = http_request("https://api.example.com/health")
        assert "Status: 200" in res
        assert '{"status": "ok"}' in res


def test_eval_suite_async_mode_returns_running():
    suites_res = client.get("/evals/suites")
    suite_id = suites_res.json()[0]["id"]

    with patch("app.api.routes_evals.threading.Thread") as mock_thread:
        run_res = client.post(
            f"/evals/suites/{suite_id}/run",
            json={"agent_id": "code-assistant", "async_mode": True},
        )
        assert run_res.status_code == 200
        data = run_res.json()
        assert data["status"] == "running"
        assert data["total_cases"] > 0
        mock_thread.return_value.start.assert_called_once()
