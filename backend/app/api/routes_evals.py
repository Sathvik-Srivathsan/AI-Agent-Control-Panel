import json
import threading
import uuid
from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db, SessionLocal
from app.db.models import EvalSuite, EvalCase, EvalRun, EvalResult, Agent
from app.testing.runner import execute_eval_suite
from app.mcp.manager import mcp_manager

router = APIRouter(prefix="/evals", tags=["evals"])


class EvalSuiteCreate(BaseModel):
    id: str | None = None
    name: str = Field(..., min_length=1)
    description: str = ""


class EvalCaseCreate(BaseModel):
    name: str = Field(..., min_length=1)
    prompt: str = Field(..., min_length=1)
    expected_tools: list[str] = Field(default_factory=list)
    forbidden_tools: list[str] = Field(default_factory=list)
    expected_output: list[str] = Field(default_factory=list)
    forbidden_output: list[str] = Field(default_factory=list)
    max_duration_ms: int | None = 60000
    max_llm_requests: int | None = 10


class EvalRunTrigger(BaseModel):
    agent_id: str
    async_mode: bool = False


@router.get("/suites")
def list_eval_suites(db: Session = Depends(get_db)):
    suites = db.query(EvalSuite).order_by(EvalSuite.created_at.desc()).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "case_count": len(s.cases),
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in suites
    ]


@router.post("/suites", status_code=201)
def create_eval_suite(req: EvalSuiteCreate, db: Session = Depends(get_db)):
    suite_id = req.id or f"suite-{uuid.uuid4().hex[:8]}"
    existing = db.query(EvalSuite).filter(EvalSuite.id == suite_id).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Suite with ID '{suite_id}' already exists")

    suite = EvalSuite(id=suite_id, name=req.name, description=req.description)
    db.add(suite)
    db.commit()
    db.refresh(suite)
    return {
        "id": suite.id,
        "name": suite.name,
        "description": suite.description,
        "case_count": 0,
        "created_at": suite.created_at.isoformat() if suite.created_at else None,
    }


@router.get("/suites/{suite_id}")
def get_eval_suite(suite_id: str, db: Session = Depends(get_db)):
    suite = db.query(EvalSuite).filter(EvalSuite.id == suite_id).first()
    if not suite:
        raise HTTPException(status_code=404, detail=f"Suite '{suite_id}' not found")

    return {
        "id": suite.id,
        "name": suite.name,
        "description": suite.description,
        "cases": [
            {
                "id": c.id,
                "name": c.name,
                "prompt": c.prompt,
                "expected_tools": json.loads(c.expected_tools) if c.expected_tools else [],
                "forbidden_tools": json.loads(c.forbidden_tools) if c.forbidden_tools else [],
                "expected_output": json.loads(c.expected_output) if c.expected_output else [],
                "forbidden_output": json.loads(c.forbidden_output) if c.forbidden_output else [],
                "max_duration_ms": c.max_duration_ms,
                "max_llm_requests": c.max_llm_requests,
            }
            for c in suite.cases
        ],
        "created_at": suite.created_at.isoformat() if suite.created_at else None,
    }


@router.post("/suites/{suite_id}/cases", status_code=201)
def add_eval_case(suite_id: str, req: EvalCaseCreate, db: Session = Depends(get_db)):
    suite = db.query(EvalSuite).filter(EvalSuite.id == suite_id).first()
    if not suite:
        raise HTTPException(status_code=404, detail=f"Suite '{suite_id}' not found")

    case_id = f"case-{uuid.uuid4().hex[:8]}"
    case = EvalCase(
        id=case_id,
        suite_id=suite_id,
        name=req.name,
        prompt=req.prompt,
        expected_tools=json.dumps(req.expected_tools),
        forbidden_tools=json.dumps(req.forbidden_tools),
        expected_output=json.dumps(req.expected_output),
        forbidden_output=json.dumps(req.forbidden_output),
        max_duration_ms=req.max_duration_ms,
        max_llm_requests=req.max_llm_requests,
    )
    db.add(case)
    db.commit()
    db.refresh(case)
    return {
        "id": case.id,
        "suite_id": case.suite_id,
        "name": case.name,
        "prompt": case.prompt,
    }


@router.delete("/suites/{suite_id}")
def delete_eval_suite(suite_id: str, db: Session = Depends(get_db)):
    suite = db.query(EvalSuite).filter(EvalSuite.id == suite_id).first()
    if not suite:
        raise HTTPException(status_code=404, detail=f"Suite '{suite_id}' not found")
    db.delete(suite)
    db.commit()
    return {"status": "deleted", "id": suite_id}


@router.post("/suites/{suite_id}/run")
def run_eval_suite(suite_id: str, req: EvalRunTrigger, db: Session = Depends(get_db)):
    suite = db.query(EvalSuite).filter(EvalSuite.id == suite_id).first()
    if not suite:
        raise HTTPException(status_code=404, detail=f"Suite '{suite_id}' not found")

    agent = db.query(Agent).filter(Agent.id == req.agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{req.agent_id}' not found")

    if req.async_mode:
        eval_run_id = str(uuid.uuid4())
        total_cases = db.query(EvalCase).filter(EvalCase.suite_id == suite_id).count()
        if total_cases == 0:
            raise HTTPException(status_code=400, detail=f"Suite '{suite_id}' contains no test cases")

        eval_run = EvalRun(
            id=eval_run_id,
            suite_id=suite_id,
            agent_id=req.agent_id,
            status="running",
            total_cases=total_cases,
            started_at=datetime.now(timezone.utc),
        )
        db.add(eval_run)
        db.commit()

        def _bg_eval():
            bg_db = SessionLocal()
            try:
                execute_eval_suite(suite_id, req.agent_id, bg_db, existing_eval_run_id=eval_run_id)
            except Exception:
                er = bg_db.query(EvalRun).filter(EvalRun.id == eval_run_id).first()
                if er and er.status == "running":
                    er.status = "failed"
                    er.completed_at = datetime.now(timezone.utc)
                    bg_db.commit()
            finally:
                bg_db.close()

        threading.Thread(target=_bg_eval, daemon=True).start()
        return {
            "id": eval_run_id,
            "suite_id": suite_id,
            "agent_id": req.agent_id,
            "status": "running",
            "score": 0,
            "total_cases": total_cases,
            "passed_cases": 0,
            "failed_cases": 0,
            "duration_ms": 0,
        }

    try:
        eval_run = execute_eval_suite(suite_id, req.agent_id, db)
        return {
            "id": eval_run.id,
            "suite_id": eval_run.suite_id,
            "agent_id": eval_run.agent_id,
            "status": eval_run.status,
            "score": eval_run.score,
            "total_cases": eval_run.total_cases,
            "passed_cases": eval_run.passed_cases,
            "failed_cases": eval_run.failed_cases,
            "duration_ms": eval_run.duration_ms,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")


@router.get("/runs")
def list_eval_runs(suite_id: str | None = None, db: Session = Depends(get_db)):
    query = db.query(EvalRun)
    if suite_id:
        query = query.filter(EvalRun.suite_id == suite_id)
    runs = query.order_by(EvalRun.started_at.desc()).all()
    return [
        {
            "id": r.id,
            "suite_id": r.suite_id,
            "agent_id": r.agent_id,
            "status": r.status,
            "score": r.score,
            "total_cases": r.total_cases,
            "passed_cases": r.passed_cases,
            "failed_cases": r.failed_cases,
            "duration_ms": r.duration_ms,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in runs
    ]


@router.get("/runs/{eval_run_id}")
def get_eval_run_scorecard(eval_run_id: str, db: Session = Depends(get_db)):
    eval_run = db.query(EvalRun).filter(EvalRun.id == eval_run_id).first()
    if not eval_run:
        raise HTTPException(status_code=404, detail=f"Eval run '{eval_run_id}' not found")

    results = (
        db.query(EvalResult)
        .filter(EvalResult.eval_run_id == eval_run_id)
        .all()
    )

    return {
        "id": eval_run.id,
        "suite_id": eval_run.suite_id,
        "agent_id": eval_run.agent_id,
        "status": eval_run.status,
        "score": eval_run.score,
        "total_cases": eval_run.total_cases,
        "passed_cases": eval_run.passed_cases,
        "failed_cases": eval_run.failed_cases,
        "duration_ms": eval_run.duration_ms,
        "started_at": eval_run.started_at.isoformat() if eval_run.started_at else None,
        "completed_at": eval_run.completed_at.isoformat() if eval_run.completed_at else None,
        "cases": [
            {
                "case_id": res.case_id,
                "case_name": res.case.name if res.case else res.case_id,
                "run_id": res.run_id,
                "passed": res.passed,
                "score": res.score,
                "duration_ms": res.duration_ms,
                "actual_tools": json.loads(res.actual_tools) if res.actual_tools else [],
                "assertions": json.loads(res.assertion_results) if res.assertion_results else [],
                "actual_response": res.actual_response,
                "error": res.error,
            }
            for res in results
        ],
    }


# MCP Server Management Endpoints
class McpServerPayload(BaseModel):
    id: str = Field(..., min_length=2)
    name: str = Field(..., min_length=1)
    transport: str = "stdio"
    command: str = ""
    args: list[str] = Field(default_factory=list)
    url: str = ""
    env: dict[str, str] = Field(default_factory=dict)


@router.get("/mcp/servers")
def list_mcp_servers():
    return mcp_manager.list_active_servers()


@router.post("/mcp/servers")
def register_mcp_server(payload: McpServerPayload):
    try:
        tools = mcp_manager.register_server(
            server_id=payload.id,
            name=payload.name,
            transport=payload.transport,
            command=payload.command,
            args=payload.args,
            url=payload.url,
            env=payload.env,
        )
        return {
            "status": "connected",
            "server_id": payload.id,
            "registered_tools": [t["function"]["name"] for t in tools],
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to register MCP server: {str(e)}")


@router.delete("/mcp/servers/{server_id}")
def delete_mcp_server(server_id: str):
    mcp_manager.unregister_server(server_id)
    return {"status": "unregistered", "server_id": server_id}
