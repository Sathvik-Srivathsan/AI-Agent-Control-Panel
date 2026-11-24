import json
import subprocess
import threading
from abc import ABC, abstractmethod
from typing import Any
import httpx
from app.mcp.protocol import JsonRpcRequest, JsonRpcNotification, JsonRpcResponse


class McpClient(ABC):
    @abstractmethod
    def connect(self) -> None:
        pass

    @abstractmethod
    def disconnect(self) -> None:
        pass

    @abstractmethod
    def list_tools(self) -> list[dict[str, Any]]:
        pass

    @abstractmethod
    def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        pass


class McpStdioClient(McpClient):
    def __init__(self, command: str, args: list[str] | None = None, env: dict[str, str] | None = None):
        self.command = command
        self.args = args or []
        self.env = env
        self.process: subprocess.Popen | None = None
        self._req_id = 0
        self._lock = threading.Lock()

    def _next_id(self) -> int:
        with self._lock:
            self._req_id += 1
            return self._req_id

    def connect(self) -> None:
        if self.process is not None:
            return

        cmd = [self.command] + self.args
        self.process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )

        # 1. Initialize
        init_req = JsonRpcRequest(
            id=self._next_id(),
            method="initialize",
            params={
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "clientInfo": {"name": "AIAgentControlPanel", "version": "0.2.0"},
            },
        )
        self._send(init_req.to_json())
        resp_data = self._read_response()

        # 2. Initialized notification
        init_notif = JsonRpcNotification(method="notifications/initialized")
        self._send(init_notif.to_json())

    def _send(self, line: str) -> None:
        if not self.process or not self.process.stdin:
            raise RuntimeError("MCP process not connected")
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()

    def _read_response(self) -> dict[str, Any]:
        if not self.process or not self.process.stdout:
            raise RuntimeError("MCP process not connected")
        line = self.process.stdout.readline()
        if not line:
            stderr_out = self.process.stderr.read() if self.process.stderr else ""
            raise RuntimeError(f"MCP server closed stream unexpectedly. Stderr: {stderr_out}")
        return json.loads(line.strip())

    def list_tools(self) -> list[dict[str, Any]]:
        req = JsonRpcRequest(id=self._next_id(), method="tools/list")
        self._send(req.to_json())
        data = self._read_response()
        resp = JsonRpcResponse.from_dict(data)
        if resp.error:
            raise RuntimeError(f"tools/list error: {resp.error}")
        return resp.result.get("tools", []) if isinstance(resp.result, dict) else []

    def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        req = JsonRpcRequest(
            id=self._next_id(),
            method="tools/call",
            params={"name": name, "arguments": arguments},
        )
        self._send(req.to_json())
        data = self._read_response()
        resp = JsonRpcResponse.from_dict(data)
        if resp.error:
            return f"MCP Tool Error: {resp.error.get('message', str(resp.error))}"

        content_items = resp.result.get("content", []) if isinstance(resp.result, dict) else []
        texts = [item.get("text", "") for item in content_items if isinstance(item, dict) and "text" in item]
        return "\n".join(texts) if texts else str(resp.result)

    def disconnect(self) -> None:
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=2)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    pass
            self.process = None


class McpHttpClient(McpClient):
    def __init__(self, base_url: str, headers: dict[str, str] | None = None):
        self.base_url = base_url.rstrip("/")
        self.headers = headers or {"Content-Type": "application/json"}
        self._req_id = 0

    def connect(self) -> None:
        # HTTP client is connectionless; verifies availability with initialize
        pass

    def disconnect(self) -> None:
        pass

    def list_tools(self) -> list[dict[str, Any]]:
        self._req_id += 1
        req = JsonRpcRequest(id=self._req_id, method="tools/list")
        with httpx.Client(timeout=10.0) as client:
            res = client.post(f"{self.base_url}/mcp", json=req.params, headers=self.headers)
            res.raise_for_status()
            data = res.json()
        resp = JsonRpcResponse.from_dict(data)
        if resp.error:
            raise RuntimeError(f"HTTP MCP error: {resp.error}")
        return resp.result.get("tools", []) if isinstance(resp.result, dict) else []

    def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        self._req_id += 1
        req = JsonRpcRequest(
            id=self._req_id,
            method="tools/call",
            params={"name": name, "arguments": arguments},
        )
        with httpx.Client(timeout=30.0) as client:
            res = client.post(f"{self.base_url}/mcp", json={"method": req.method, "params": req.params, "id": req.id}, headers=self.headers)
            res.raise_for_status()
            data = res.json()
        resp = JsonRpcResponse.from_dict(data)
        if resp.error:
            return f"MCP HTTP Error: {resp.error.get('message', str(resp.error))}"
        content_items = resp.result.get("content", []) if isinstance(resp.result, dict) else []
        texts = [item.get("text", "") for item in content_items if isinstance(item, dict) and "text" in item]
        return "\n".join(texts) if texts else str(resp.result)
