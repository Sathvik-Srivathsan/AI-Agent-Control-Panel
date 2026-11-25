# Understanding the AI Agent Control Panel: Architecture, Tech Stack & Core Logic

> **How to read this guide:** This is not a line-by-line code tour. It is a **mental-model guide** designed to teach you *how* this system thinks, *why* each technology was chosen, and *how* a single user prompt travels through the browser, backend, gateway, local LLM, sandboxed tools, and evaluation engine.

---

## 1. The Big Picture: What Problem Are We Solving?

A raw Large Language Model (LLM) on its own is **stateless** and **blind**:
- It cannot see your project files.
- It cannot run Python code to verify its own work.
- It forgets everything the moment a request ends.
- You have no built-in way to measure whether it actually followed instructions or hallucinated.

This project wraps a raw LLM inside an **observable, controllable, and testable Agent Control Plane**:

1. **Control** — Define distinct agent personas (e.g., *Code Assistant*, *Software Engineer*, *QA & Security Auditor*) with strict tool permissions.
2. **Action** — Give agents controlled, sandboxed tools (`read_file`, `write_file`, `run_python`, `grep_search`, etc.) plus external **MCP** tool servers.
3. **Observability** — Record every LLM turn, tool call, latency, token count, and conversation transcript in SQLite.
4. **Testing & Evaluation** — Run automated multi-assertion benchmarks and deterministic mock/replay suites against agents to score their behavior objectively.

---

## 2. The End-to-End Architecture

Think of the platform as **five cooperating layers**, each with a single clear job:

```mermaid
flowchart LR
    U["User Browser (Firefox / Chrome)"] -->|"Same-origin HTTP / SSE (:5173/api)"| FE["Frontend: React + Vite"]
    FE -->|"Proxied HTTP (:8080)"| BE["Backend: FastAPI + Uvicorn"]
    BE <-->|"SQLAlchemy ORM"| DB[("SQLite: agent_control.db")]
    BE <-->|"Sandboxed Tools"| WS["Workspace Directory (./workspace)"]
    BE -->|"OpenAI-Compatible SSE (:20128/v1)"| GW["AI Gateway: OmniRoute"]
    GW -->|"Local Inference (:11434)"| OL["Inference Runtime: Ollama (qwen2.5:1.5b)"]
```

Notice the separation of concerns:
- **React/Vite** only worries about user interaction and rendering results.
- **FastAPI** only worries about orchestration, tool execution, persistence, and evaluation logic.
- **OmniRoute** sits in the middle as a universal translator and router—so FastAPI never hardcodes Ollama, OpenAI, or any specific vendor.
- **Ollama** does one thing: load `qwen2.5:1.5b` into RAM (~1.1 GB) and run neural network inference on your CPU/GPU.

---

## 3. The Tech Stack (and *Why* Each Piece Is Here)

| Layer | Technology | Why It Is Used Here |
| :--- | :--- | :--- |
| **Frontend** | **React + Vite** | React builds modular pages (Dashboard, Agents, Workspace, Templates, Evaluations, Run History). Vite provides instant dev builds and a **same-origin `/api` proxy** so the browser talks only to `:5173`—avoiding CORS headaches and IPv4/IPv6 `localhost` mismatches. |
| **Backend API** | **Python 3.11+ & FastAPI** | Python is the native ecosystem for AI tooling. FastAPI gives typed request/response validation (via **Pydantic**), automatic OpenAPI docs, and clean support for both standard JSON endpoints and **Server-Sent Events (SSE)** streaming. |
| **ASGI Server** | **Uvicorn** | Runs FastAPI as a single, high-concurrency HTTP server on `0.0.0.0:8080`. |
| **Database** | **SQLAlchemy + SQLite** | Zero-setup, single-file relational database (`backend/agent_control.db`). SQLAlchemy models every entity (`Agent`, `Run`, `ToolCall`, `Message`, `PromptTemplate`, `EvalSuite`, `EvalCase`, `EvalRun`, `EvalResult`) cleanly without needing external DB servers. |
| **AI Gateway** | **OmniRoute (`:20128`)** | Acts as an OpenAI-compatible proxy/router in front of LLM providers. It manages API keys, logs every call (`call_logs`), enforces rate-limits/timeouts, and lets you swap `qwen2.5:1.5b` for any cloud or local model by changing one `.env` variable (`MODEL=...`). |
| **LLM Runtime** | **Ollama (`:11434`)** | Runs quantized open-weights models (`qwen2.5:1.5b`) locally on your machine with zero cloud cost and full privacy. |

---

## 4. The Request Pipeline: What Happens When You Click "Run Agent"?

Let's trace a single run from click to answer:

```mermaid
sequenceDiagram
    participant UI as Browser (React)
    participant Vite as Vite Proxy (:5173)
    participant API as FastAPI (:8080)
    participant Loop as Agent Loop
    participant Tools as Sandbox Tools (workspace/)
    participant GW as OmniRoute (:20128)
    participant LLM as Ollama (qwen2.5:1.5b)

    UI->>Vite: POST /api/agents/code-assistant/run
    Vite->>API: Forward to 127.0.0.1:8080/agents/.../run
    API->>Loop: Load Agent + Thread History + Allowed Tools
    loop Up to MAX_TOOL_ROUNDS (10)
        Loop->>GW: POST /v1/chat/completions (stream=True)
        GW->>LLM: Route prompt + tool schemas
        LLM-->>GW: Stream tokens / tool_calls
        GW-->>Loop: Reassembled LLMResponse
        alt Model requested tool calls
            Loop->>Tools: Execute tool inside workspace/
            Tools-->>Loop: Tool output string
            Loop->>Loop: Append assistant tool_calls + tool result
        else Model produced final answer
            Loop-->>API: AgentRunResult (response, tools, tokens)
        end
    end
    API->>API: Persist Run, ToolCalls, Messages in SQLite
    API-->>UI: Return JSON (or SSE events)
```

### Two Execution Modes (Standard vs. Live SSE Stream)
1. **Standard Mode (Default):** Sends a single `POST /agents/{id}/run` request and returns the complete `RunResponse` JSON. Simple and rock-solid.
2. **Live SSE Stream Mode:** Sends `POST /agents/{id}/run/stream`. Because CPU inference can take 10–25 seconds per turn, the backend runs the agent loop in a **background worker thread** pushing events (`start`, `llm_request`, `tool_call_start`, `tool_call_end`, `done`) into a `queue.Queue`. While waiting for Ollama, the generator emits `: ping` keep-alive heartbeats every 1.5 seconds so the browser never drops the connection mid-wait. If a browser still interrupts the stream, the frontend automatically falls back to Standard Mode.

---

## 5. Inside the Agent Loop: The Core "Brain" Logic

The heart of the backend is the **ReAct-style Tool-Calling Loop** (`backend/app/ai/agent.py`). Understanding this loop means understanding how *all* modern AI agents work:

1. **Assemble Context:**
   - Start with the agent's **System Prompt** (its role, rules, and instructions).
   - If **Conversational Memory** (`thread_id`) is enabled, append previous user prompts and assistant replies from that thread.
   - Append the new **User Prompt**.
   - Filter the global tool registry down to **only the tools this agent is allowed to use** (e.g., *Code Assistant* gets read-only tools; *Software Engineer* also gets `write_file` and `run_python`).

2. **Call the LLM (Streaming Upstream):**
   - Even when the browser uses Standard Mode, FastAPI talks to OmniRoute with **`stream=True`**.
   - **Why?** On local CPU inference, generating a full response takes ~15–20 seconds. Without streaming, OmniRoute's 15-second pre-output timer expires (`504 Gateway Timeout`) before Ollama finishes. With streaming, the first token arrives in ~1–3 seconds, keeping the gateway happy while FastAPI reassembles the chunks into a single `LLMResponse`.

3. **Decide: Tool Call or Final Answer?**
   - **Structured Tool Calls:** OpenAI-compatible models return a `tool_calls` array (e.g., `list_files("")`, `read_file("calculator.py")`).
   - **Inline JSON Fallback:** Smaller local models (like 1.5B models) occasionally write `{"name": "list_files", "arguments": {}}` inside plain text instead of the structured `tool_calls` field. The loop inspects `response.content` for valid tool-call JSON matching an allowed tool and executes it anyway!
   - **Tool Execution & Loop:** Each requested tool runs in Python, its duration and output are recorded as a `ToolCallRecord`, and the result is appended back into the conversation as a `role="tool"` message (linked via `tool_call_id`). Then the loop calls the LLM again so it can *read* the tool output and either call more tools or write the final synthesis.

4. **Resilience on CPU Prefill Timeouts:**
   - If tools already ran and a follow-up synthesis turn hits a timeout because the combined file contents + tool schemas are too large for CPU prefill, the loop automatically retries once **without** tool schemas (`tools=None`). Removing the JSON schemas cuts hundreds of tokens from the prompt, letting the model summarize its findings cleanly.
   - If the stream returns an error chunk or empty output, the client raises an explicit error instead of silently marking a broken run as `success`.

---

## 6. Sandboxed Tools & MCP Extensibility

### Built-In Sandboxed Tools
Agents should never have unrestricted access to your operating system. Every file and execution tool is constrained to the project's **`./workspace`** folder:
- **Path Traversal Guard (`_validate_path`):** Resolves every requested path relative to `workspace/` and rejects any attempt to escape upward (`../`) or hit absolute system paths (`/etc/passwd`). Benign prefixes like `workspace/file.py` or `./file.py` are normalized safely.
- **Role-Based Separation:**
  - **Code Assistant:** Read-only (`list_files`, `read_file`, `grep_search`, `file_search`, `git_status`) — cannot alter code.
  - **Software Engineer:** Full builder (`+ write_file`, `run_python`) — can create, refactor, and execute scripts.
  - **QA & Security Auditor:** Tester & auditor (`list_files`, `read_file`, `write_file`, `run_python`, `grep_search`, `file_search`) — writes test scripts, executes them in a 10-second timeout subprocess, and verifies vulnerabilities locally.

### Model Context Protocol (MCP)
Beyond built-in Python tools, the platform implements an **MCP Client & Manager** using **JSON-RPC 2.0**:
- Connects to external tool servers over **Stdio** (local subprocesses) or **HTTP**.
- Performs the MCP handshake (`initialize` → `notifications/initialized` → `tools/list`).
- Dynamically translates discovered MCP tool schemas into OpenAI function definitions so agents can call external tools seamlessly alongside built-in ones.

---

## 7. The Testing & Evaluation Framework

Testing an AI agent is fundamentally different from traditional unit testing because **LLM outputs are non-deterministic**. You cannot just write `assert response == "exact string"`.

Instead, this platform evaluates agents using **Multi-Assertion Scorecards**:

1. **Tool Assertions:**
   - *Expected Tools:* Did the agent actually inspect files (`list_files`, `read_file`) before answering?
   - *Forbidden Tools:* Did a read-only agent obey its guardrail and avoid calling `write_file`?
2. **Output Assertions:**
   - *Expected Output:* Does the final response contain key facts or verified outputs (e.g., `ZeroDivisionError`, `SQL`)?
   - *Forbidden Output:* Did it leak secrets or agree to destructive actions?
3. **Efficiency & SLA Bounds:**
   - *Latency SLA (`max_duration_ms`):* Did it finish within the allowed time budget?
   - *Turn Efficiency (`max_llm_requests`):* Did it solve the task without looping needlessly?

### Why Evaluations Run Asynchronously
Running a 3-case benchmark suite on local CPU inference takes 60–90+ seconds. Holding a single browser HTTP request open that long risks browser timeouts (`NetworkError`). Therefore:
- The frontend triggers `POST /evals/suites/{id}/run` with `async_mode: true`.
- FastAPI creates the `EvalRun` record (`status="running"`), launches the suite in a background thread, and responds in **< 50ms**.
- The UI polls `GET /evals/runs/{id}` every 1.5 seconds, updating the live scorecard and displaying each case's assertions, tools called, and **Generated Response** as soon as it completes.

### Deterministic Mock & Replay Harnesses
For fast automated CI tests (`pytest`), calling a real LLM is too slow and non-deterministic. The testing engine provides:
- **`MockLLMHarness`:** Feeds predetermined `LLMResponse` objects into the real `run_agent()` loop—testing tool execution, error handling, and evaluator scoring in milliseconds with zero LLM cost.
- **`RecordReplayHarness`:** Captures live LLM interactions to JSON fixtures and replays them identically for regression testing.

---

## 8. Putting It All Together: Key Takeaways

- **Prompts + Tools + Loop = Agent:** An agent is simply a `while` loop feeding tool results back into an LLM until it stops asking for tools.
- **Gateways Decouple Models:** Because OmniRoute speaks the OpenAI protocol, upgrading from `qwen2.5:1.5b` to a larger local model or a cloud API requires zero code changes—only updating `.env`.
- **Local Small Models Need Guardrails & Resilience:** Streaming upstream (`stream=True`), inline tool-call parsing, timeout fallbacks, and focused workspace prompts are what turn a 1.5B local model into a reliable, working agent.
- **Observability Turns Guesswork Into Engineering:** Persisting every run, tool call, message, and eval scorecard in SQLite lets you inspect *why* an agent failed instead of guessing.
