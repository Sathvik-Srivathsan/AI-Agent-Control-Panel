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
    template: str = Field(..., min_length=1)


@router.get("")
def list_prompt_templates(db: Session = Depends(get_db)):
    templates = db.query(PromptTemplate).order_by(PromptTemplate.created_at.desc()).all()
    return [
        {
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "category": t.category,
            "template": t.template,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in templates
    ]


@router.post("", status_code=201)
def create_prompt_template(req: PromptTemplateCreate, db: Session = Depends(get_db)):
    template_id = str(uuid.uuid4())[:8]
    item = PromptTemplate(
        id=template_id,
        title=req.title,
        description=req.description,
        category=req.category,
        template=req.template,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "category": item.category,
        "template": item.template,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }


@router.delete("/{template_id}")
def delete_prompt_template(template_id: str, db: Session = Depends(get_db)):
    item = db.query(PromptTemplate).filter(PromptTemplate.id == template_id).first()
    if not item:
        raise HTTPException(status_code=404, detail=f"Prompt template '{template_id}' not found")
    db.delete(item)
    db.commit()
    return {"status": "deleted", "id": template_id}
