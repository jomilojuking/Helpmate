from __future__ import annotations

import json
import logging
import secrets
import threading
import time
from typing import List, Optional

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from .agents import build_agents
from .config import Settings
from .ingest.pipeline import cache_is_stale, cache_status, run_ingest
from .knowledge_base import KnowledgeBase
from .llm import build_llm
from .orchestrator import Orchestrator
from .router import QuestionRouter
from .transcript_routes import register_transcript
from .schemas import AgentInfo, ChatRequest, ChatResponse, FeedbackRequest, Source

log = logging.getLogger("helpmate")


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or Settings.from_env()
    kb = KnowledgeBase.from_files(settings.cache_path, settings.curated_path)
    llm = build_llm(settings)
    agents = build_agents(kb, llm, settings.top_k)

    app = FastAPI(title="Helpmate API", version="0.2.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        # Any page served from this computer may call the API, whatever the port:
        # VS Code Live Server (5500), python -m http.server, Vite, and so on.
        allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.settings = settings
    app.state.kb = kb
    app.state.orchestrator = Orchestrator(QuestionRouter(), agents)

    refresh_lock = threading.Lock()

    def refresh_kb() -> bool:
        """Re-fetch every source, then hot-swap the new index into the running app."""
        if not refresh_lock.acquire(blocking=False):
            return False  # a refresh is already running
        try:
            for r in run_ingest(settings):
                log.info("ingest %s %s %s", r.status, r.entries, r.url)
            kb.reload()
            return True
        except Exception:
            log.exception("knowledge base refresh failed")
            return False
        finally:
            refresh_lock.release()

    app.state.refresh = refresh_kb
    register_transcript(app, kb, llm)
    if settings.refresh_hours > 0 and cache_is_stale(settings.cache_path, settings.refresh_hours):
        threading.Thread(target=refresh_kb, daemon=True).start()

    def orchestrator(request: Request) -> Orchestrator:
        return request.app.state.orchestrator

    @app.get("/health")
    def health():
        return {"status": "ok", "kb_entries": len(kb.entries)}

    @app.get("/agents", response_model=List[AgentInfo])
    def list_agents(orch: Orchestrator = Depends(orchestrator)):
        return [AgentInfo(name=a.name, description=a.description) for a in orch.agents.values()]

    @app.post("/chat", response_model=ChatResponse)
    def chat(body: ChatRequest, orch: Orchestrator = Depends(orchestrator)):
        return orch.handle(body.message, body.session_id, body.profile)

    @app.get("/kb/search", response_model=List[Source])
    def kb_search(q: str = Query(min_length=1), category: Optional[str] = None, limit: int = Query(5, ge=1, le=20)):
        cats = [category] if category else None
        return [
            Source(title=e.title, url=e.url, verified=e.verified, fetched_at=e.fetched_at)
            for e, _ in kb.search(q, cats, limit)
        ]

    @app.get("/kb/status")
    def kb_status():
        """Per-source ingestion status: when each page was last read and whether it worked."""
        return {"entries": len(kb.entries), "sources": cache_status(settings)}

    @app.post("/admin/refresh", status_code=202)
    def admin_refresh(background: BackgroundTasks, x_admin_token: Optional[str] = Header(default=None)):
        if not settings.admin_token or not x_admin_token or not secrets.compare_digest(
            x_admin_token, settings.admin_token
        ):
            raise HTTPException(status_code=403, detail="refresh disabled or token invalid")
        background.add_task(refresh_kb)
        return {"status": "refresh started"}

    @app.post("/feedback")
    def feedback(body: FeedbackRequest):
        record = {"ts": time.time(), **body.model_dump()}
        path = settings.feedback_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        return {"status": "recorded"}

    return app


app = create_app()
