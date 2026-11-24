import os
import re
from pathlib import Path
from app.tools.registry import register_tool
from app.tools.filesystem import _validate_path
from app.core.config import settings


@register_tool("grep_search")
def grep_search(pattern: str, path: str = "") -> str:
    """Searches workspace text files for regex pattern matches with line numbers."""
    try:
        regex = re.compile(pattern)
    except re.error as e:
        return f"Error: Invalid regular expression '{pattern}': {e}"

    target_dir = _validate_path(path) if path else settings.workspace_path
    if not target_dir.exists():
        return f"Error: Path '{path}' not found"

    ws = settings.workspace_path
    matches = []
    max_matches = 50

    for root, _, files in os.walk(target_dir):
        for f in files:
            file_path = Path(root) / f
            rel = file_path.relative_to(ws).as_posix()
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as fh:
                    for line_num, line in enumerate(fh, 1):
                        if regex.search(line):
                            matches.append(f"{rel}:{line_num}: {line.strip()}")
                            if len(matches) >= max_matches:
                                matches.append("...(results truncated at 50 matches)")
                                return "\n".join(matches)
            except Exception:
                continue

    return "\n".join(matches) if matches else f"No matches found for pattern '{pattern}'"


@register_tool("file_search")
def file_search(query: str, path: str = "") -> str:
    """Finds files in workspace matching a name or pattern."""
    target_dir = _validate_path(path) if path else settings.workspace_path
    if not target_dir.exists():
        return f"Error: Path '{path}' not found"

    ws = settings.workspace_path
    results = []
    lower_query = query.lower()

    for root, _, files in os.walk(target_dir):
        for f in sorted(files):
            if lower_query in f.lower():
                rel = (Path(root) / f).relative_to(ws).as_posix()
                results.append(rel)

    return "\n".join(results) if results else f"No files matching '{query}' found"
