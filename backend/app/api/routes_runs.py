import json
import uuid
import time
import queue
import threading
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.database import get_db, SessionLocal
from app.db.models import Agent, Run, ToolCall, Message
from app.ai.client import LLMClient, LLMMessage
from app.ai.agent import run_agent
import app.tools  # noqa: F401 - registers all tools
from app.schemas.runs import RunRequest, RunResponse, ToolCallResponse

router = APIRouter()


@router.get("/runs")
def list_runs(
    agent_id: str | None = None,
    thread_id: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Run)
    if agent_id:
        query = query.filter(Run.agent_id == agent_id)
    if thread_id:
        query = query.filter(Run.thread_id == thread_id)
    runs = query.order_by(Run.started_at.desc()).all()
    return [
        {
            "id": r.id,
            "agent_id": r.agent_id,
            "thread_id": getattr(r, "thread_id", None),
            "prompt": r.prompt,
            "status": r.status,
            "model": r.model,
            "duration_ms": r.duration_ms,
            "llm_requests": r.llm_requests,
            "prompt_tokens": getattr(r, "prompt_tokens", 0) or 0,
            "completion_tokens": getattr(r, "completion_tokens", 0) or 0,
            "total_tokens": getattr(r, "total_tokens", 0) or 0,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in runs
    ]


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db)):
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return {
        "id": run.id,
        "agent_id": run.agent_id,
        "thread_id": getattr(run, "thread_id", None),
        "prompt": run.prompt,
        "final_response": run.final_response,
        "status": run.status,
        "model": run.model,
        "duration_ms": run.duration_ms,
        "llm_requests": run.llm_requests,
        "prompt_tokens": getattr(run, "prompt_tokens", 0) or 0,
        "completion_tokens": getattr(run, "completion_tokens", 0) or 0,
        "total_tokens": getattr(run, "total_tokens", 0) or 0,
        "error": run.error,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }


@router.get("/runs/{run_id}/tools")
def get_run_tools(run_id: str, db: Session = Depends(get_db)):
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    tool_calls = (
        db.query(ToolCall)
        .filter(ToolCall.run_id == run_id)
        .order_by(ToolCall.started_at, text("rowid"))
        .all()
    )
    return [
        {
            "id": tc.id,
            "tool_name": tc.tool_name,
            "arguments": tc.arguments,
            "result": tc.result,
            "status": tc.status,
            "duration_ms": tc.duration_ms,
        }
        for tc in tool_calls
    ]


@router.get("/runs/{run_id}/messages")
def get_run_messages(run_id: str, db: Session = Depends(get_db)):
    run = db.query(Run).filter(Run.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    messages = (
        db.query(Message)
        .filter(Message.run_id == run_id)
        .order_by(Message.created_at, text("rowid"))
        .all()
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        }
        for m in messages
    ]


@router.get("/metrics")
def get_metrics(db: Session = Depends(get_db)):
    runs = db.query(Run).all()
    tool_calls = db.query(ToolCall).all()

    total_runs = len(runs)
    total_tool_calls = len(tool_calls)

    success_runs = sum(1 for r in runs if r.status == "success")
    error_runs = sum(1 for r in runs if r.status == "error")

    durations = [r.duration_ms for r in runs if r.duration_ms is not None]
    requests = [r.llm_requests for r in runs if r.llm_requests is not None]

    error_tool_calls = sum(1 for t in tool_calls if t.status == "error")
    total_tokens = sum(getattr(r, "total_tokens", 0) or 0 for r in runs)
    prompt_tokens = sum(getattr(r, "prompt_tokens", 0) or 0 for r in runs)
    completion_tokens = sum(getattr(r, "completion_tokens", 0) or 0 for r in runs)

    tool_counts: dict[str, int] = {}
    for t in tool_calls:
        tool_counts[t.tool_name] = tool_counts.get(t.tool_name, 0) + 1

    return {
        "total_runs": total_runs,
        "total_tool_calls": total_tool_calls,
        "successful_runs": success_runs,
        "failed_runs": error_runs,
        "success_rate": round(success_runs / total_runs * 100, 1) if total_runs else 0.0,
        "avg_duration_ms": round(sum(durations) / len(durations), 1) if durations else 0.0,
        "avg_llm_requests": round(sum(requests) / len(requests), 2) if requests else 0.0,
        "avg_tool_calls_per_run": round(total_tool_calls / total_runs, 2) if total_runs else 0.0,
        "error_tool_calls": error_tool_calls,
        "agents": len({r.agent_id for r in runs}),
        "total_tokens": total_tokens,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "tool_counts": tool_counts,
        "last_run_at": (
            max(r.started_at for r in runs if r.started_at).isoformat()
            if any(r.started_at for r in runs)
            else None
        ),
    }


def _get_thread_history(db: Session, thread_id: str | None) -> list[LLMMessage]:
    if not thread_id:
        return []
    past_runs = (
        db.query(Run)
        .filter(Run.thread_id == thread_id)
        .order_by(Run.started_at.asc())
        .all()
    )
    history: list[LLMMessage] = []
    for r in past_runs:
        history.append(LLMMessage(role="user", content=r.prompt))
        if r.final_response:
            history.append(LLMMessage(role="assistant", content=r.final_response))
    return history


@router.post("/agents/{agent_id}/run", response_model=RunResponse)
def run_agent_endpoint(agent_id: str, req: RunRequest, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
    if not agent.enabled:
        raise HTTPException(status_code=400, detail=f"Agent '{agent_id}' is disabled")

    run_id = str(uuid.uuid4())
    start_time = time.time()
    thread_id = req.thread_id or str(uuid.uuid4())

    history = _get_thread_history(db, req.thread_id) if req.thread_id else []

    run = Run(
        id=run_id,
        agent_id=agent_id,
        thread_id=thread_id,
        prompt=req.prompt,
        status="running",
        model=agent.model,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.commit()

    db.add(Message(id=str(uuid.uuid4()), run_id=run_id, role="user", content=req.prompt))
    db.commit()

    llm_client = LLMClient(stream=True)
    result = run_agent(agent, req.prompt, llm_client, history=history)

    duration_ms = int((time.time() - start_time) * 1000)

    run.status = result.status
    run.final_response = result.final_response
    run.llm_requests = result.llm_requests
    run.prompt_tokens = result.prompt_tokens
    run.completion_tokens = result.completion_tokens
    run.total_tokens = result.total_tokens
    run.completed_at = datetime.now(timezone.utc)
    run.duration_ms = duration_ms
    if result.error:
        run.error = result.error
    db.commit()

    for tc in result.tool_calls:
        db.add(
            ToolCall(
                id=str(uuid.uuid4()),
                run_id=run_id,
                tool_name=tc.tool_name,
                arguments=tc.arguments,
                result=tc.result,
                status=tc.status,
                duration_ms=tc.duration_ms,
            )
        )
    db.commit()

    for m in result.messages:
        if m.role in ("system", "user"):
            continue
        db.add(
            Message(
                id=str(uuid.uuid4()),
                run_id=run_id,
                role=m.role,
                content=m.content,
            )
        )
    db.commit()

    if result.final_response:
        db.add(Message(id=str(uuid.uuid4()), run_id=run_id, role="assistant", content=result.final_response))
        db.commit()

    return RunResponse(
        run_id=run_id,
        agent=agent.name,
        status=result.status,
        response=result.final_response,
        duration_ms=duration_ms,
        thread_id=thread_id,
        llm_requests=result.llm_requests,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        tool_calls=[ToolCallResponse(tool=tc.tool_name, status=tc.status) for tc in result.tool_calls],
    )


@router.post("/agents/{agent_id}/run/stream")
def run_agent_stream_endpoint(agent_id: str, req: RunRequest, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
    if not agent.enabled:
        raise HTTPException(status_code=400, detail=f"Agent '{agent_id}' is disabled")

    run_id = str(uuid.uuid4())
    thread_id = req.thread_id or str(uuid.uuid4())

    def event_generator():
        stream_db = db
        start_time = time.time()
        try:
            run = Run(
                id=run_id,
                agent_id=agent_id,
                thread_id=thread_id,
                prompt=req.prompt,
                status="running",
                model=agent.model,
                started_at=datetime.now(timezone.utc),
            )
            stream_db.add(run)
            stream_db.commit()

            stream_db.add(Message(id=str(uuid.uuid4()), run_id=run_id, role="user", content=req.prompt))
            stream_db.commit()

            # Initial start event
            yield f"data: {json.dumps({'event': 'start', 'run_id': run_id, 'thread_id': thread_id})}\n\n"

            event_q: queue.Queue = queue.Queue()
            history = _get_thread_history(stream_db, req.thread_id) if req.thread_id else []
            llm_client = LLMClient(stream=True)

            def on_event(ev_name: str, payload: dict):
                event_q.put((ev_name, payload))

            worker_result = {}
            worker_error = []

            def worker():
                try:
                    res = run_agent(agent, req.prompt, llm_client, history=history, on_event=on_event)
                    worker_result["result"] = res
                except Exception as e:
                    worker_error.append(e)
                finally:
                    event_q.put(None)  # Sentinel for completion

            worker_thread = threading.Thread(target=worker, daemon=True)
            worker_thread.start()

            # Stream events in real-time with keep-alive heartbeats
            while True:
                try:
                    item = event_q.get(timeout=1.5)
                    if item is None:
                        break
                    ev_name, payload = item
                    yield f"data: {json.dumps({'event': ev_name, **payload})}\n\n"
                except queue.Empty:
                    # Keep-alive heartbeat comment to prevent browser/socket timeout
                    yield ": ping\n\n"

            worker_thread.join(timeout=5.0)

            if worker_error:
                err_msg = str(worker_error[0])
                yield f"data: {json.dumps({'event': 'error', 'error': err_msg})}\n\n"
                return

            result = worker_result.get("result")
            if not result:
                yield f"data: {json.dumps({'event': 'error', 'error': 'Agent execution returned no result'})}\n\n"
                return

            duration_ms = int((time.time() - start_time) * 1000)
            run.status = result.status
            run.final_response = result.final_response
            run.llm_requests = result.llm_requests
            run.prompt_tokens = result.prompt_tokens
            run.completion_tokens = result.completion_tokens
            run.total_tokens = result.total_tokens
            run.completed_at = datetime.now(timezone.utc)
            run.duration_ms = duration_ms
            if result.error:
                run.error = result.error
            stream_db.commit()

            for tc in result.tool_calls:
                stream_db.add(
                    ToolCall(
                        id=str(uuid.uuid4()),
                        run_id=run_id,
                        tool_name=tc.tool_name,
                        arguments=tc.arguments,
                        result=tc.result,
                        status=tc.status,
                        duration_ms=tc.duration_ms,
                    )
                )
            stream_db.commit()

            for m in result.messages:
                if m.role in ("system", "user"):
                    continue
                stream_db.add(
                    Message(
                        id=str(uuid.uuid4()),
                        run_id=run_id,
                        role=m.role,
                        content=m.content,
                    )
                )
            stream_db.commit()

            if result.final_response:
                stream_db.add(Message(id=str(uuid.uuid4()), run_id=run_id, role="assistant", content=result.final_response))
                stream_db.commit()

            yield f"data: {json.dumps({'event': 'done', 'run_id': run_id, 'status': result.status, 'response': result.final_response, 'duration_ms': duration_ms})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'event': 'error', 'error': str(e)})}\n\n"

    headers = {
        "Cache-Control": "no-cache, no-transform",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    return StreamingResponse(event_generator(), media_type="text/event-stream", headers=headers)
