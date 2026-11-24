import { BrowserRouter, Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import AgentList from "./pages/AgentList";
import AgentDetail from "./pages/AgentDetail";
import WorkspaceExplorer from "./pages/WorkspaceExplorer";
import PromptTemplates from "./pages/PromptTemplates";
import Evaluations from "./pages/Evaluations";
import RunHistory from "./pages/RunHistory";
import RunDetail from "./pages/RunDetail";
import "./App.css";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/agents" element={<AgentList />} />
          <Route path="/agents/:agentId" element={<AgentDetail />} />
          <Route path="/workspace" element={<WorkspaceExplorer />} />
          <Route path="/templates" element={<PromptTemplates />} />
          <Route path="/evals" element={<Evaluations />} />
          <Route path="/runs" element={<RunHistory />} />
          <Route path="/runs/:runId" element={<RunDetail />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
