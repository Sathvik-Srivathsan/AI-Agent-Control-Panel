const API_BASE = import.meta.env.VITE_API_URL || "/api";

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`);
  return res.json();
}

export async function fetchAgents() {
  const res = await fetch(`${API_BASE}/agents`);
  return res.json();
}

export async function fetchAgent(agentId) {
  const res = await fetch(`${API_BASE}/agents/${agentId}`);
  if (!res.ok) throw new Error("Agent not found");
  return res.json();
}

export async function createAgent(data) {
  const res = await fetch(`${API_BASE}/agents`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to create agent");
  }
  return res.json();
}

export async function updateAgent(agentId, data) {
  const res = await fetch(`${API_BASE}/agents/${agentId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to update agent");
  }
  return res.json();
}

export async function deleteAgent(agentId) {
  const res = await fetch(`${API_BASE}/agents/${agentId}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to delete agent");
  }
  return res.json();
}

export async function fetchTools() {
  const res = await fetch(`${API_BASE}/tools`);
  return res.json();
}

export async function runAgent(agentId, prompt, threadId = null) {
  let res;
  try {
    res = await fetch(`${API_BASE}/agents/${agentId}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt, thread_id: threadId }),
    });
  } catch (err) {
    throw new Error(
      `Cannot reach backend API (${err.message || "NetworkError"}). Make sure start-all.ps1 is running.`
    );
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Run failed (HTTP ${res.status})`);
  }
  return res.json();
}

export async function runAgentStream(agentId, prompt, threadId = null, onEvent = () => {}) {
  const res = await fetch(`${API_BASE}/agents/${agentId}/run/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt, thread_id: threadId }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Stream connection failed");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let receivedDone = false;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed || trimmed.startsWith(":")) {
          // Keepalive comment or empty line, ignore
          continue;
        }
        if (trimmed.startsWith("data: ")) {
          try {
            const payload = JSON.parse(trimmed.slice(6));
            if (payload.event === "done") {
              receivedDone = true;
            }
            onEvent(payload);
          } catch (e) {
            console.warn("Failed to parse SSE line:", trimmed, e);
          }
        }
      }
    }
  } catch (err) {
    // If the reader threw an input stream error but we already processed 'done', ignore
    if (!receivedDone) {
      throw new Error(
        err.message?.includes("input stream")
          ? "Stream interrupted by browser. The model is running; switch off 'Stream' toggle for non-streaming execution."
          : (err.message || "Streaming failed")
      );
    }
  } finally {
    try {
      reader.releaseLock();
    } catch (_) {}
  }
}

export async function fetchRuns(threadId = null, agentId = null) {
  const params = new URLSearchParams();
  if (threadId) params.append("thread_id", threadId);
  if (agentId) params.append("agent_id", agentId);
  const q = params.toString() ? `?${params.toString()}` : "";
  const res = await fetch(`${API_BASE}/runs${q}`);
  return res.json();
}

export async function fetchRun(runId) {
  const res = await fetch(`${API_BASE}/runs/${runId}`);
  if (!res.ok) throw new Error("Run not found");
  return res.json();
}

export async function fetchRunTools(runId) {
  const res = await fetch(`${API_BASE}/runs/${runId}/tools`);
  if (!res.ok) throw new Error("Run not found");
  return res.json();
}

export async function fetchRunMessages(runId) {
  const res = await fetch(`${API_BASE}/runs/${runId}/messages`);
  if (!res.ok) throw new Error("Run not found");
  return res.json();
}

export async function fetchMetrics() {
  const res = await fetch(`${API_BASE}/metrics`);
  return res.json();
}

export async function fetchPromptTemplates(agentId = null) {
  const q = agentId ? `?agent_id=${encodeURIComponent(agentId)}` : "";
  const res = await fetch(`${API_BASE}/prompt-templates${q}`);
  return res.json();
}

export async function createPromptTemplate(data) {
  const res = await fetch(`${API_BASE}/prompt-templates`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to create prompt template");
  }
  return res.json();
}

export async function deletePromptTemplate(templateId) {
  const res = await fetch(`${API_BASE}/prompt-templates/${templateId}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to delete template");
  }
  return res.json();
}

export async function fetchWorkspaceFiles() {
  const res = await fetch(`${API_BASE}/workspace`);
  return res.json();
}

export async function fetchWorkspaceFile(path) {
  const res = await fetch(`${API_BASE}/workspace/file?path=${encodeURIComponent(path)}`);
  if (!res.ok) throw new Error("Failed to load file");
  return res.json();
}

export async function saveWorkspaceFile(path, content) {
  const res = await fetch(`${API_BASE}/workspace/file`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, content }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to save file");
  }
  return res.json();
}

export async function deleteWorkspaceFile(path) {
  const res = await fetch(`${API_BASE}/workspace/file?path=${encodeURIComponent(path)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to delete file");
  }
  return res.json();
}

export async function fetchEvalSuites() {
  const res = await fetch(`${API_BASE}/evals/suites`);
  return res.json();
}

export async function fetchEvalSuite(suiteId) {
  const res = await fetch(`${API_BASE}/evals/suites/${suiteId}`);
  if (!res.ok) throw new Error("Suite not found");
  return res.json();
}

export async function runEvalSuite(suiteId, agentId, asyncMode = true) {
  const res = await fetch(`${API_BASE}/evals/suites/${suiteId}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ agent_id: agentId, async_mode: asyncMode }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Eval run failed");
  }
  return res.json();
}

export async function fetchEvalRun(evalRunId) {
  const res = await fetch(`${API_BASE}/evals/runs/${evalRunId}`);
  if (!res.ok) throw new Error("Eval run not found");
  return res.json();
}

export async function fetchMcpServers() {
  const res = await fetch(`${API_BASE}/evals/mcp/servers`);
  return res.json();
}

export async function registerMcpServer(data) {
  const res = await fetch(`${API_BASE}/evals/mcp/servers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to register MCP server");
  }
  return res.json();
}

