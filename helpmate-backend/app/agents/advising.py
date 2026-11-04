import re

from .base import BaseAgent

_COURSE_CODE = re.compile(r"\b[a-z]{4}\s?\d{3}\b", re.IGNORECASE)
_RETAKE_WORDS = ("retake", "retaking", "repeat", "failed", "failing", "fail ")
_PREREQ_WORDS = ("prerequisite", "prereq")
_REGISTER_WORDS = ("register", "registering", "enroll", "before", "without")


class AdvisingAgent(BaseAgent):
    name = "advising"
    description = "Course planning, registration, prerequisites, and degree requirements."
    categories = ("advising",)
    role_prompt = (
        "You are the Advising Agent. Help with course selection, semester "
        "planning, registration steps, and degree requirements. Always remind "
        "students that their official advisor makes final decisions on their plan."
    )

    def _search_query(self, message: str) -> str:
        lowered = message.lower()
        if any(w in lowered for w in _RETAKE_WORDS):
            # "I failed COSC 220" would otherwise match the degree course lists
            # instead of the repeat-course policy.
            stripped = _COURSE_CODE.sub(" ", message).strip() or message
            return f"{stripped} repeating course"
        if any(w in lowered for w in _PREREQ_WORDS) and any(w in lowered for w in _REGISTER_WORDS):
            return f"{message} unless met prerequisites"
        return message