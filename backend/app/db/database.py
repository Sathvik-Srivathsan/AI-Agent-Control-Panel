from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.config import settings
from app.db.models import Base

_DB_PATH = Path(__file__).resolve().parents[2] / "agent_control.db"
engine = create_engine(
    f"sqlite:///{_DB_PATH}",
    connect_args={"check_same_thread": False, "timeout": 30},
)
SessionLocal = sessionmaker(bind=engine)


def init_db():
    Base.metadata.create_all(bind=engine)
    _migrate()


def _migrate():
    with engine.begin() as conn:
        rows = conn.exec_driver_sql("PRAGMA table_info(runs)").fetchall()
        columns = {row[1] for row in rows}
        if rows and "llm_requests" not in columns:
            conn.exec_driver_sql(
                "ALTER TABLE runs ADD COLUMN llm_requests INTEGER NOT NULL DEFAULT 0"
            )
        if rows and "thread_id" not in columns:
            conn.exec_driver_sql(
                "ALTER TABLE runs ADD COLUMN thread_id TEXT"
            )
        if rows and "prompt_tokens" not in columns:
            conn.exec_driver_sql(
                "ALTER TABLE runs ADD COLUMN prompt_tokens INTEGER DEFAULT 0"
            )
        if rows and "completion_tokens" not in columns:
            conn.exec_driver_sql(
                "ALTER TABLE runs ADD COLUMN completion_tokens INTEGER DEFAULT 0"
            )
        if rows and "total_tokens" not in columns:
            conn.exec_driver_sql(
                "ALTER TABLE runs ADD COLUMN total_tokens INTEGER DEFAULT 0"
            )

        agent_rows = conn.exec_driver_sql("PRAGMA table_info(agents)").fetchall()
        agent_columns = {row[1] for row in agent_rows}
        if agent_rows and "tools" not in agent_columns:
            conn.exec_driver_sql(
                "ALTER TABLE agents ADD COLUMN tools TEXT NOT NULL DEFAULT ''"
            )

        tpl_rows = conn.exec_driver_sql("PRAGMA table_info(prompt_templates)").fetchall()
        tpl_columns = {row[1] for row in tpl_rows}
        if tpl_rows and "agent_id" not in tpl_columns:
            conn.exec_driver_sql(
                "ALTER TABLE prompt_templates ADD COLUMN agent_id TEXT NOT NULL DEFAULT 'all'"
            )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
