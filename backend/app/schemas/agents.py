from pydantic import BaseModel, Field


class AgentCreate(BaseModel):
    id: str = Field(..., min_length=2, max_length=50, pattern=r"^[a-zA-Z0-9_\-]+$")
    name: str = Field(..., min_length=1, max_length=100)
    description: str = ""
    system_prompt: str = ""
    model: str = ""
    tools: str = ""
    enabled: bool = True


class AgentUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    model: str | None = None
    tools: str | None = None
    enabled: bool | None = None
