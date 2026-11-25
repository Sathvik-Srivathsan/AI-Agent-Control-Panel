import json
import time
import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.db.models import Agent, Run, ToolCall, Message, EvalSuite, EvalCase, EvalRun, EvalResult
from app.ai.client import LLMClient
from app.ai.agent import run_agent
from app.testing.evaluator import evaluate_agent_run


def execute_eval_suite(
    suite_id: str,
    agent_id: str,
    db: Session,
    llm_client: LLMClient | None = None,
    existing_eval_run_id: str | None = None,
) -> EvalRun:
    suite = db.query(EvalSuite).filter(EvalSuite.id == suite_id).first()
    if not suite:
        raise ValueError(f"EvalSuite '{suite_id}' not found")

    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise ValueError(f"Agent '{agent_id}' not found")

    cases = db.query(EvalCase).filter(EvalCase.suite_id == suite_id).all()
    if not cases:
        raise ValueError(f"EvalSuite '{suite_id}' contains no test cases")

    client = llm_client or LLMClient(stream=True)
    suite_start = time.time()

    if existing_eval_run_id:
        eval_run = db.query(EvalRun).filter(EvalRun.id == existing_eval_run_id).first()
        if not eval_run:
            raise ValueError(f"EvalRun '{existing_eval_run_id}' not found")
        eval_run_id = eval_run.id
        eval_run.total_cases = len(cases)
        db.commit()
    else:
        eval_run_id = str(uuid.uuid4())
        eval_run = EvalRun(
            id=eval_run_id,
            suite_id=suite_id,
            agent_id=agent_id,
            status="running",
            total_cases=len(cases),
            started_at=datetime.now(timezone.utc),
        )
        db.add(eval_run)
        db.commit()

    passed_count = 0
    failed_count = 0
    total_case_scores = 0

    for case in cases:
        run_id = str(uuid.uuid4())
        case_start = time.time()

        # Persist standard Run record for tracing
        underlying_run = Run(
            id=run_id,
            agent_id=agent_id,
            prompt=case.prompt,
            status="running",
            model=agent.model,
            started_at=datetime.now(timezone.utc),
        )
        db.add(underlying_run)
        db.commit()

        # Execute agent
        agent_result = run_agent(agent, case.prompt, client)
        case_duration = int((time.time() - case_start) * 1000)

        # Update underlying Run record
        underlying_run.status = agent_result.status
        underlying_run.final_response = agent_result.final_response
        underlying_run.duration_ms = case_duration
        underlying_run.llm_requests = agent_result.llm_requests
        underlying_run.prompt_tokens = agent_result.prompt_tokens
        underlying_run.completion_tokens = agent_result.completion_tokens
        underlying_run.total_tokens = agent_result.total_tokens
        underlying_run.completed_at = datetime.now(timezone.utc)
        if agent_result.error:
            underlying_run.error = agent_result.error
        db.commit()

        # Run assertion evaluation
        report = evaluate_agent_run(case, agent_result, case_duration)
        if report.passed:
            passed_count += 1
        else:
            failed_count += 1
        total_case_scores += report.score

        # Save EvalResult
        assertion_dicts = [
            {
                "name": a.name,
                "passed": a.passed,
                "details": a.details,
                "expected": a.expected,
                "actual": a.actual,
            }
            for a in report.assertions
        ]
        result_record = EvalResult(
            id=str(uuid.uuid4()),
            eval_run_id=eval_run_id,
            case_id=case.id,
            run_id=run_id,
            passed=report.passed,
            score=report.score,
            assertion_results=json.dumps(assertion_dicts),
            actual_response=report.actual_response,
            actual_tools=json.dumps(report.actual_tools),
            duration_ms=case_duration,
            error=report.error,
        )
        db.add(result_record)
        eval_run.passed_cases = passed_count
        eval_run.failed_cases = failed_count
        eval_run.score = int(total_case_scores / (passed_count + failed_count))
        db.commit()

    suite_duration = int((time.time() - suite_start) * 1000)
    avg_score = int(total_case_scores / len(cases)) if cases else 0

    eval_run.status = "passed" if (passed_count == len(cases)) else ("failed" if passed_count == 0 else "partial")
    eval_run.passed_cases = passed_count
    eval_run.failed_cases = failed_count
    eval_run.score = avg_score
    eval_run.duration_ms = suite_duration
    eval_run.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(eval_run)

    return eval_run
