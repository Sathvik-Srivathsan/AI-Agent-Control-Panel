import json
import logging
from typing import Any
from app.mcp.client import McpClient, McpStdioClient, McpHttpClient
from app.tools.registry import register_tool, get_tool

logger = logging.getLogger(__name__)


class McpServerManager:
    def __init__(self):
        self._servers: dict[str, dict[str, Any]] = {}
        self._clients: dict[str, McpClient] = {}
        self._mcp_tools: dict[str, dict[str, Any]] = {}

    def register_server(
        self,
        server_id: str,
        name: str,
        transport: str = "stdio",
        command: str = "",
        args: list[str] | None = None,
        url: str = "",
        env: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        self._servers[server_id] = {
            "id": server_id,
            "name": name,
            "transport": transport,
            "command": command,
            "args": args or [],
            "url": url,
            "env": env or {},
        }

        if transport == "stdio" and command:
            client = McpStdioClient(command=command, args=args, env=env)
        elif transport == "http" and url:
            client = McpHttpClient(base_url=url)
        else:
            raise ValueError(f"Unsupported MCP transport '{transport}' or missing configuration")

        try:
            client.connect()
            tools = client.list_tools()
            self._clients[server_id] = client

            registered_defs = []
            for t in tools:
                tool_name = t.get("name", "")
                namespaced_name = f"mcp_{server_id}_{tool_name}"
                description = t.get("description", f"MCP Tool from {name}")
                input_schema = t.get("inputSchema", {"type": "object", "properties": {}})

                # Build tool definition for OpenAI function calling
                def_item = {
                    "type": "function",
                    "function": {
                        "name": namespaced_name,
                        "description": f"[{name} MCP] {description}",
                        "parameters": input_schema,
                    },
                }
                self._mcp_tools[namespaced_name] = {
                    "definition": def_item,
                    "server_id": server_id,
                    "original_name": tool_name,
                }
                registered_defs.append(def_item)

                # Register execution callable in tool registry
                def make_executor(cid=server_id, tname=tool_name):
                    def mcp_executor(**kwargs):
                        c = self._clients.get(cid)
                        if not c:
                            return f"Error: MCP client '{cid}' is disconnected"
                        return c.call_tool(tname, kwargs)
                    return mcp_executor

                # Register both namespaced and bare name if not conflicting
                register_tool(namespaced_name)(make_executor())
                if not get_tool(tool_name):
                    register_tool(tool_name)(make_executor())

            return registered_defs
        except Exception as e:
            logger.warning(f"Failed to connect MCP server '{server_id}': {e}")
            return []

    def unregister_server(self, server_id: str) -> None:
        if server_id in self._clients:
            try:
                self._clients[server_id].disconnect()
            except Exception:
                pass
            del self._clients[server_id]

        if server_id in self._servers:
            del self._servers[server_id]

        to_remove = [k for k, v in self._mcp_tools.items() if v.get("server_id") == server_id]
        for k in to_remove:
            del self._mcp_tools[k]

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        return [v["definition"] for v in self._mcp_tools.values()]

    def list_active_servers(self) -> list[dict[str, Any]]:
        return [
            {
                **info,
                "connected": info["id"] in self._clients,
                "tool_count": sum(1 for v in self._mcp_tools.values() if v.get("server_id") == info["id"]),
            }
            for info in self._servers.values()
        ]


mcp_manager = McpServerManager()
