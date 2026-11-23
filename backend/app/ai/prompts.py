from app.db.models import Agent

ALL_TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files and directories at a given path within the workspace. Returns directory listing or file info.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path within the workspace directory. Defaults to root if empty.",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a file within the workspace. Returns the file content as text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path to the file within the workspace directory.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write or overwrite content to a file in the workspace directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path to the file within the workspace.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Text content to write into the file.",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web for current information, documentation, and external facts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query to look up on the web.",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of search results to retrieve (1-10, default 5).",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": "Execute a Python script in a sandboxed subprocess inside the workspace and get stdout/stderr.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "Python source code to execute.",
                    }
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delegate_task",
            "description": "Delegate a subtask to another agent configured in the system and return its response.",
            "parameters": {
                "type": "object",
                "properties": {
                    "agent_id": {
                        "type": "string",
                        "description": "ID of the target agent to delegate to (e.g. 'code-assistant', 'research-assistant').",
                    },
                    "prompt": {
                        "type": "string",
                        "description": "The specific instruction/subtask for the agent.",
                    },
                },
                "required": ["agent_id", "prompt"],
            },
        },
    },
]


def build_system_prompt(agent: Agent) -> str:
    return agent.system_prompt


def get_all_tool_definitions() -> list[dict]:
    return list(ALL_TOOL_DEFINITIONS)


def build_tool_definitions(allowed_tools: list[str] | str | None = None) -> list[dict]:
    if allowed_tools is None:
        # Default behavior for backwards compatibility with tests and default code-assistant
        return [t for t in ALL_TOOL_DEFINITIONS if t["function"]["name"] in ("list_files", "read_file")]

    if isinstance(allowed_tools, str):
        if allowed_tools.strip().lower() in ("all", "*"):
            return list(ALL_TOOL_DEFINITIONS)
        allowed_tools = [t.strip() for t in allowed_tools.split(",") if t.strip()]

    if not allowed_tools:
        return [t for t in ALL_TOOL_DEFINITIONS if t["function"]["name"] in ("list_files", "read_file")]

    return [t for t in ALL_TOOL_DEFINITIONS if t["function"]["name"] in allowed_tools]
