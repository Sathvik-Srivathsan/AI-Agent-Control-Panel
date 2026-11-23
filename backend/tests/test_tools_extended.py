import os
import shutil
import pytest
from unittest.mock import patch, MagicMock

os.environ["WORKSPACE_DIR"] = "./test_workspace"

from app.tools.registry import execute_tool, list_tools
from app.tools.filesystem import write_file, _validate_path
from app.tools.code_runner import run_python
from app.tools.web_search import web_search
from app.core.config import settings


@pytest.fixture
def clean_workspace():
    ws = settings.workspace_path
    ws.mkdir(parents=True, exist_ok=True)
    yield ws
    shutil.rmtree(ws, ignore_errors=True)


def test_write_file_creates_file(clean_workspace):
    res = write_file("new_script.py", "print('hello from test')")
    assert "Successfully wrote" in res
    assert (clean_workspace / "new_script.py").exists()
    assert (clean_workspace / "new_script.py").read_text() == "print('hello from test')"


def test_write_file_rejects_traversal(clean_workspace):
    with pytest.raises(PermissionError):
        write_file("../forbidden.txt", "evil")


def test_run_python_executes(clean_workspace):
    res = run_python("print(2 + 2)")
    assert "Output:" in res
    assert "4" in res
    assert "(exit code: 0)" in res


def test_run_python_handles_error(clean_workspace):
    res = run_python("raise ValueError('something broke')")
    assert "Error:" in res
    assert "ValueError" in res


def test_web_search_duckduckgo_mock():
    html_mock = """
    <html><body>
    <div class="result">
        <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fdoc">Example Title</a>
        <a class="result__snippet">This is the snippet text for testing.</a>
    </div>
    </body></html>
    """
    mock_resp = MagicMock()
    mock_resp.text = html_mock
    mock_resp.raise_for_status = MagicMock()

    with patch("app.tools.web_search.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.return_value = mock_resp
        result = web_search("python tutorial", max_results=2)
        assert "[1] Example Title" in result
        assert "https://example.com/doc" in result
        assert "This is the snippet text" in result
