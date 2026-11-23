import os
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from app.core.config import settings

router = APIRouter(prefix="/workspace", tags=["workspace"])


class WorkspaceFilePayload(BaseModel):
    path: str
    content: str


def _safe_path(rel_path: str) -> Path:
    ws = settings.workspace_path.resolve()
    target = (ws / rel_path).resolve()
    if not str(target).startswith(str(ws)):
        raise HTTPException(status_code=403, detail="Path traversal forbidden")
    return target


@router.get("")
def list_workspace_files():
    ws = settings.workspace_path.resolve()
    ws.mkdir(parents=True, exist_ok=True)

    items = []
    for root, dirs, files in os.walk(ws):
        for d in sorted(dirs):
            full_dir = Path(root) / d
            rel = full_dir.relative_to(ws).as_posix()
            items.append({
                "name": d,
                "path": rel,
                "type": "directory",
                "size": 0,
            })
        for f in sorted(files):
            full_file = Path(root) / f
            rel = full_file.relative_to(ws).as_posix()
            size = full_file.stat().st_size if full_file.exists() else 0
            mtime = full_file.stat().st_mtime if full_file.exists() else 0
            items.append({
                "name": f,
                "path": rel,
                "type": "file",
                "size": size,
                "modified": mtime,
            })
    return items


@router.get("/file")
def get_workspace_file(path: str = Query(..., description="Relative path in workspace")):
    target = _safe_path(path)
    if not target.exists():
        raise HTTPException(status_code=404, detail=f"File '{path}' does not exist")
    if not target.is_file():
        raise HTTPException(status_code=400, detail=f"Path '{path}' is not a file")

    try:
        content = target.read_text(encoding="utf-8")
        return {
            "path": path,
            "size": target.stat().st_size,
            "content": content,
        }
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail=f"File '{path}' is binary and cannot be viewed as text")


@router.post("/file")
def save_workspace_file(payload: WorkspaceFilePayload):
    target = _safe_path(payload.path)
    if target.is_dir():
        raise HTTPException(status_code=400, detail=f"Path '{payload.path}' is a directory")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload.content, encoding="utf-8")
    return {
        "status": "saved",
        "path": payload.path,
        "size": len(payload.content),
    }


@router.delete("/file")
def delete_workspace_file(path: str = Query(..., description="Relative path in workspace")):
    target = _safe_path(path)
    if not target.exists():
        raise HTTPException(status_code=404, detail=f"File '{path}' does not exist")
    if target.is_dir():
        raise HTTPException(status_code=400, detail=f"Path '{path}' is a directory; deletion not allowed")

    target.unlink(missing_ok=True)
    return {"status": "deleted", "path": path}
