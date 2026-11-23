import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { fetchRuns, fetchRun } from "../api/client";

export default function RunHistory() {
  const [runs, setRuns] = useState([]);
  const [filterAgent, setFilterAgent] = useState("");
  const [searchPrompt, setSearchPrompt] = useState("");
  const [selectedRunIds, setSelectedRunIds] = useState([]);
  const [comparing, setComparing] = useState(false);
  const [compareData, setCompareData] = useState(null);
  const [compareLoading, setCompareLoading] = useState(false);

  useEffect(() => {
    fetchRuns().then(setRuns).catch(() => {});
  }, []);

  const agents = Array.from(new Set(runs.map((r) => r.agent_id)));

  const filteredRuns = runs.filter((r) => {
    if (filterAgent && r.agent_id !== filterAgent) return false;
    if (searchPrompt && !r.prompt.toLowerCase().includes(searchPrompt.toLowerCase())) return false;
    return true;
  });

  const handleSelectRun = (id) => {
    if (selectedRunIds.includes(id)) {
      setSelectedRunIds(selectedRunIds.filter((x) => x !== id));
    } else {
      if (selectedRunIds.length >= 2) {
        setSelectedRunIds([selectedRunIds[1], id]);
      } else {
        setSelectedRunIds([...selectedRunIds, id]);
      }
    }
  };

  const handleStartCompare = async () => {
    if (selectedRunIds.length !== 2) return;
    try {
      setCompareLoading(true);
      const [runA, runB] = await Promise.all([
        fetchRun(selectedRunIds[0]),
        fetchRun(selectedRunIds[1]),
      ]);
      setCompareData({ runA, runB });
      setComparing(true);
    } catch (e) {
      alert(`Error comparing runs: ${e.message}`);
    } finally {
      setCompareLoading(false);
    }
  };

  return (
    <div className="page">
      <div className="page-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1>Run History</h1>
          <p className="subtitle">Audit, search, and compare all past agent executions.</p>
        </div>
        <div style={{ display: "flex", gap: "8px" }}>
          {selectedRunIds.length === 2 && (
            <button className="btn btn-primary" onClick={handleStartCompare} disabled={compareLoading}>
              {compareLoading ? "Loading..." : "Compare 2 Selected Runs"}
            </button>
          )}
        </div>
      </div>

      <div style={{ display: "flex", gap: "12px", marginBottom: "16px" }}>
        <input
          type="text"
          placeholder="Search by prompt keywords..."
          value={searchPrompt}
          onChange={(e) => setSearchPrompt(e.target.value)}
          style={{ flex: 1 }}
        />
        <select value={filterAgent} onChange={(e) => setFilterAgent(e.target.value)} style={{ width: "200px" }}>
          <option value="">All Agents ({runs.length})</option>
          {agents.map((a) => (
            <option key={a} value={a}>{a}</option>
          ))}
        </select>
      </div>

      {filteredRuns.length === 0 ? (
        <p className="empty">No runs match your filter.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th style={{ width: "40px" }}>Compare</th>
              <th>Agent</th>
              <th>Prompt</th>
              <th>Status</th>
              <th>Duration</th>
              <th>LLM Turns</th>
              <th>Started</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {filteredRuns.map((run) => (
              <tr key={run.id} className={selectedRunIds.includes(run.id) ? "row-selected" : ""}>
                <td style={{ textAlign: "center" }}>
                  <input
                    type="checkbox"
                    checked={selectedRunIds.includes(run.id)}
                    onChange={() => handleSelectRun(run.id)}
                    title="Select to compare (choose 2)"
                  />
                </td>
                <td><strong>{run.agent_id}</strong></td>
                <td className="prompt-cell">{run.prompt.slice(0, 75)}{run.prompt.length > 75 ? "..." : ""}</td>
                <td><span className={`badge badge-${run.status}`}>{run.status}</span></td>
                <td>{run.duration_ms ? `${(run.duration_ms / 1000).toFixed(1)}s` : "-"}</td>
                <td>{run.llm_requests || 1}</td>
                <td>{run.started_at ? new Date(run.started_at).toLocaleTimeString() : "-"}</td>
                <td><Link to={`/runs/${run.id}`}>Details</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {comparing && compareData && (
        <div className="modal-overlay">
          <div className="modal card" style={{ maxWidth: "900px", width: "95%", maxHeight: "90vh", overflowY: "auto" }}>
            <div className="card-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h3>Run Comparison</h3>
              <button className="btn-link" onClick={() => setComparing(false)}>✕ Close</button>
            </div>
            <div className="card-body" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "20px" }}>
              <div className="compare-column card">
                <div className="card-header">
                  <h4>Run A ({compareData.runA.id.slice(0, 8)})</h4>
                  <span className={`badge badge-${compareData.runA.status}`}>{compareData.runA.status}</span>
                </div>
                <div className="card-body" style={{ fontSize: "13px" }}>
                  <p><strong>Agent:</strong> {compareData.runA.agent_id}</p>
                  <p><strong>Duration:</strong> {(compareData.runA.duration_ms / 1000).toFixed(1)}s</p>
                  <p><strong>LLM Turns:</strong> {compareData.runA.llm_requests}</p>
                  <p><strong>Total Tokens:</strong> {compareData.runA.total_tokens || "-"}</p>
                  <div style={{ margin: "10px 0" }}>
                    <strong>Prompt:</strong>
                    <pre style={{ maxHeight: "100px", overflowY: "auto" }}>{compareData.runA.prompt}</pre>
                  </div>
                  <div>
                    <strong>Response:</strong>
                    <pre style={{ maxHeight: "250px", overflowY: "auto" }}>{compareData.runA.final_response}</pre>
                  </div>
                </div>
              </div>

              <div className="compare-column card">
                <div className="card-header">
                  <h4>Run B ({compareData.runB.id.slice(0, 8)})</h4>
                  <span className={`badge badge-${compareData.runB.status}`}>{compareData.runB.status}</span>
                </div>
                <div className="card-body" style={{ fontSize: "13px" }}>
                  <p><strong>Agent:</strong> {compareData.runB.agent_id}</p>
                  <p><strong>Duration:</strong> {(compareData.runB.duration_ms / 1000).toFixed(1)}s</p>
                  <p><strong>LLM Turns:</strong> {compareData.runB.llm_requests}</p>
                  <p><strong>Total Tokens:</strong> {compareData.runB.total_tokens || "-"}</p>
                  <div style={{ margin: "10px 0" }}>
                    <strong>Prompt:</strong>
                    <pre style={{ maxHeight: "100px", overflowY: "auto" }}>{compareData.runB.prompt}</pre>
                  </div>
                  <div>
                    <strong>Response:</strong>
                    <pre style={{ maxHeight: "250px", overflowY: "auto" }}>{compareData.runB.final_response}</pre>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
