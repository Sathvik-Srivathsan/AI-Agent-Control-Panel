import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db.models import PromptTemplate

router = APIRouter(prefix="/prompt-templates", tags=["templates"])


class PromptTemplateCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    description: str = ""
    category: str = "General"
    agent_id: str = "all"
    template: str = Field(..., min_length=1)


def _serialize_template(t: PromptTemplate) -> dict:
    return {
        "id": t.id,
        "title": t.title,
        "description": t.description,
        "category": t.category,
        "agent_id": getattr(t, "agent_id", "all") or "all",
        "template": t.template,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }


@router.get("")
def list_prompt_templates(agent_id: str | None = None, db: Session = Depends(get_db)):
    query = db.query(PromptTemplate)
    if agent_id:
        query = query.filter(PromptTemplate.agent_id.in_([agent_id, "all"]))
    templates = query.order_by(PromptTemplate.created_at.desc()).all()
    return [_serialize_template(t) for t in templates]


@router.post("", status_code=201)
def create_prompt_template(req: PromptTemplateCreate, db: Session = Depends(get_db)):
    template_id = str(uuid.uuid4())[:8]
    item = PromptTemplate(
        id=template_id,
        title=req.title,
        description=req.description,
        category=req.category,
        agent_id=req.agent_id or "all",
        template=req.template,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize_template(item)


@router.delete("/{template_id}")
def delete_prompt_template(template_id: str, db: Session = Depends(get_db)):
    item = db.query(PromptTemplate).filter(PromptTemplate.id == template_id).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Prompt template '{template_id}' not found")
    db.delete(item)
    db.commit()
    return {"status": "deleted", "id": template_id}
