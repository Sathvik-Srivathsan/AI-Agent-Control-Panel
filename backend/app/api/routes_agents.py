from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import Agent
from app.schemas.agents import AgentCreate, AgentUpdate
from app.ai.prompts import get_all_tool_definitions

router = APIRouter(tags=["agents"])


@router.get("/agents")
def list_agents(db: Session = Depends(get_db)):
    agents = db.query(Agent).all()
    return [
        {
            "id": a.id,
            "name": a.name,
            "description": a.description,
            "model": a.model,
            "tools": getattr(a, "tools", "") or "",
            "enabled": a.enabled,
            "created_at": a.created_at.isoformat(),
            "updated_at": a.updated_at.isoformat(),
        }
        for a in agents
    ]


@router.get("/agents/{agent_id}")
def get_agent(agent_id: str, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
    return {
        "id": agent.id,
        "name": agent.name,
        "description": agent.description,
        "system_prompt": agent.system_prompt,
        "model": agent.model,
        "tools": getattr(agent, "tools", "") or "",
        "enabled": agent.enabled,
        "created_at": agent.created_at.isoformat(),
        "updated_at": agent.updated_at.isoformat(),
    }


@router.post("/agents", status_code=201)
def create_agent(req: AgentCreate, db: Session = Depends(get_db)):
    existing = db.query(Agent).filter(Agent.id == req.id).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Agent with id '{req.id}' already exists")

    agent = Agent(
        id=req.id,
        name=req.name,
        description=req.description,
        system_prompt=req.system_prompt,
        model=req.model,
        tools=req.tools,
        enabled=req.enabled,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return {
        "id": agent.id,
        "name": agent.name,
        "description": agent.description,
        "system_prompt": agent.system_prompt,
        "model": agent.model,
        "tools": agent.tools,
        "enabled": agent.enabled,
        "created_at": agent.created_at.isoformat(),
        "updated_at": agent.updated_at.isoformat(),
    }


@router.put("/agents/{agent_id}")
def update_agent(agent_id: str, req: AgentUpdate, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")

    if req.name is not None:
        agent.name = req.name
    if req.description is not None:
        agent.description = req.description
    if req.system_prompt is not None:
        agent.system_prompt = req.system_prompt
    if req.model is not None:
        agent.model = req.model
    if req.tools is not None:
        agent.tools = req.tools
    if req.enabled is not None:
        agent.enabled = req.enabled

    db.commit()
    db.refresh(agent)
    return {
        "id": agent.id,
        "name": agent.name,
        "description": agent.description,
        "system_prompt": agent.system_prompt,
        "model": agent.model,
        "tools": agent.tools,
        "enabled": agent.enabled,
        "created_at": agent.created_at.isoformat(),
        "updated_at": agent.updated_at.isoformat(),
    }


@router.delete("/agents/{agent_id}")
def delete_agent(agent_id: str, db: Session = Depends(get_db)):
    if agent_id == "code-assistant":
        raise HTTPException(status_code=400, detail="Cannot delete default system agent 'code-assistant'")

    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")

    db.delete(agent)
    db.commit()
    return {"status": "deleted", "id": agent_id}


@router.get("/tools")
def list_available_tools():
    tool_defs = get_all_tool_definitions()
    return [
        {
            "name": t["function"]["name"],
            "description": t["function"]["description"],
            "parameters": t["function"].get("parameters", {}),
        }
        for t in tool_defs
    ]
