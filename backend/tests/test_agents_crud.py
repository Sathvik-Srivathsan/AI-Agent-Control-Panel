from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_create_and_delete_agent():
    payload = {
        "id": "test-analyst",
        "name": "Data Analyst",
        "description": "Analyzes metrics",
        "system_prompt": "You analyze data",
        "model": "ollama/qwen2.5:1.5b",
        "tools": "read_file,run_python",
        "enabled": True,
    }
    # Create
    create_res = client.post("/agents", json=payload)
    assert create_res.status_code == 201
    data = create_res.json()
    assert data["id"] == "test-analyst"
    assert data["tools"] == "read_file,run_python"

    # Read
    get_res = client.get("/agents/test-analyst")
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Data Analyst"

    # Update
    update_res = client.put("/agents/test-analyst", json={"name": "Senior Data Analyst"})
    assert update_res.status_code == 200
    assert update_res.json()["name"] == "Senior Data Analyst"

    # Delete
    del_res = client.delete("/agents/test-analyst")
    assert del_res.status_code == 200

    # Ensure gone
    assert client.get("/agents/test-analyst").status_code == 404


def test_cannot_delete_code_assistant():
    del_res = client.delete("/agents/code-assistant")
    assert del_res.status_code == 400


def test_list_tools_returns_all_tools():
    res = client.get("/tools")
    assert res.status_code == 200
    tools = res.json()
    names = [t["name"] for t in tools]
    assert "list_files" in names
    assert "read_file" in names
    assert "write_file" in names
    assert "web_search" in names
    assert "run_python" in names
    assert "delegate_task" in names
