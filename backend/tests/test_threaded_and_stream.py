from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.ai.agent import AgentRunResult

client = TestClient(app)


def test_run_agent_with_thread_id():
    with patch("app.api.routes_runs.run_agent") as mock_run:
        mock_run.return_value = AgentRunResult(
            final_response="Turn 1 complete",
            status="success",
            tool_calls=[],
            llm_requests=1,
            prompt_tokens=15,
            completion_tokens=20,
            total_tokens=35,
        )
        res = client.post("/agents/code-assistant/run", json={"prompt": "Turn 1", "thread_id": "thread-123"})
        assert res.status_code == 200
        data = res.json()
        assert data["thread_id"] == "thread-123"
        assert data["prompt_tokens"] == 15
        assert data["total_tokens"] == 35


def test_run_agent_stream_endpoint():
    with patch("app.api.routes_runs.run_agent") as mock_run:
        def fake_run(agent, prompt, llm_client, history=None, on_event=None):
            if on_event:
                on_event("start", {"agent": agent.name, "prompt": prompt})
                on_event("tool_call_start", {"tool": "list_files", "arguments": "{}"})
                on_event("tool_call_end", {"tool": "list_files", "status": "success", "result": "f main.py", "duration_ms": 10})
                on_event("final_response", {"response": "Stream finished", "status": "success"})
            return AgentRunResult(
                final_response="Stream finished",
                status="success",
                tool_calls=[],
                llm_requests=1,
            )

        mock_run.side_effect = fake_run

        res = client.post("/agents/code-assistant/run/stream", json={"prompt": "stream test"})
        assert res.status_code == 200
        assert "text/event-stream" in res.headers["content-type"]
        text_data = res.text
        assert "event" in text_data
        assert "tool_call_start" in text_data
        assert "Stream finished" in text_data
