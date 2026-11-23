import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { fetchPromptTemplates, createPromptTemplate, deletePromptTemplate, fetchAgents } from "../api/client";

export default function PromptTemplates() {
  const [templates, setTemplates] = useState([]);
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newCategory, setNewCategory] = useState("Code Quality");
  const [newDescription, setNewDescription] = useState("");
  const [newTemplate, setNewTemplate] = useState("");
  const navigate = useNavigate();

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);
      const [tData, aData] = await Promise.all([fetchPromptTemplates(), fetchAgents()]);
      setTemplates(tData);
      setAgents(aData);
    } catch (err) {
      setError(err.message || "Failed to load templates");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await createPromptTemplate({
        title: newTitle,
        category: newCategory,
        description: newDescription,
        template: newTemplate,
      });
      setShowModal(false);
      setNewTitle("");
      setNewDescription("");
      setNewTemplate("");
      loadData();
    } catch (err) {
      alert(`Error creating template: ${err.message}`);
    }
  };

  const handleDelete = async (id, title) => {
    if (!confirm(`Delete template '${title}'?`)) return;
    try {
      await deletePromptTemplate(id);
      loadData();
    } catch (err) {
      alert(`Failed to delete: ${err.message}`);
    }
  };

  const handleUseTemplate = (templateText) => {
    const defaultAgent = agents[0]?.id || "code-assistant";
    navigate(`/agents/${defaultAgent}`, { state: { prefilledPrompt: templateText } });
  };

  return (
    <div className="templates-page">
      <div className="page-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h2>Prompt Templates</h2>
          <p className="subtitle">Pre-configured recipes and reusable task prompts for agents.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}>+ New Template</button>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {loading && <p>Loading templates...</p>}

      <div className="templates-grid">
        {templates.map((tpl) => (
          <div key={tpl.id} className="card template-card">
            <div className="card-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div>
                <span className="badge category-badge">{tpl.category}</span>
                <h3 style={{ marginTop: "4px" }}>{tpl.title}</h3>
              </div>
              <button
                className="btn-link text-danger"
                onClick={() => handleDelete(tpl.id, tpl.title)}
                title="Delete template"
              >
                ✕
              </button>
            </div>
            <div className="card-body">
              <p className="text-muted" style={{ marginBottom: "12px", fontSize: "13px" }}>{tpl.description}</p>
              <div className="template-box">
                <code>{tpl.template}</code>
              </div>
            </div>
            <div className="card-footer" style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
              <button
                className="btn"
                onClick={() => {
                  navigator.clipboard.writeText(tpl.template);
                  alert("Copied to clipboard!");
                }}
              >
                Copy
              </button>
              <button
                className="btn btn-primary"
                onClick={() => handleUseTemplate(tpl.template)}
              >
                Use with Agent
              </button>
            </div>
          </div>
        ))}
      </div>

      {showModal && (
        <div className="modal-overlay">
          <div className="modal card">
            <div className="card-header">
              <h3>Create Prompt Template</h3>
            </div>
            <form onSubmit={handleCreate} className="card-body">
              <label>
                Title:
                <input
                  type="text"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. Memory Leak Investigation"
                  required
                />
              </label>
              <label>
                Category:
                <select value={newCategory} onChange={(e) => setNewCategory(e.target.value)}>
                  <option value="Code Quality">Code Quality</option>
                  <option value="Testing">Testing</option>
                  <option value="Security">Security</option>
                  <option value="Research">Research</option>
                  <option value="General">General</option>
                </select>
              </label>
              <label>
                Description:
                <input
                  type="text"
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  placeholder="Short description of what this prompt accomplishes"
                />
              </label>
              <label>
                Template Text:
                <textarea
                  rows={4}
                  value={newTemplate}
                  onChange={(e) => setNewTemplate(e.target.value)}
                  placeholder="Enter the reusable prompt instructions..."
                  required
                />
              </label>
              <div className="modal-actions" style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "16px" }}>
                <button type="button" className="btn" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Save Template</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
