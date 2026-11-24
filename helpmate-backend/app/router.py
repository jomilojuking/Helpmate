"""Question router: decides which agent should handle a student message.

Keyword/phrase scoring. It is deterministic, free, and easy to test. If
routing accuracy becomes a problem, replace `QuestionRouter.route` with an
LLM classifier that returns the same `RouteDecision`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List

from .knowledge_base import normalize_token, tokenize as _tokenize


def tokenize(text: str):
    # Keep every word: request words like "explain" are routing signals even
    # though they are useless for retrieval.
    return _tokenize(text, drop_stopwords=False)

# Order also breaks ties: a tie between learning and advising goes to learning
# (e.g. "explain recursion in COSC 112" is a concept question, not a planning one).
AGENT_ORDER = ("learning", "advising", "support")
DEFAULT_AGENT = "support"

KEYWORDS: Dict[str, List[str]] = {
    "advising": [
        "advisor", "advising", "course", "register", "registration", "prerequisite",
        "prereq", "semester", "degree", "credit", "curriculum", "gpa", "minor",
        "withdraw", "transcript", "graduation requirement", "elective", "enroll", "catalog",
        "what should i take", "degree plan", "change my major", "declare a major",
        "drop a class", "course load", "academic plan", "four year plan",
        "degreeworks", "elective", "senior project", "comprehensive exam",
        "first semester", "first year", "freshman year", "sophomore year",
        "second year", "third year", "fourth year", "junior year", "senior year",
        "class", "track", "quantum",
                "retake", "retaking", "repeat a course", "repeat the course", "repeat a class",
        "failed a course", "failed a class", "failed my", "failed the", "i failed",
        "fail a class", "fail a course", "failing a class", "failing a course",
        "graduate on time", "graduating on time", "delay graduation", "delayed graduation",
        "graduate late", "behind on credits", "missing credits", "not enough credits",
        "credits short", "required course", "course sequence", "course sequencing",
        "before the prerequisite", "without the prerequisite", "without prerequisites",
        "haven't taken the prerequisite", "prerequisite not met", "missing prerequisite",
    ],
    "learning": [
        "explain", "understand", "concept", "algorithm", "recursion", "recursive",
        "pointer", "loop", "array", "python", "java", "code", "coding", "debug",
        "error", "bug", "exception", "complexity", "compile", "function", "variable",
        "stack", "queue", "tree", "sorting", "homework", "binary", "object oriented",
        "big o", "data structure", "how does", "stack overflow", "study for",
    ],
    "support": [
        "scholarship", "financial", "aid", "tutoring", "tutor", "career", "internship",
        "resume", "club", "organization", "oiss", "cpt", "opt", "international",
        "visa", "housing", "tuition", "campus", "counseling", "library", "job",
        "research", "mentor", "interview", "networking", "fafsa", "grad school",
        "graduate school", "where can i find", "career center", "student org",
        "graduate program", "graduate programs", "graduate degree", "graduate studies",
        "masters", "master's degree", "masters degree", "phd", "doctorate", "doctoral",
        "clubs", "sacs", "wics", "cyberx", "nsbe", "join a club", "student organization",
        "women in computer science", "cybersecurity club", "bears den",
        "work permit", "work authorization",
        "who can tutor", "tutor me", "need a tutor", "find a tutor", "get a tutor",
        "tutoring center", "tutoring for", "tutoring in", "peer bears", "writing center",
        "academic enrichment", "study help", "extra help",
        "international student", "international students", "student visa", "f-1", "f1 visa",
        "stem opt", "apply for opt", "applying for opt", "about opt", "opt application",
        "curricular practical training", "optional practical training", "i-20", "travel signature",
    ],
}


def _prepare(terms: List[str]):
    singles, phrases = set(), []
    for t in terms:
        if " " in t:
            phrases.append(t)
        else:
            singles.add(normalize_token(t))
    return singles, phrases


_PREPARED = {agent: _prepare(terms) for agent, terms in KEYWORDS.items()}

# Course codes such as "COSC 220" or "math241" signal a question about a specific course.
COURSE_CODE = re.compile(r"\b(?:cosc|math|engl|univ|clco|eegr|mgbu|inss)\s?\d{3}\b")


# A student asking for tutoring or class help belongs with the Support agent, even when
# the message names a course ("who can tutor me in COSC 220").
TUTORING = re.compile(r"\b(tutor\w*|office hours|struggling (?:in|with)|need help (?:in|with) (?:my )?class)\b")


@dataclass
class RouteDecision:
    agent: str
    confidence: float
    scores: Dict[str, float] = field(default_factory=dict)

    @property
    def total(self) -> float:
        return sum(self.scores.values())


class QuestionRouter:
    PHRASE_WEIGHT = 2.0
    CODE_WEIGHT = 1.5

    def route(self, message: str) -> RouteDecision:
        lowered = message.lower()
        tokens = set(tokenize(message))
        scores: Dict[str, float] = {}
        for agent in AGENT_ORDER:
            singles, phrases = _PREPARED[agent]
            score = float(len(singles & tokens))
            score += self.PHRASE_WEIGHT * sum(1 for p in phrases if p in lowered)
            if agent == "advising":
                score += self.CODE_WEIGHT * len(COURSE_CODE.findall(lowered))
            if agent == "support" and TUTORING.search(lowered):
                score += 3.0
            scores[agent] = score

        total = sum(scores.values())
        if total == 0:
            return RouteDecision(DEFAULT_AGENT, 0.0, scores)

        best = max(AGENT_ORDER, key=lambda a: (scores[a], -AGENT_ORDER.index(a)))
        return RouteDecision(best, round(scores[best] / total, 2), scores)
