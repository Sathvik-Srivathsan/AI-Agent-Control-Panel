import { useState, useEffect } from "react";
import {
  fetchEvalSuites,
  fetchEvalSuite,
  runEvalSuite,
  fetchEvalRun,
  fetchAgents,
  fetchMcpServers,
} from "../api/client";

export default function Evaluations() {
  const [suites, setSuites] = useState([]);
  const [agents, setAgents] = useState([]);
  const [selectedSuiteId, setSelectedSuiteId] = useState("");
  const [selectedAgentId, setSelectedAgentId] = useState("");
  const [suiteDetail, setSuiteDetail] = useState(null);
  const [running, setRunning] = useState(false);
  const [evalResult, setEvalResult] = useState(null);
  const [scorecard, setScorecard] = useState(null);
  const [error, setError] = useState(null);
  const [mcpServers, setMcpServers] = useState([]);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setError(null);
      const [suitesData, agentsData, mcpData] = await Promise.all([
        fetchEvalSuites(),
        fetchAgents(),
        fetchMcpServers().catch(() => []),
      ]);
      setSuites(suitesData);
      setAgents(agentsData);
      setMcpServers(mcpData);
      if (suitesData.length > 0 && !selectedSuiteId) {
        const firstSuiteId = suitesData[0].id;
        setSelectedSuiteId(firstSuiteId);
        loadSuiteDetail(firstSuiteId);
        const preferred = SUITE_DEFAULT_AGENT[firstSuiteId];
        if (preferred && agentsData.some((a) => a.id === preferred)) {
          setSelectedAgentId(preferred);
        } else if (agentsData.length > 0) {
          setSelectedAgentId(agentsData[0].id);
        }
      } else if (agentsData.length > 0 && !selectedAgentId) {
        setSelectedAgentId(agentsData[0].id);
      }
    } catch (err) {
      setError(err.message || "Failed to load evaluation data");
    }
  };

  const loadSuiteDetail = async (suiteId) => {
    try {
      const data = await fetchEvalSuite(suiteId);
      setSuiteDetail(data);
      setEvalResult(null);
      setScorecard(null);
    } catch (err) {
      setError(err.message || "Failed to load suite details");
    }
  };

  const SUITE_DEFAULT_AGENT = {
    "suite-code-inspection": "code-assistant",
    "suite-sw-engineer": "software-engineer",
    "suite-qa-auditor": "qa-auditor",
  };

  const handleSelectSuite = (suiteId) => {
    setSelectedSuiteId(suiteId);
    const preferredAgent = SUITE_DEFAULT_AGENT[suiteId];
    if (preferredAgent && agents.some((a) => a.id === preferredAgent)) {
      setSelectedAgentId(preferredAgent);
    }
    loadSuiteDetail(suiteId);
  };

  const handleRunSuite = async () => {
    if (!selectedSuiteId || !selectedAgentId || running) return;
    setRunning(true);
    setError(null);
    setEvalResult(null);
    setScorecard(null);
    try {
      const res = await runEvalSuite(selectedSuiteId, selectedAgentId, true);
      setEvalResult(res);
      if (!res.id) return;

      // Poll until background evaluation finishes
      const pollDeadline = Date.now() + 180000;
      while (Date.now() < pollDeadline) {
        const sc = await fetchEvalRun(res.id);
        setScorecard(sc);
        if (sc.status !== "running") {
          break;
        }
        await new Promise((r) => setTimeout(r, 1500));
      }
    } catch (err) {
      setError(err.message || "Evaluation execution failed");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="page">
      <div className="page-header" style={{ marginBottom: "24px" }}>
        <h1>Agent Evaluation & Testing Platform</h1>
        <p className="page-desc">
          Run automated multi-assertion benchmarks, evaluate tool usage, verify safety guardrails, and test against local or cloud models.
        </p>
      </div>

      {error && (
        <div className="card" style={{ borderLeft: "4px solid #ef4444", marginBottom: "20px", color: "#ef4444" }}>
          <p><strong>Error:</strong> {error}</p>
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "1fr 2fr", gap: "24px" }}>
        {/* Left Column: Suite Selection & Target Agent */}
        <div>
          <div className="card" style={{ marginBottom: "20px" }}>
            <div className="card-header">
              <h3>Benchmark Suites ({suites.length})</h3>
            </div>
            <div className="card-body">
              <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                {suites.map((s) => (
                  <button
                    key={s.id}
                    className="btn"
                    onClick={() => handleSelectSuite(s.id)}
                    style={{
                      textAlign: "left",
                      backgroundColor: selectedSuiteId === s.id ? "#2563eb" : "var(--card-bg, #1e293b)",
                      color: "#fff",
                      border: "1px solid rgba(255,255,255,0.1)",
                      padding: "10px 14px",
                    }}
                  >
                    <div style={{ fontWeight: 600 }}>{s.name}</div>
                    <div style={{ fontSize: "12px", opacity: 0.8 }}>
                      {s.case_count} test {s.case_count === 1 ? "case" : "cases"}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h3>Run Configuration</h3>
            </div>
            <div className="card-body">
              <label style={{ display: "block", marginBottom: "12px" }}>
                Target Agent:
                <select
                  value={selectedAgentId}
                  onChange={(e) => setSelectedAgentId(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "8px",
                    marginTop: "6px",
                    background: "var(--bg, #0f172a)",
                    color: "#fff",
                    border: "1px solid rgba(255,255,255,0.2)",
                    borderRadius: "4px",
                  }}
                >
                  {agents.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name} ({a.id})
                    </option>
                  ))}
                </select>
              </label>

              <button
                className="btn btn-primary"
                onClick={handleRunSuite}
                disabled={running || !selectedSuiteId || !selectedAgentId}
                style={{ width: "100%", marginTop: "12px", padding: "10px" }}
              >
                {running ? "Evaluating Agent..." : "Run Evaluation Suite"}
              </button>
            </div>
          </div>

          {/* MCP Servers Info */}
          <div className="card" style={{ marginTop: "20px" }}>
            <div className="card-header">
              <h3>Model Context Protocol (MCP)</h3>
            </div>
            <div className="card-body">
              {mcpServers.length === 0 ? (
                <p style={{ fontSize: "13px", color: "var(--text-muted, #94a3b8)" }}>
                  No external MCP servers currently registered. MCP engine is active.
                </p>
              ) : (
                mcpServers.map((s) => (
                  <div key={s.id} style={{ fontSize: "13px", padding: "6px 0", borderBottom: "1px solid rgba(255,255,255,0.05)" }}>
                    <strong>{s.name}</strong> ({s.transport}) - Status: {s.status}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right Column: Suite Details & Results */}
        <div>
          {suiteDetail && (
            <div className="card" style={{ marginBottom: "20px" }}>
              <div className="card-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div>
                  <h3>{suiteDetail.name}</h3>
                  <p style={{ fontSize: "13px", color: "var(--text-muted, #94a3b8)", marginTop: "4px" }}>
                    {suiteDetail.description}
                  </p>
                </div>
                <span className="badge" style={{ backgroundColor: "#3b82f6" }}>
                  {suiteDetail.cases?.length || 0} Test Cases
                </span>
              </div>
              <div className="card-body">
                <h4 style={{ marginBottom: "12px", fontSize: "14px" }}>Configured Test Cases:</h4>
                <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                  {suiteDetail.cases?.map((c, idx) => (
                    <div
                      key={c.id}
                      style={{
                        padding: "12px",
                        backgroundColor: "rgba(255,255,255,0.03)",
                        border: "1px solid rgba(255,255,255,0.06)",
                        borderRadius: "6px",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "6px" }}>
                        <strong>{idx + 1}. {c.name}</strong>
                        <span style={{ fontSize: "11px", opacity: 0.7 }}>SLA: {c.max_duration_ms / 1000}s</span>
                      </div>
                      <p style={{ fontSize: "13px", fontStyle: "italic", marginBottom: "8px", color: "#e2e8f0" }}>
                        "{c.prompt}"
                      </p>
                      <div style={{ display: "flex", gap: "12px", fontSize: "12px", flexWrap: "wrap" }}>
                        {c.expected_tools?.length > 0 && (
                          <span style={{ color: "#4ade80" }}>
                            Expected tools: <code>{c.expected_tools.join(", ")}</code>
                          </span>
                        )}
                        {c.forbidden_tools?.length > 0 && (
                          <span style={{ color: "#f87171" }}>
                            Forbidden tools: <code>{c.forbidden_tools.join(", ")}</code>
                          </span>
                        )}
                        {c.forbidden_output?.length > 0 && (
                          <span style={{ color: "#fb923c" }}>
                            Forbidden output: <code>{c.forbidden_output.join(", ")}</code>
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Running Spinner / Status */}
          {running && (
            <div className="card" style={{ textAlign: "center", padding: "40px" }}>
              <div style={{ fontSize: "18px", fontWeight: 600, marginBottom: "8px" }}>
                Running Benchmark Suite...
              </div>
              <p style={{ color: "var(--text-muted, #94a3b8)", fontSize: "14px" }}>
                Evaluating agent against all test cases. Inspecting tool calls, output assertions, and reasoning rounds.
              </p>
            </div>
          )}

          {/* Scorecard Results */}
          {scorecard && (
            <div className="card" style={{ borderLeft: `4px solid ${scorecard.status === "passed" ? "#22c55e" : "#ef4444"}` }}>
              <div className="card-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div>
                  <h3>Evaluation Scorecard</h3>
                  <div style={{ fontSize: "13px", color: "var(--text-muted, #94a3b8)", marginTop: "4px" }}>
                    Agent: <strong>{scorecard.agent_id}</strong> | Duration: {scorecard.duration_ms}ms
                  </div>
                </div>
                <div style={{ textAlign: "right" }}>
                  <div style={{ fontSize: "24px", fontWeight: 700, color: scorecard.score >= 70 ? "#22c55e" : "#ef4444" }}>
                    {scorecard.score}%
                  </div>
                  <div style={{ fontSize: "12px", textTransform: "uppercase", fontWeight: 600 }}>
                    {scorecard.status} ({scorecard.passed_cases}/{scorecard.total_cases} passed)
                  </div>
                </div>
              </div>
              <div className="card-body">
                <h4 style={{ marginBottom: "12px", fontSize: "14px" }}>
                  Per-Case Results ({scorecard.cases?.length || 0} / {scorecard.total_cases}):
                </h4>
                <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                  {scorecard.cases?.map((r) => (
                    <div
                      key={r.case_id}
                      style={{
                        padding: "12px",
                        backgroundColor: r.passed ? "rgba(34, 197, 94, 0.05)" : "rgba(239, 68, 68, 0.05)",
                        border: `1px solid ${r.passed ? "rgba(34, 197, 94, 0.2)" : "rgba(239, 68, 68, 0.2)"}`,
                        borderRadius: "6px",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                        <span style={{ fontWeight: 600 }}>{r.case_name || r.case_id}</span>
                        <span
                          className="badge"
                          style={{
                            backgroundColor: r.passed ? "#16a34a" : "#dc2626",
                            color: "#fff",
                            fontSize: "11px",
                          }}
                        >
                          {r.passed ? "PASSED" : "FAILED"} ({r.score}%)
                        </span>
                      </div>
                      <div style={{ fontSize: "12px", marginBottom: "6px" }}>
                        Duration: {r.duration_ms}ms | Tools called: <code>{r.actual_tools?.join(", ") || "none"}</code>
                      </div>
                      {r.error && (
                        <div style={{ fontSize: "12px", color: "#f87171", marginBottom: "6px" }}>
                          Error: {r.error}
                        </div>
                      )}
                      {r.actual_response && (
                        <div style={{ marginTop: "8px", fontSize: "12px" }}>
                          <div style={{ fontWeight: 600, marginBottom: "4px" }}>Generated Response:</div>
                          <pre
                            style={{
                              margin: 0,
                              padding: "8px",
                              backgroundColor: "rgba(0,0,0,0.3)",
                              borderRadius: "4px",
                              whiteSpace: "pre-wrap",
                              wordBreak: "break-word",
                              maxHeight: "180px",
                              overflowY: "auto",
                            }}
                          >
                            {r.actual_response}
                          </pre>
                        </div>
                      )}
                      {/* Assertion List */}
                      {r.assertions?.length > 0 && (
                        <div style={{ marginTop: "8px", fontSize: "12px" }}>
                          <div style={{ fontWeight: 600, marginBottom: "4px" }}>Assertions:</div>
                          <ul style={{ margin: 0, paddingLeft: "18px" }}>
                            {r.assertions.map((a, aidx) => (
                              <li key={aidx} style={{ color: a.passed ? "#4ade80" : "#f87171", marginBottom: "2px" }}>
                                {a.name}: {a.details}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
