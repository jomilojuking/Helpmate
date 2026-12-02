"""Ties the pieces together: route -> agent -> response, with per-session memory."""
from __future__ import annotations

import threading
import uuid
from collections import deque
from dataclasses import dataclass, field
from time import monotonic
from typing import Deque, Dict, Optional, Tuple

from .agents.base import BaseAgent
from .router import QuestionRouter
from .schemas import ChatResponse

DISCLAIMER = (
    "Helpmate shares approved Morgan State information to help you get started. "
    "It does not replace your professors, advisors, or university staff."
)


@dataclass
class Session:
    history: Deque[Tuple[str, str]] = field(default_factory=lambda: deque(maxlen=12))
    last_agent: Optional[str] = None


class Orchestrator:
    def __init__(self, router: QuestionRouter, agents: Dict[str, BaseAgent]):
        self.router = router
        self.agents = agents
        self._sessions: Dict[str, Session] = {}
        self._session_last_active: Dict[str, float] = {}
        self._lock = threading.Lock()

    def _get_session(self, session_id: str) -> Session:
        with self._lock:
            now = monotonic()
            expired_ids = [
                stale_id
                for stale_id, last_active in self._session_last_active.items()
                if now - last_active >= 30 * 60
            ]
            for stale_id in expired_ids:
                self._sessions.pop(stale_id, None)
                del self._session_last_active[stale_id]

            self._session_last_active[session_id] = now
            return self._sessions.setdefault(session_id, Session())

    def reset_session(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)
            self._session_last_active.pop(session_id, None)

    def handle(self, message: str, session_id: Optional[str] = None, profile: Optional[str] = None) -> ChatResponse:
        session_id = session_id or uuid.uuid4().hex
        session = self._get_session(session_id)

        decision = self.router.route(message)
        agent_name, confidence = decision.agent, decision.confidence
        # Vague follow-ups ("can you give an example?") stay with the last agent.
        if decision.total == 0 and session.last_agent:
            agent_name = session.last_agent

        reply = self.agents[agent_name].respond(message, list(session.history), profile)

        session.history.append(("Student", message))
        session.history.append(("Helpmate", reply.answer))
        session.last_agent = agent_name

        return ChatResponse(
            session_id=session_id,
            agent=agent_name,
            confidence=confidence,
            answer=reply.answer,
            sources=reply.sources,
            disclaimer=DISCLAIMER,
        )
