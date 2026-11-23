import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { fetchAgents, createAgent, deleteAgent, fetchTools } from "../api/client";

export default function AgentList() {
  const [agents, setAgents] = useState([]);
  const [tools, setTools] = useState([]);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newId, setNewId] = useState("");
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newPrompt, setNewPrompt] = useState("");
  const [newModel, setNewModel] = useState("");
  const [selectedTools, setSelectedTools] = useState(["list_files", "read_file"]);

  const loadAgents = () => {
    fetchAgents().then(setAgents).catch(() => {});
  };

  useEffect(() => {
    loadAgents();
    fetchTools().then(setTools).catch(() => {});
  }, []);

  const handleToolToggle = (toolName) => {
    if (selectedTools.includes(toolName)) {
      setSelectedTools(selectedTools.filter((t) => t !== toolName));
    } else {
      setSelectedTools([...selectedTools, toolName]);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await createAgent({
        id: newId.trim().toLowerCase(),
        name: newName.trim(),
        description: newDesc.trim(),
        system_prompt: newPrompt.trim(),
        model: newModel.trim(),
        tools: selectedTools.join(","),
        enabled: true,
      });
      setShowCreateModal(false);
      setNewId("");
      setNewName("");
      setNewDesc("");
      setNewPrompt("");
      setNewModel("");
      loadAgents();
    } catch (err) {
      alert(`Error creating agent: ${err.message}`);
    }
  };

  const handleDelete = async (e, id, name) => {
    e.preventDefault();
    e.stopPropagation();
    if (!confirm(`Are you sure you want to delete agent '${name}'?`)) return;
    try {
      await deleteAgent(id);
      loadAgents();
    } catch (err) {
      alert(`Failed to delete: ${err.message}`);
    }
  };

  return (
    <div className="page">
      <div className="page-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1>Agents</h1>
          <p className="subtitle">Configure and run specialized autonomous agents with assigned toolsets.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>+ New Agent</button>
      </div>

      {agents.length === 0 ? (
        <p className="empty">No agents found.</p>
      ) : (
        <div className="agent-grid">
          {agents.map((agent) => {
            const agentTools = agent.tools ? agent.tools.split(",").map((t) => t.trim()).filter(Boolean) : ["list_files", "read_file"];
            return (
              <div key={agent.id} className="agent-card-wrapper" style={{ position: "relative" }}>
                <Link to={`/agents/${agent.id}`} className="agent-card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                    <h3>{agent.name}</h3>
                    {agent.id !== "code-assistant" && (
                      <button
                        className="btn-link text-danger"
                        onClick={(e) => handleDelete(e, agent.id, agent.name)}
                        title="Delete agent"
                        style={{ padding: "0 4px" }}
                      >
                        ✕
                      </button>
                    )}
                  </div>
                  <p>{agent.description}</p>
                  <div className="agent-tools-tags" style={{ display: "flex", flexWrap: "wrap", gap: "4px", margin: "8px 0" }}>
                    {agentTools.map((t) => (
                      <span key={t} className="tool-tag">{t}</span>
                    ))}
                  </div>
                  <div className="agent-meta">
                    <span className={`badge badge-${agent.enabled ? "success" : "disabled"}`}>
                      {agent.enabled ? "Enabled" : "Disabled"}
                    </span>
                    <span className="model-tag">{agent.model || "default model"}</span>
                  </div>
                </Link>
              </div>
            );
          })}
        </div>
      )}

      {showCreateModal && (
        <div className="modal-overlay">
          <div className="modal card" style={{ maxWidth: "560px", width: "100%" }}>
            <div className="card-header">
              <h3>Create New Agent</h3>
            </div>
            <form onSubmit={handleCreate} className="card-body">
              <label>
                Agent ID:
                <input
                  type="text"
                  value={newId}
                  onChange={(e) => setNewId(e.target.value)}
                  placeholder="e.g. refactor-bot"
                  required
                />
              </label>
              <label>
                Agent Name:
                <input
                  type="text"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Refactoring Assistant"
                  required
                />
              </label>
              <label>
                Description:
                <input
                  type="text"
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder="What is this agent's specialty?"
                />
              </label>
              <label>
                Model Override (optional):
                <input
                  type="text"
                  value={newModel}
                  onChange={(e) => setNewModel(e.target.value)}
                  placeholder="e.g. ollama/qwen2.5:1.5b (leave blank for default)"
                />
              </label>
              <label>
                System Prompt:
                <textarea
                  rows={4}
                  value={newPrompt}
                  onChange={(e) => setNewPrompt(e.target.value)}
                  placeholder="Define the agent's role, persona, and instructions..."
                  required
                />
              </label>
              <div style={{ marginTop: "12px" }}>
                <span style={{ fontSize: "13px", fontWeight: "600", display: "block", marginBottom: "6px" }}>Allowed Tools:</span>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" }}>
                  {tools.map((t) => (
                    <label key={t.name} style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px", margin: "0" }}>
                      <input
                        type="checkbox"
                        checked={selectedTools.includes(t.name)}
                        onChange={() => handleToolToggle(t.name)}
                      />
                      <code>{t.name}</code>
                    </label>
                  ))}
                </div>
              </div>
              <div className="modal-actions" style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "20px" }}>
                <button type="button" className="btn" onClick={() => setShowCreateModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Create Agent</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
