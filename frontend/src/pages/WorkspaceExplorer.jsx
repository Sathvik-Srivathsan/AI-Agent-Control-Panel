import { useState, useEffect } from "react";
import { fetchWorkspaceFiles, fetchWorkspaceFile, saveWorkspaceFile, deleteWorkspaceFile } from "../api/client";

export default function WorkspaceExplorer() {
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileContent, setFileContent] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveStatus, setSaveStatus] = useState("");
  const [newFilePath, setNewFilePath] = useState("");
  const [showNewFileModal, setShowNewFileModal] = useState(false);

  const loadFiles = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchWorkspaceFiles();
      setFiles(data);
    } catch (err) {
      setError(err.message || "Failed to load workspace files");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFiles();
  }, []);

  const handleSelectFile = async (path) => {
    try {
      setSelectedFile(path);
      setSaveStatus("");
      const data = await fetchWorkspaceFile(path);
      setFileContent(data.content || "");
    } catch (err) {
      alert(`Error loading file: ${err.message}`);
    }
  };

  const handleSave = async () => {
    if (!selectedFile) return;
    try {
      setSaving(true);
      await saveWorkspaceFile(selectedFile, fileContent);
      setSaveStatus("Saved successfully!");
      setTimeout(() => setSaveStatus(""), 3000);
      loadFiles();
    } catch (err) {
      alert(`Failed to save: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (path) => {
    if (!confirm(`Are you sure you want to delete '${path}'?`)) return;
    try {
      await deleteWorkspaceFile(path);
      if (selectedFile === path) {
        setSelectedFile(null);
        setFileContent("");
      }
      loadFiles();
    } catch (err) {
      alert(`Failed to delete: ${err.message}`);
    }
  };

  const handleCreateNewFile = async (e) => {
    e.preventDefault();
    if (!newFilePath.trim()) return;
    try {
      await saveWorkspaceFile(newFilePath.trim(), "");
      setShowNewFileModal(false);
      setNewFilePath("");
      await loadFiles();
      handleSelectFile(newFilePath.trim());
    } catch (err) {
      alert(`Failed to create file: ${err.message}`);
    }
  };

  return (
    <div className="workspace-page">
      <div className="page-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h2>Workspace File Explorer</h2>
          <p className="subtitle">Inspect and edit files accessible to agents in the sandboxed workspace.</p>
        </div>
        <div style={{ display: "flex", gap: "8px" }}>
          <button className="btn" onClick={loadFiles}>Refresh</button>
          <button className="btn btn-primary" onClick={() => setShowNewFileModal(true)}>+ New File</button>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="workspace-layout">
        <div className="workspace-sidebar card">
          <div className="card-header">
            <h3>Files ({files.filter(f => f.type === "file").length})</h3>
          </div>
          {loading && <p className="card-body">Loading workspace...</p>}
          {!loading && files.length === 0 && (
            <p className="card-body text-muted">Workspace directory is empty.</p>
          )}
          <ul className="file-list">
            {files.map((file) => (
              <li
                key={file.path}
                className={`file-item ${selectedFile === file.path ? "active" : ""}`}
                onClick={() => file.type === "file" && handleSelectFile(file.path)}
                style={{ cursor: file.type === "file" ? "pointer" : "default" }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: "8px", overflow: "hidden" }}>
                  <span className="file-icon">{file.type === "directory" ? "📁" : "📄"}</span>
                  <span className="file-name" title={file.path}>{file.name}</span>
                </div>
                {file.type === "file" && (
                  <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                    <span className="text-muted" style={{ fontSize: "11px" }}>{file.size} B</span>
                    <button
                      className="btn-link text-danger"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(file.path);
                      }}
                      title="Delete file"
                    >
                      ✕
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </div>

        <div className="workspace-editor card">
          {selectedFile ? (
            <>
              <div className="card-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div>
                  <h3>{selectedFile}</h3>
                  {saveStatus && <span className="status-badge success" style={{ marginLeft: "8px" }}>{saveStatus}</span>}
                </div>
                <div style={{ display: "flex", gap: "8px" }}>
                  <button className="btn btn-primary" onClick={handleSave} disabled={saving}>
                    {saving ? "Saving..." : "Save File"}
                  </button>
                </div>
              </div>
              <div className="card-body" style={{ padding: "0" }}>
                <textarea
                  className="code-editor"
                  value={fileContent}
                  onChange={(e) => setFileContent(e.target.value)}
                  placeholder="File content..."
                  spellCheck={false}
                />
              </div>
            </>
          ) : (
            <div className="card-body" style={{ textAlign: "center", padding: "60px 20px" }}>
              <p className="text-muted">Select a file from the list to view and edit, or create a new file.</p>
            </div>
          )}
        </div>
      </div>

      {showNewFileModal && (
        <div className="modal-overlay">
          <div className="modal card">
            <div className="card-header">
              <h3>Create New Workspace File</h3>
            </div>
            <form onSubmit={handleCreateNewFile} className="card-body">
              <label>
                File Path (e.g. <code>app.py</code> or <code>src/utils.py</code>):
                <input
                  type="text"
                  value={newFilePath}
                  onChange={(e) => setNewFilePath(e.target.value)}
                  placeholder="script.py"
                  required
                  autoFocus
                />
              </label>
              <div className="modal-actions" style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "16px" }}>
                <button type="button" className="btn" onClick={() => setShowNewFileModal(false)}>Cancel</button>
                <button type="submit" className="btn btn-primary">Create</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
