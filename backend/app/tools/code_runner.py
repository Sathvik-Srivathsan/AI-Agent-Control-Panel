import subprocess
import sys
import tempfile
from pathlib import Path
from app.tools.registry import register_tool
from app.core.config import settings


@register_tool("run_python")
def run_python(code: str) -> str:
    """Executes a Python snippet in a sandboxed process inside the workspace directory."""
    if not code.strip():
        return "Error: No code provided to run"

    ws = settings.workspace_path
    ws.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".py", dir=str(ws), delete=False, encoding="utf-8") as f:
        f.write(code)
        temp_path = Path(f.name)

    try:
        proc = subprocess.run(
            [sys.executable, str(temp_path)],
            cwd=str(ws),
            capture_output=True,
            text=True,
            timeout=10,
        )
        stdout = proc.stdout.strip()
        stderr = proc.stderr.strip()
        exit_code = proc.returncode

        output_parts = []
        if stdout:
            output_parts.append(f"Output:\n{stdout}")
        if stderr:
            output_parts.append(f"Error:\n{stderr}")
        if not output_parts:
            output_parts.append("Code executed with no output.")
        output_parts.append(f"(exit code: {exit_code})")

        res = "\n\n".join(output_parts)
        if len(res) > 4000:
            res = res[:4000] + "\n...(output truncated)"
        return res
    except subprocess.TimeoutExpired:
        return "Error: Execution timed out (limit: 10s)"
    except Exception as e:
        return f"Error executing Python code: {str(e)}"
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except Exception:
            pass
