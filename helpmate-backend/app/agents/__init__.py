from __future__ import annotations

from typing import Dict, Optional

from ..knowledge_base import KnowledgeBase
from ..llm import LLMClient
from .advising import AdvisingAgent
from .base import BaseAgent
from .learning import LearningAgent
from .support import SupportAgent


def build_agents(
    kb: KnowledgeBase, llm: Optional[LLMClient] = None, top_k: int = 3
) -> Dict[str, BaseAgent]:
    agents = (AdvisingAgent(kb, llm, top_k), SupportAgent(kb, llm, top_k), LearningAgent(kb, llm, top_k))
    return {a.name: a for a in agents}
