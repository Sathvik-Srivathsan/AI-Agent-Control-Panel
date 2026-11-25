from app.tools.registry import register_tool
from app.db.database import SessionLocal
from app.db.models import Agent
from app.ai.client import LLMClient


@register_tool("delegate_task")
def delegate_task(agent_id: str, prompt: str) -> str:
    """Delegates a specialized subtask to another configured agent and returns its findings."""
    from app.ai.agent import run_agent

    db = SessionLocal()
    try:
        target_agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not target_agent:
            return f"Error: Agent '{agent_id}' not found"
        if not target_agent.enabled:
            return f"Error: Agent '{agent_id}' is disabled"

        client = LLMClient(stream=True)
        result = run_agent(target_agent, prompt, client)
        if result.status == "error":
            return f"Delegation error from '{agent_id}': {result.error}"
        return f"[Delegation Result from '{target_agent.name}']\n{result.final_response}"
    except Exception as e:
        return f"Delegation failure: {str(e)}"
    finally:
        db.close()
