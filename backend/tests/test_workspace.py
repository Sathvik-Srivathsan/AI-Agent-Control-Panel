import os
import shutil
import pytest
from fastapi.testclient import TestClient

os.environ["WORKSPACE_DIR"] = "./test_workspace"

from app.main import app
from app.core.config import settings

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_ws():
    ws = settings.workspace_path
    ws.mkdir(parents=True, exist_ok=True)
    yield ws
    shutil.rmtree(ws, ignore_errors=True)


def test_workspace_file_operations(clean_ws):
    # Save a file
    save_res = client.post("/workspace/file", json={"path": "notes.txt", "content": "Sample content"})
    assert save_res.status_code == 200

    # List files
    list_res = client.get("/workspace")
    assert list_res.status_code == 200
    files = list_res.json()
    paths = [f["path"] for f in files]
    assert "notes.txt" in paths

    # Read file
    read_res = client.get("/workspace/file?path=notes.txt")
    assert read_res.status_code == 200
    assert read_res.json()["content"] == "Sample content"

    # Delete file
    del_res = client.delete("/workspace/file?path=notes.txt")
    assert del_res.status_code == 200

    # Read non-existent
    assert client.get("/workspace/file?path=notes.txt").status_code == 404


def test_workspace_rejects_path_traversal():
    res = client.get("/workspace/file?path=../../etc/passwd")
    assert res.status_code == 403
