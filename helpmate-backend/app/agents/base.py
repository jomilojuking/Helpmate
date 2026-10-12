from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from ..knowledge_base import Entry, KnowledgeBase
from ..llm import LLMClient
from ..schemas import Source

SHARED_RULES = (
    "You are part of Helpmate, an assistant for Morgan State University computer "
    "science students, mostly freshmen and sophomores. Answer ONLY from the "
    "context provided. If the context does not cover the question, say you are "
    "not sure and point the student to their academic advisor or the relevant "
    "campus office. Never invent course numbers, deadlines, policies, or links. "
    "You support students; you do not replace professors, advisors, or staff. "
    "Keep answers short, friendly, and practical."
)

NO_ANSWER = (
    "I couldn't find that in my approved information yet. Please check with your "
    "academic advisor or the relevant Morgan State office to confirm the details."
)


@dataclass
class AgentReply:
    answer: str
    sources: List[Source]


class BaseAgent:
    name: str = "base"
    description: str = ""
    categories: Tuple[str, ...] = ()
    role_prompt: str = ""

    def __init__(self, kb: KnowledgeBase, llm: Optional[LLMClient] = None, top_k: int = 3):
        self.kb = kb
        self.llm = llm
        self.top_k = top_k

    @property
    def system_prompt(self) -> str:
        return f"{SHARED_RULES}\n\n{self.role_prompt}"

    def respond(self, message: str, history: Sequence[Tuple[str, str]] = ()) -> AgentReply:
        hits = self.kb.search(message, self.categories, self.top_k)
        if not hits:
            return AgentReply(NO_ANSWER, [])
        entries = [e for e, _ in hits]
        sources = [
            Source(title=e.title, url=e.url, verified=e.verified, fetched_at=e.fetched_at)
            for e in entries
        ]

        if self.llm is not None:
            answer = self.llm.generate(self.system_prompt, self._build_prompt(message, history, entries))
            if answer:
                return AgentReply(answer, sources)
        return AgentReply(self._compose_from_entries(entries), sources)

    @staticmethod
    def _build_prompt(message: str, history: Sequence[Tuple[str, str]], entries: List[Entry]) -> str:
        context = "\n\n".join(f"[{e.title}]\n{e.text}" for e in entries)
        convo = "\n".join(f"{role}: {text}" for role, text in history[-6:])
        return (
            f"Context:\n{context}\n\n"
            f"Recent conversation:\n{convo or '(none)'}\n\n"
            f"Student question: {message}"
        )

    @staticmethod
    def _compose_from_entries(entries: List[Entry]) -> str:
        lines = ["Here's what I found:"]
        for e in entries:
            lines.append(f"\n{e.title}\n{e.text}")
            if e.url:
                lines.append(f"Source: {e.url}")
        if any(e.category != "learning" and not e.verified for e in entries):
            lines.append("\nSome of this did not come from an official Morgan State page, so please confirm it before acting on it.")
        return "\n".join(lines)
