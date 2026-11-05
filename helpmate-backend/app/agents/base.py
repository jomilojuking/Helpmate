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
    "Keep answers short, friendly, and practical. "
    "Write plain text only, because the chat window does not render Markdown: "
    "no asterisks, no # headings, no backticks. To list things, put each item on "
    "its own line starting with a hyphen."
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

    def _retrieve(self, message: str):
        """Find the passages for a question. Agents can override this."""
        return self.kb.search(self._search_query(message), self.categories, self.top_k)

    def _search_query(self, message: str) -> str:
        """What to search for. Agents can override this to clean up the query."""
        return message
    def respond(self, message: str, history: Sequence[Tuple[str, str]] = ()) -> AgentReply:
        hits = self._retrieve(message)
        if not hits:
            return AgentReply(NO_ANSWER, [])
        entries = [e for e, _ in hits]

        if self.llm is not None:
            answer = self.llm.generate(self.system_prompt, self._build_prompt(message, history, entries))
            if answer:
                return AgentReply(answer, self._sources(entries))

        # No language model (or it failed): quote the best passage(s) directly,
        # and cite only the pages that were actually quoted.
        quoted = self._pick_for_quote(entries)
        return AgentReply(self._compose_from_entries(quoted), self._sources(quoted))

    @staticmethod
    def _sources(entries: List[Entry]) -> List[Source]:
        """One source per page, labelled with the page's name. Several passages
        from the same page would otherwise show up as repeated links."""
        sources: List[Source] = []
        seen = set()
        for e in entries:
            key = e.url or e.title
            if key in seen:
                continue
            seen.add(key)
            sources.append(
                Source(
                    title=e.page_title or e.title,
                    url=e.url,
                    verified=e.verified,
                    fetched_at=e.fetched_at,
                )
            )
        return sources

    @staticmethod
    def _pick_for_quote(entries: List[Entry]) -> List[Entry]:
        """The best passage, plus the next best one only if it comes from a different page."""
        chosen = [entries[0]]
        for e in entries[1:]:
            if len(chosen) == 2:
                break
            if e.url and all(e.url != c.url for c in chosen):
                chosen.append(e)
        return chosen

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
        text = "\n\n".join(f"{e.title}\n{e.text}" for e in entries)
        if any(e.category != "learning" and not e.verified for e in entries):
            text += (
                "\n\nSome of this did not come from an official Morgan State page, "
                "so please confirm it before acting on it."
            )
        return text
