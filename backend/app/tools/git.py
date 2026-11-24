import subprocess
from app.tools.registry import register_tool
from app.core.config import settings


@register_tool("git_status")
def git_status() -> str:
    """Returns workspace git status."""
    ws = settings.workspace_path
    try:
        proc = subprocess.run(
            ["git", "status", "--short"],
            cwd=str(ws),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0:
            return f"Git notice: {proc.stderr.strip() or 'Not a git repository'}"
        return proc.stdout.strip() or "(working directory clean)"
    except Exception as e:
        return f"git_status error: {str(e)}"


@register_tool("git_diff")
def git_diff() -> str:
    """Returns uncommitted git diff in the workspace."""
    ws = settings.workspace_path
    try:
        proc = subprocess.run(
            ["git", "diff"],
            cwd=str(ws),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0:
            return f"Git notice: {proc.stderr.strip() or 'Not a git repository'}"
        out = proc.stdout.strip()
        if len(out) > 4000:
            out = out[:4000] + "\n...(diff truncated)"
        return out or "(no changes)"
    except Exception as e:
        return f"git_diff error: {str(e)}"
