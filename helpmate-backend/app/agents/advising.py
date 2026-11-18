import html as _html
import re
from datetime import datetime, timezone

from .base import BaseAgent
from ..knowledge_base import Entry

# Course pages fetched live (any course Banner knows), remembered while the server runs.
_LIVE_CACHE = {}


def _http_get(url: str) -> str:
    try:
        import requests
        r = requests.get(url, timeout=12, headers={"User-Agent": "Helpmate/1.0 (student project)"})
        r.raise_for_status()
        return r.text
    except ImportError:
        import urllib.request
        req = urllib.request.Request(url, headers={"User-Agent": "Helpmate/1.0 (student project)"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.read().decode("utf-8", errors="replace")


def _strip_html(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", _html.unescape(raw)).strip()

_COURSE_CODE = re.compile(r"\b[a-z]{4}\s?\d{3}\b", re.IGNORECASE)
_RETAKE_WORDS = ("retake", "retaking", "repeat", "failed", "failing", "fail ")
_SEQUENCE_WORDS = ("affect", "impact", "rest of my", "graduation date", "sequence",
                   "delay", "behind", "push back", "next semester", "timeline")
_PREREQ_WORDS = ("prerequisite", "prereq")
_REGISTER_WORDS = ("register", "registering", "enroll", "before", "without")
_GRAD_WORDS = ("graduate", "graduating", "graduation")
_LATE_WORDS = ("on time", "late", "delay", "missing", "behind", "short")
_BARE_NUMBER = re.compile(r"(?<![A-Za-z\d])(\d{3})(?!\d)")


def _course_codes(message: str):
    """(subject, number) pairs in the question. A bare '112' is read as COSC 112."""
    codes = []
    for raw in _COURSE_CODE.findall(message):
        squashed = re.sub(r"\s+", "", raw)
        codes.append((squashed[:4].upper(), squashed[4:]))
    if not codes:
        codes = [("COSC", num) for num in _BARE_NUMBER.findall(message)]
    return codes[:3]


_NEXT_WORDS = ("next", "after", "comes after", "come after", "what can i take",
               "unlock", "leads to", "finished", "completed", "passed", "done with")


class AdvisingAgent(BaseAgent):
    name = "advising"
    description = "Course planning, registration, prerequisites, and degree requirements."
    categories = ("advising",)
    role_prompt = (
        "You are the Advising Agent. Help with course selection, semester "
        "planning, registration steps, and degree requirements. Always remind "
        "students that their official advisor makes final decisions on their plan."
        " When a student asks what to take next, list specific courses. Use the curriculum "
        "sequence and degree requirement passages to name the courses that come next, in "
        "semester order, and include any course whose prerequisite is the one they finished. "
        "Show them as a suggested plan from the official sequence, with course codes and titles. "
        "When the full curriculum sequence is in the passages, lay it out semester by semester "
        "(Year 1 Fall, Year 1 Spring, and so on), mark where the course they finished falls, and "
        "list what remains after it. For each course you list, state its prerequisite from the "
        "course page passages when one is given, and only say the prerequisite is unknown if no "
        "page for that course is in the passages. Never say the sequence is incomplete if the passages contain it. "
        "You can discuss any Morgan State course. If a course page is in the passages, use it "
        "(title, credits, prerequisites with minimum grades). Write in a friendly, clear voice, "
        "use short headed sections and bullet lists, and never invent a course, prerequisite or grade. "
        "Do not refuse just because the student's record or the semester a course is offered "
        "is unavailable. End by telling them to confirm the plan with their advisor and Degree Works."
    )

    def _course_page_entries(self, message: str):
        """For each course code in the question, find the chunk of its official
        course page that holds the prerequisites (found by URL, not by ranking)."""
        found = []
        for subj, num in _course_codes(message):
            needle = f"subj_code_in={subj}&crse_numb_in={num}"
            matches = [e for e in self.kb.entries if needle in (e.url or "")]
            if not matches:
                live = self._live_course_entry(subj, num)
                if live:
                    found.append((live, 0.0))
                continue
            with_prereq = [e for e in matches if "rerequisite" in e.text]
            for e in (with_prereq or matches[:1]):
                found.append((e, 0.0))
        return found

    def _live_course_entry(self, subj: str, num: str):
        """For a course we never loaded, read its official Banner page right now.
        Uses the URL pattern of an already-loaded course page, so it works for any course."""
        key = (subj, num)
        if key in _LIVE_CACHE:
            return _LIVE_CACHE[key]
        entry = None
        template = next((e.url for e in self.kb.entries if "subj_code_in=" in (e.url or "")), None)
        if template:
            url = re.sub(r"subj_code_in=[A-Za-z]+", f"subj_code_in={subj}", template)
            url = re.sub(r"crse_numb_in=\d+", f"crse_numb_in={num}", url)
            try:
                text = _strip_html(_http_get(url))
                if f"{subj} {num}" in text.upper() and len(text) > 120:
                    entry = Entry(
                        id=f"live-{subj.lower()}-{num}",
                        title=f"{subj} {num} (course details, live lookup)",
                        category="advising",
                        text=text[:3000],
                        tags=[subj.lower(), num],
                        url=url,
                        verified=True,
                        fetched_at=datetime.now(timezone.utc).isoformat(),
                        page_title=f"{subj} {num} (course details)",
                    )
            except Exception:
                entry = None
        _LIVE_CACHE[key] = entry
        return entry

    def _dependent_courses(self, message: str):
        """Loaded courses whose prerequisites mention the course the student asked about."""
        found, seen = [], set()
        for subj, num in _course_codes(message):
            mention = re.compile(rf"{subj}\s?{num}", re.IGNORECASE)
            own = f"subj_code_in={subj}&crse_numb_in={num}"
            for e in self.kb.entries:
                text = e.text or ""
                if "rerequisite" not in text or own in (e.url or ""):
                    continue
                if mention.search(text) and (e.url, e.id) not in seen:
                    seen.add((e.url, e.id))
                    found.append((e, 0.0))
        return found[:8]

    def _sequence_entries(self):
        """Every chunk of the official CS Curriculum Sequence page, in page order."""
        parts = [e for e in self.kb.entries if "poid=6630" in (e.url or "")]

        def order(e):
            m = re.search(r"-(\d+)$", e.id or "")
            return int(m.group(1)) if m else 0

        return [(e, 0.0) for e in sorted(parts, key=order)]

    def _sequence_prereq_pages(self, seq, message, limit=20):
        """Prerequisite chunk of each course the curriculum sequence lists, so the
        answer can say what each recommended course requires."""
        asked = set(_course_codes(message))
        codes, seen = [], set()
        for entry, _ in seq:
            for raw in _COURSE_CODE.findall(entry.text or ""):
                squashed = re.sub(r"\s+", "", raw)
                code = (squashed[:4].upper(), squashed[4:])
                if code not in seen and code not in asked:
                    seen.add(code)
                    codes.append(code)
        found, live_used = [], 0
        for subj, num in codes:
            if len(found) >= limit:
                break
            needle = f"subj_code_in={subj}&crse_numb_in={num}"
            matches = [e for e in self.kb.entries if needle in (e.url or "")]
            if not matches and live_used < 6:
                live_used += 1
                live = self._live_course_entry(subj, num)
                if live:
                    found.append((live, 0.0))
                continue
            with_prereq = [e for e in matches if "rerequisite" in (e.text or "")]
            for e in (with_prereq or matches[:1])[:1]:
                found.append((e, 0.0))
        return found

    def _retrieve_base_plus_courses(self, message: str):
        base = self._retrieve_base(message)
        pages = self._course_page_entries(message)
        merged, seen = [], set()
        for entry, score in base[:1] + pages + base[1:]:
            key = (entry.url, entry.id)
            if key not in seen:
                seen.add(key)
                merged.append((entry, score))
        return merged[: max(self.top_k, 4)]

    def _retrieve(self, message: str):
        base = self._retrieve_base_plus_courses(message)
        low = message.lower()
        asks_next = (any(w in low for w in _NEXT_WORDS) or "should i take" in low
                     or "what classes" in low or "what courses" in low)
        if not asks_next:
            return base
        seq = self._sequence_entries()
        extra = seq + self._dependent_courses(message) + self._sequence_prereq_pages(seq, message)
        have = {(e.url, e.id) for e, _ in base}
        out = list(base)
        for e, s in extra:
            if (e.url, e.id) not in have:
                have.add((e.url, e.id))
                out.append((e, s))
        return out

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