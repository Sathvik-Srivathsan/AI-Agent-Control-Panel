from pydantic import BaseModel


class RunRequest(BaseModel):
    prompt: str
    thread_id: str | None = None


class ToolCallResponse(BaseModel):
    tool: str
    status: str


class RunResponse(BaseModel):
    run_id: str
    agent: str
    status: str
    response: str
    duration_ms: int
    tool_calls: list[ToolCallResponse]
    thread_id: str | None = None
    llm_requests: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
