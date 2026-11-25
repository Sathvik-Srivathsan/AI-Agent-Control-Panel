import { useState, useEffect } from "react";
import { useParams, Link, useLocation } from "react-router-dom";
import { fetchAgent, updateAgent, runAgent, runAgentStream, fetchPromptTemplates, fetchTools } from "../api/client";

export default function AgentDetail() {
  const { agentId } = useParams();
  const location = useLocation();
  const [agent, setAgent] = useState(null);
  const [allTools, setAllTools] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [prompt, setPrompt] = useState(location.state?.prefilledPrompt || "");
  const [running, setRunning] = useState(false);
  const [useStream, setUseStream] = useState(false);
  const [useThread, setUseThread] = useState(true);
  const [threadId, setThreadId] = useState(null);
  const [streamEvents, setStreamEvents] = useState([]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  // Agent editing state
  const [isEditing, setIsEditing] = useState(false);
  const [editName, setEditName] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [editPrompt, setEditPrompt] = useState("");
  const [editModel, setEditModel] = useState("");
  const [editTools, setEditTools] = useState([]);
  const [editEnabled, setEditEnabled] = useState(true);

  const loadAgent = () => {
    fetchAgent(agentId)
      .then((data) => {
        setAgent(data);
        setEditName(data.name);
        setEditDesc(data.description);
        setEditPrompt(data.system_prompt);
        setEditModel(data.model || "");
        setEditEnabled(data.enabled);
        const toolsList = data.tools ? data.tools.split(",").map((t) => t.trim()).filter(Boolean) : ["list_files", "read_file"];
        setEditTools(toolsList);
      })
      .catch(() => setError("Agent not found"));
  };

  useEffect(() => {
    loadAgent();
    fetchTools().then(setAllTools).catch(() => {});
    fetchPromptTemplates(agentId).then(setTemplates).catch(() => {});
  }, [agentId]);

  const handleSaveEdit = async () => {
    try {
      await updateAgent(agentId, {
        name: editName,
        description: editDesc,
        system_prompt: editPrompt,
        model: editModel,
        tools: editTools.join(","),
        enabled: editEnabled,
      });
      setIsEditing(false);
      loadAgent();
    } catch (err) {
      alert(`Failed to save settings: ${err.message}`);
    }
  };

  const handleRun = async () => {
    if (!prompt.trim() || running) return;
    setRunning(true);
    setResult(null);
    setError(null);
    setStreamEvents([]);

    const currentThread = useThread ? (threadId || crypto.randomUUID()) : null;
    if (useThread && !threadId) {
      setThreadId(currentThread);
    }

    if (useStream) {
      try {
        await runAgentStream(agentId, prompt, currentThread, (ev) => {
          setStreamEvents((prev) => [...prev, ev]);
          if (ev.event === "done") {
            setResult({
              run_id: ev.run_id,
              status: ev.status,
              response: ev.response,
              duration_ms: ev.duration_ms,
              tool_calls: [],
            });
          } else if (ev.event === "error") {
            setError(ev.error);
          }
        });
      } catch (e) {
        console.warn("Stream interrupted, attempting standard run fallback...", e);
        try {
          const res = await runAgent(agentId, prompt, currentThread);
          setResult(res);
        } catch (fallbackErr) {
          setError(fallbackErr.message || e.message);
        }
      } finally {
        setRunning(false);
      }
    } else {
      try {
        const res = await runAgent(agentId, prompt, currentThread);
        setResult(res);
      } catch (e) {
        setError(e.message);
      } finally {
        setRunning(false);
      }
    }
  };

  const handleApplyTemplate = (e) => {
    const tplId = e.target.value;
    const found = templates.find((t) => t.id === tplId);
    if (found) {
      setPrompt(found.template);
    }
  };

  const toggleTool = (toolName) => {
    if (editTools.includes(toolName)) {
      setEditTools(editTools.filter((t) => t !== toolName));
    } else {
      setEditTools([...editTools, toolName]);
    }
  };

  if (!agent) return <div className="page"><p>Loading...</p></div>;

  return (
    <div className="page">
      <Link to="/agents" className="back-link">← Back to Agents</Link>
      
      <div className="agent-detail-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div>
          <h1>{agent.name}</h1>
          <p className="agent-desc">{agent.description}</p>
        </div>
        <button className="btn" onClick={() => setIsEditing(!isEditing)}>
          {isEditing ? "Cancel Editing" : "Configure Agent"}
        </button>
      </div>

      {isEditing && (
        <div className="card" style={{ marginBottom: "20px" }}>
          <div className="card-header">
            <h3>Edit Agent Configuration</h3>
          </div>
          <div className="card-body">
            <label>
              Agent Name:
              <input type="text" value={editName} onChange={(e) => setEditName(e.target.value)} />
            </label>
            <label>
              Description:
              <input type="text" value={editDesc} onChange={(e) => setEditDesc(e.target.value)} />
            </label>
            <label>
              Model Override:
              <input type="text" value={editModel} onChange={(e) => setEditModel(e.target.value)} placeholder="e.g. ollama/qwen2.5:1.5b" />
            </label>
            <label>
              System Prompt:
              <textarea rows={6} value={editPrompt} onChange={(e) => setEditPrompt(e.target.value)} />
            </label>
            <div style={{ margin: "12px 0" }}>
              <span style={{ fontSize: "13px", fontWeight: "600", display: "block", marginBottom: "6px" }}>Assigned Tools:</span>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))", gap: "8px" }}>
                {allTools.map((t) => (
                  <label key={t.name} style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px" }}>
                    <input
                      type="checkbox"
                      checked={editTools.includes(t.name)}
                      onChange={() => toggleTool(t.name)}
                    />
                    <code>{t.name}</code>
                  </label>
                ))}
              </div>
            </div>
            <label style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <input type="checkbox" checked={editEnabled} onChange={(e) => setEditEnabled(e.target.checked)} />
              Agent Enabled
            </label>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "12px" }}>
              <button className="btn" onClick={() => setIsEditing(false)}>Cancel</button>
              <button className="btn btn-primary" onClick={handleSaveEdit}>Save Changes</button>
            </div>
          </div>
        </div>
      )}

      <div className="run-section">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
          <h2>Execute Agent</h2>
          <div style={{ display: "flex", gap: "12px", alignItems: "center" }}>
            <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px", margin: 0 }}>
              <input type="checkbox" checked={useStream} onChange={(e) => setUseStream(e.target.checked)} />
              Live SSE Stream
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px", margin: 0 }}>
              <input type="checkbox" checked={useThread} onChange={(e) => setUseThread(e.target.checked)} />
              Conversational Memory
            </label>
          </div>
        </div>

        <div className="model-info" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <span>Model: </span>
            <strong>{agent.model || "configured via environment"}</strong>
            {threadId && <span className="badge" style={{ marginLeft: "12px" }}>Thread: {threadId.slice(0, 8)}</span>}
          </div>
          {templates.length > 0 && (
            <select onChange={handleApplyTemplate} defaultValue="" style={{ maxWidth: "260px", padding: "4px 8px" }}>
              <option value="" disabled>Load prompt for {agent.name} ({templates.length})...</option>
              {templates.map((t) => (
                <option key={t.id} value={t.id}>[{t.category}] {t.title}</option>
              ))}
            </select>
          )}
        </div>

        {templates.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "6px", marginBottom: "10px" }}>
            {templates.map((t) => (
              <button
                key={t.id}
                type="button"
                className="btn"
                style={{ fontSize: "12px", padding: "4px 10px" }}
                onClick={() => setPrompt(t.template)}
                title={t.description}
              >
                {t.title}
              </button>
            ))}
          </div>
        )}

        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Enter your prompt or instruction for this agent..."
          rows={4}
          disabled={running}
        />
        
        <div style={{ display: "flex", gap: "8px", marginTop: "8px" }}>
          <button onClick={handleRun} disabled={running || !prompt.trim()} className="btn-run">
            {running ? "Running..." : "Run Agent"}
          </button>
          {threadId && (
            <button className="btn" onClick={() => { setThreadId(null); setStreamEvents([]); setResult(null); }}>
              Reset Thread
            </button>
          )}
        </div>
      </div>

      {streamEvents.length > 0 && (
        <div className="card stream-box" style={{ marginTop: "16px" }}>
          <div className="card-header">
            <h3>Live Execution Stream</h3>
          </div>
          <div className="card-body">
            <ul className="stream-events-list">
              {streamEvents.map((ev, i) => (
                <li key={i} className={`stream-item ${ev.event}`}>
                  <span className="event-badge">{ev.event}</span>
                  {ev.event === "start" && <span>Agent run started...</span>}
                  {ev.event === "llm_request" && <span>Turn #{ev.round} dispatched to LLM</span>}
                  {ev.event === "tool_call_start" && <span>Executing tool: <code>{ev.tool}</code></span>}
                  {ev.event === "tool_call_end" && (
                    <span>
                      Tool <code>{ev.tool}</code> completed ({ev.status}, {ev.duration_ms}ms)
                    </span>
                  )}
                  {ev.event === "final_response" && <span>Generating final synthesis...</span>}
                  {ev.event === "done" && <span>Run completed successfully in {ev.duration_ms}ms</span>}
                  {ev.event === "error" && <span className="text-danger">{ev.error}</span>}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {error && (
        <div className="result-card error">
          <h3>Error</h3>
          <p>{error}</p>
        </div>
      )}

      {result && (
        <div className="result-card">
          <h3>Execution Result</h3>
          <div className="result-meta">
            <span className={`badge badge-${result.status}`}>{result.status}</span>
            <span>Duration: {(result.duration_ms / 1000).toFixed(1)}s</span>
            <Link to={`/runs/${result.run_id}`}>View Full Run Details →</Link>
          </div>
          {result.tool_calls && result.tool_calls.length > 0 && (
            <div className="tool-timeline">
              <h4>Tool Calls</h4>
              <ol>
                {result.tool_calls.map((tc, i) => (
                  <li key={i}>
                    <span className="tool-name">{tc.tool}</span>
                    <span className={`badge badge-${tc.status}`}>{tc.status}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}
          <div className="response-box">
            <h4>Response</h4>
            <pre>{result.response}</pre>
          </div>
        </div>
      )}

      <div className="system-prompt-section">
        <h3>System Prompt</h3>
        <pre className="system-prompt">{agent.system_prompt}</pre>
      </div>
    </div>
  );
}
