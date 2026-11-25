from sqlalchemy import Column, String, Text, Boolean, DateTime, Integer, ForeignKey, func
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=False, default="")
    system_prompt = Column(Text, nullable=False, default="")
    model = Column(String, nullable=False, default="")
    tools = Column(Text, nullable=False, default="")
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    runs = relationship("Run", back_populates="agent")


class Run(Base):
    __tablename__ = "runs"

    id = Column(String, primary_key=True)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    prompt = Column(Text, nullable=False)
    final_response = Column(Text, nullable=True)
    status = Column(String, nullable=False, default="pending")
    model = Column(String, nullable=False, default="")
    started_at = Column(DateTime, nullable=False, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    llm_requests = Column(Integer, nullable=False, default=0)
    thread_id = Column(String, nullable=True)
    prompt_tokens = Column(Integer, nullable=True, default=0)
    completion_tokens = Column(Integer, nullable=True, default=0)
    total_tokens = Column(Integer, nullable=True, default=0)
    error = Column(Text, nullable=True)

    agent = relationship("Agent", back_populates="runs")
    tool_calls = relationship("ToolCall", back_populates="run")
    messages = relationship("Message", back_populates="run")


class ToolCall(Base):
    __tablename__ = "tool_calls"

    id = Column(String, primary_key=True)
    run_id = Column(String, ForeignKey("runs.id"), nullable=False)
    tool_name = Column(String, nullable=False)
    arguments = Column(Text, nullable=False, default="{}")
    result = Column(Text, nullable=True)
    status = Column(String, nullable=False, default="pending")
    started_at = Column(DateTime, nullable=False, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)
    duration_ms = Column(Integer, nullable=True)

    run = relationship("Run", back_populates="tool_calls")


class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True)
    run_id = Column(String, ForeignKey("runs.id"), nullable=False)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    run = relationship("Run", back_populates="messages")


class PromptTemplate(Base):
    __tablename__ = "prompt_templates"

    id = Column(String, primary_key=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False, default="")
    category = Column(String, nullable=False, default="general")
    agent_id = Column(String, nullable=False, default="all")
    template = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class McpServer(Base):
    __tablename__ = "mcp_servers"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    transport = Column(String, nullable=False, default="stdio")
    command = Column(String, nullable=False, default="")
    args = Column(Text, nullable=False, default="[]")
    env = Column(Text, nullable=False, default="{}")
    url = Column(String, nullable=False, default="")
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class EvalSuite(Base):
    __tablename__ = "eval_suites"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    cases = relationship("EvalCase", back_populates="suite", cascade="all, delete-orphan")
    runs = relationship("EvalRun", back_populates="suite", cascade="all, delete-orphan")


class EvalCase(Base):
    __tablename__ = "eval_cases"

    id = Column(String, primary_key=True)
    suite_id = Column(String, ForeignKey("eval_suites.id"), nullable=False)
    name = Column(String, nullable=False)
    prompt = Column(Text, nullable=False)
    expected_tools = Column(Text, nullable=False, default="[]")
    forbidden_tools = Column(Text, nullable=False, default="[]")
    expected_output = Column(Text, nullable=False, default="[]")
    forbidden_output = Column(Text, nullable=False, default="[]")
    max_duration_ms = Column(Integer, nullable=True)
    max_llm_requests = Column(Integer, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())

    suite = relationship("EvalSuite", back_populates="cases")
    results = relationship("EvalResult", back_populates="case", cascade="all, delete-orphan")


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id = Column(String, primary_key=True)
    suite_id = Column(String, ForeignKey("eval_suites.id"), nullable=False)
    agent_id = Column(String, nullable=False)
    status = Column(String, nullable=False, default="pending")
    score = Column(Integer, nullable=False, default=0)
    total_cases = Column(Integer, nullable=False, default=0)
    passed_cases = Column(Integer, nullable=False, default=0)
    failed_cases = Column(Integer, nullable=False, default=0)
    duration_ms = Column(Integer, nullable=True)
    started_at = Column(DateTime, nullable=False, server_default=func.now())
    completed_at = Column(DateTime, nullable=True)

    suite = relationship("EvalSuite", back_populates="runs")
    results = relationship("EvalResult", back_populates="eval_run", cascade="all, delete-orphan")


class EvalResult(Base):
    __tablename__ = "eval_results"

    id = Column(String, primary_key=True)
    eval_run_id = Column(String, ForeignKey("eval_runs.id"), nullable=False)
    case_id = Column(String, ForeignKey("eval_cases.id"), nullable=False)
    run_id = Column(String, nullable=True)
    passed = Column(Boolean, nullable=False, default=False)
    score = Column(Integer, nullable=False, default=0)
    assertion_results = Column(Text, nullable=False, default="[]")
    actual_response = Column(Text, nullable=True)
    actual_tools = Column(Text, nullable=False, default="[]")
    duration_ms = Column(Integer, nullable=True)
    error = Column(Text, nullable=True)

    eval_run = relationship("EvalRun", back_populates="results")
    case = relationship("EvalCase", back_populates="results")


