import re

from .base import BaseAgent

_COURSE_CODE = re.compile(r"\b[a-z]{4}\s?\d{3}\b", re.IGNORECASE)
_RETAKE_WORDS = ("retake", "retaking", "repeat", "failed", "failing", "fail ")
_SEQUENCE_WORDS = ("affect", "impact", "rest of my", "graduation date", "sequence",
                   "delay", "behind", "push back", "next semester", "timeline")
_PREREQ_WORDS = ("prerequisite", "prereq")
_REGISTER_WORDS = ("register", "registering", "enroll", "before", "without")
_GRAD_WORDS = ("graduate", "graduating", "graduation")
_LATE_WORDS = ("on time", "late", "delay", "missing", "behind", "short")


class AdvisingAgent(BaseAgent):
    name = "advising"
    description = "Course planning, registration, prerequisites, and degree requirements."
    categories = ("advising",)
    role_prompt = (
        "You are the Advising Agent. Help with course selection, semester "
        "planning, registration steps, and degree requirements. Always remind "
        "students that their official advisor makes final decisions on their plan."
    )

    def _course_page_entries(self, message: str):
        """For each course code in the question, find the chunk of its official
        course page that holds the prerequisites (found by URL, not by ranking)."""
        found = []
        for raw in _COURSE_CODE.findall(message)[:3]:
            squashed = re.sub(r"\s+", "", raw)
            subj, num = squashed[:4].upper(), squashed[4:]
            needle = f"subj_code_in={subj}&crse_numb_in={num}"
            matches = [e for e in self.kb.entries if needle in (e.url or "")]
            with_prereq = [e for e in matches if "rerequisite" in e.text]
            for e in (with_prereq or matches[:1]):
                found.append((e, 0.0))
        return found

    def _retrieve(self, message: str):
        base = self._retrieve_base(message)
        pages = self._course_page_entries(message)
        if not pages:
            return base
        merged, seen = [], set()
        for entry, score in base[:1] + pages + base[1:]:
            if (entry.url, entry.id) not in seen:
                seen.add((entry.url, entry.id))
                merged.append((entry, score))
        return merged[: max(self.top_k, 4)]

    def _retrieve_base(self, message: str):
        lowered = message.lower()
        if any(w in lowered for w in _RETAKE_WORDS) and any(w in lowered for w in _SEQUENCE_WORDS):
            # A failed-course question about the plan needs the repeat rule AND
            # the curriculum sequence, so search for each and merge.
            stripped = _COURSE_CODE.sub(" ", message).strip() or message
            repeat_hits = self.kb.search(f"{stripped} repeating courses for credit", self.categories, 2)
            seq_hits = self.kb.search(f"{message} sequence", self.categories, max(self.top_k - 2, 1))
            merged, seen = [], set()
            for entry, score in repeat_hits + seq_hits:
                if (entry.url, entry.id) not in seen:
                    seen.add((entry.url, entry.id))
                    merged.append((entry, score))
            return merged[: self.top_k]
        return super()._retrieve(message)

    def _search_query(self, message: str) -> str:
        lowered = message.lower()
        if any(w in lowered for w in _RETAKE_WORDS):
            # "I failed COSC 220" would otherwise match the degree course lists
            # instead of the repeat-course policy.
            stripped = _COURSE_CODE.sub(" ", message).strip() or message
            return f"{stripped} repeating courses for credit"
        if any(w in lowered for w in _PREREQ_WORDS) and any(w in lowered for w in _REGISTER_WORDS):
            return f"{message} unless met prerequisites"
        if any(w in lowered for w in _GRAD_WORDS) and any(w in lowered for w in _LATE_WORDS):
            return f"{message} minimum requirements graduation clearance credits GPA"
        return message