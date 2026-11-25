from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from app.db.database import init_db, SessionLocal
from app.db.seed import seed_agents
from app.api.routes_agents import router as agents_router
from app.api.routes_runs import router as runs_router
from app.api.routes_templates import router as templates_router
from app.api.routes_workspace import router as workspace_router
from app.api.routes_evals import router as evals_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_agents(db)
    finally:
        db.close()
    yield


app = FastAPI(title="AI Agent Control Panel", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents_router)
app.include_router(runs_router)
app.include_router(templates_router)
app.include_router(workspace_router)
app.include_router(evals_router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)}"},
        headers={"Access-Control-Allow-Origin": "*"},
    )


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "0.1.0",
    }