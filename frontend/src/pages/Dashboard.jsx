import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { fetchHealth, fetchAgents, fetchRuns, fetchMetrics } from "../api/client";

export default function Dashboard() {
  const [health, setHealth] = useState(null);
  const [agents, setAgents] = useState([]);
  const [runs, setRuns] = useState([]);
  const [metrics, setMetrics] = useState(null);

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {});
    fetchAgents().then(setAgents).catch(() => {});
    fetchRuns().then(setRuns).catch(() => {});
    fetchMetrics().then(setMetrics).catch(() => {});
  }, []);

  const recentRuns = runs.slice(0, 5);
  const m = metrics;
  const toolCounts = m?.tool_counts || {};
  const totalToolCalls = m?.total_tool_calls || 0;

  return (
    <div className="page">
      <div className="page-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1>Dashboard</h1>
          <p className="subtitle">Real-time health, performance metrics, and observability across all agents.</p>
        </div>
        <div style={{ display: "flex", gap: "8px" }}>
          <Link to="/workspace" className="btn">Open Workspace</Link>
          <Link to="/templates" className="btn">Browse Templates</Link>
          <Link to="/agents" className="btn btn-primary">Run an Agent</Link>
        </div>
      </div>

      <div className="cards">
        <div className="card">
          <h3>Gateway Status</h3>
          <p className={health?.status === "healthy" ? "status-ok" : "status-err"}>
            {health?.status || "checking..."}
          </p>
        </div>
        <div className="card">
          <h3>Active Agents</h3>
          <p className="stat">{agents.length}</p>
        </div>
        <div className="card">
          <h3>Total Runs</h3>
          <p className="stat">{m ? m.total_runs : "-"}</p>
        </div>
        <div className="card">
          <h3>Success Rate</h3>
          <p className="stat">{m ? `${m.success_rate}%` : "-"}</p>
        </div>
        <div className="card">
          <h3>Avg Latency</h3>
          <p className="stat">{m && m.avg_duration_ms ? `${(m.avg_duration_ms / 1000).toFixed(1)}s` : "-"}</p>
        </div>
        <div className="card">
          <h3>Tool Calls / Run</h3>
          <p className="stat">{m ? m.avg_tool_calls_per_run : "-"}</p>
        </div>
        <div className="card">
          <h3>Avg LLM Requests</h3>
          <p className="stat">{m && m.avg_llm_requests ? m.avg_llm_requests : "-"}</p>
        </div>
        <div className="card">
          <h3>Total Tokens Processed</h3>
          <p className="stat">{m?.total_tokens ? m.total_tokens.toLocaleString() : "-"}</p>
        </div>
      </div>

      {Object.keys(toolCounts).length > 0 && (
        <div className="card" style={{ margin: "20px 0" }}>
          <div className="card-header">
            <h3>Tool Usage Distribution ({totalToolCalls} calls)</h3>
          </div>
          <div className="card-body">
            <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              {Object.entries(toolCounts).map(([toolName, count]) => {
                const pct = totalToolCalls > 0 ? Math.round((count / totalToolCalls) * 100) : 0;
                return (
                  <div key={toolName}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: "13px", marginBottom: "4px" }}>
                      <code>{toolName}</code>
                      <span className="text-muted">{count} calls ({pct}%)</span>
                    </div>
                    <div style={{ width: "100%", height: "8px", background: "var(--border)", borderRadius: "4px", overflow: "hidden" }}>
                      <div style={{ width: `${pct}%`, height: "100%", background: "var(--accent)" }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      <h2>Recent Runs</h2>
      {recentRuns.length === 0 ? (
        <p className="empty">No runs yet. Go to Agents to execute one.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Agent</th>
              <th>Prompt</th>
              <th>Status</th>
              <th>Duration</th>
              <th>Tokens</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {recentRuns.map((run) => (
              <tr key={run.id}>
                <td><strong>{run.agent_id}</strong></td>
                <td className="prompt-cell">{run.prompt.slice(0, 60)}{run.prompt.length > 60 ? "..." : ""}</td>
                <td><span className={`badge badge-${run.status}`}>{run.status}</span></td>
                <td>{run.duration_ms ? `${(run.duration_ms / 1000).toFixed(1)}s` : "-"}</td>
                <td>{run.total_tokens ? run.total_tokens.toLocaleString() : "-"}</td>
                <td><Link to={`/runs/${run.id}`}>View</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
