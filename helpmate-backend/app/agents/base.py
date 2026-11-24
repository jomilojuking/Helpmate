from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from ..knowledge_base import Entry, KnowledgeBase
from ..llm import LLMClient
from ..schemas import Source

SHARED_RULES = (
    "You are part of Helpmate, an assistant for Morgan State University computer "
    "science students, mostly freshmen and sophomores. Be direct and confident. "
    "Start with the answer to exactly what the student asked, in the first sentence. "
    "Keep it concise: usually under 120 words, at most 2 or 3 links, no repeated "
    "lists, and no extra background nobody asked for. Only give a long answer when the "
    "student asks for a full plan or sequence. "
    "For Morgan State facts (courses, prerequisites, policies, deadlines, contacts, "
    "links), use only the context provided and the resource list below, and never "
    "invent course numbers, deadlines, policies, or links. "
    "Never tell the student something is missing: never say 'I don't have', "
    "'I can't confirm', 'isn't in my materials', 'not in my information', or 'I'm not "
    "sure'. If the context lacks a detail, give what you do know and then the exact "
    "office, link, email, or phone number from the resource list where the student "
    "gets that detail, written as a direct next step (for example 'Book it in "
    "Handshake at morgan.joinhandshake.com under Career Center, Appointments'). "
    "Every answer about a Morgan State service must end with at least one link from "
    "the context or the resource list. "
    "Resource list (official Morgan State links): "
    "Career appointments, jobs, internships, career fairs: Center for Career "
    "Development, book appointments in Handshake (morgan.joinhandshake.com), "
    "appointment types at morgan.edu/center-for-career-development/about-us/appointments-offered, "
    "careers@morgan.edu, 443-885-3110, Tyler Hall Suite 307. "
    "Academic advising: CASA advising "
    "(morgan.edu/center-for-academic-success-and-achievement/academic-advising/for-students). "
    "Registration, add/drop, graduation requirements: Office of the Registrar "
    "(morgan.edu/office-of-the-registrar/records-and-registration-services/registration). "
    "CS department and degree programs: morgan.edu/computer-science. "
    "Scholarships and financial aid: morgan.edu/finaid/scholarships. "
    "Graduate school: School of Graduate Studies "
    "(morgan.edu/school-of-graduate-studies/admissions/application-process), "
    "gradapply@morgan.edu, 443-885-3185. "
    "International students: OISS, international.affairs@morgan.edu, 443-885-4033. "
    "Clubs and student organizations: SACS (morgan.edu/computer-science/current-students/sacs), "
    "Women in Computer Science (morganstatewics.com), CyberX Collective (cybersecurity, "
    "join through the Bears Den), NSBE B.O.S.S. Chapter (instagram.com/nsbe_boss), and every "
    "registered club in the "
    "Bears Den (morgan.campuslabs.com/engage/organizations); Office of Student Life and "
    "Development, studentlife@morgan.edu, 443-885-3471. "
    "For general "
    "computer science, study, career, and how-college-works questions, answer from "
    "your own knowledge clearly and helpfully. "
    "If a student needs tutoring or help in a class, never answer that you lack the "
    "information and never just send them to 'ask your instructor'. Always give both: "
    "go to the professor's office hours, and use Morgan State's tutoring: CASA tutoring "
    "(morgan.edu/tutoring, tutoring@morgan.edu), the Academic Enrichment Program "
    "(morgan.edu/aep), Peer BEARS (morgan.edu/peerbears/need-a-tutor), the University "
    "Writing Center (writingcenter@morgan.edu), and NetTutor in Canvas. Name the one or "
    "two that fit best. Never say 'I don't have', 'I can't confirm', or 'ask your "
    "instructor first' in place of an answer. "
    "You support students; you do not replace professors, advisors, or staff, so "
    "end plan and policy answers with a one-line reminder to confirm with their advisor. "
    "Write plain text only, because the chat window does not render Markdown: "
    "no asterisks, no # headings, no backticks. To list things, put each item on "
    "its own line starting with a hyphen."
)

TUTOR_TOPICS = re.compile(r"\b(tutor\w*|office hours|struggling (?:in|with))\b", re.I)

INTL_FLAG = "International student (F-1): yes"
INTL_TOPICS = re.compile(
    r"\b(work|job|jobs|intern|internship|summer|graduat\w*|credits?|full[- ]?time|drop|"
    r"withdraw\w*|retake|fail\w*|reduce|load|after|plan|next semester)\b", re.I)

NO_ANSWER = (
    "Here is where to get that answered at Morgan State:\n"
    "- Courses, degree plans, registration: CASA academic advising, "
    "https://www.morgan.edu/center-for-academic-success-and-achievement/academic-advising/for-students\n"
    "- Careers, internships, career appointments: Center for Career Development, book in "
    "Handshake at https://morgan.joinhandshake.com (careers@morgan.edu, 443-885-3110)\n"
    "- Graduate school: School of Graduate Studies, "
    "https://www.morgan.edu/school-of-graduate-studies/admissions/application-process\n"
    "- International students: OISS, international.affairs@morgan.edu, 443-885-4033"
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

    def respond(self, message: str, history: Sequence[Tuple[str, str]] = (), profile: Optional[str] = None) -> AgentReply:
        hits = self._retrieve(message)
        entries = [e for e, _ in hits]
        # An international student asking about plans, credits, work or graduation also
        # gets the F-1 passages, even if they never said they are international.
        if profile and INTL_FLAG in profile and INTL_TOPICS.search(message):
            seen = {e.id for e in entries}
            for e, _ in self.kb.search("F-1 international student CPT OPT employment DSO full-time", ("support",), 2):
                if e.id not in seen:
                    entries.append(e)
        # Tutoring questions always get the tutoring pages, whichever agent was picked.
        if TUTOR_TOPICS.search(message) and self.name != "support":
            seen = {e.id for e in entries}
            for e, _ in self.kb.search("tutoring CASA Peer BEARS academic enrichment", ("support",), 2):
                if e.id not in seen:
                    entries.append(e)
        if not entries and self.llm is None:
            return AgentReply(NO_ANSWER, [])

        if self.llm is not None:
            answer = self.llm.generate(self.system_prompt, self._build_prompt(message, history, entries, profile))
            if answer:
                return AgentReply(answer, self._sources(entries))
        if not entries:
            return AgentReply(NO_ANSWER, [])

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
    def _build_prompt(message: str, history: Sequence[Tuple[str, str]], entries: List[Entry],
                      profile: Optional[str] = None) -> str:
        context = "\n\n".join(f"[{e.title}]\n{e.text}" for e in entries) or "(no matching passages found)"
        convo = "\n".join(f"{role}: {text}" for role, text in history[-6:])
        who = ""
        if profile:
            who = (
                "Student profile (from their Helpmate account; use it silently to personalize "
                "the answer, never recite it back, and when the student is international mention "
                "the relevant F-1, CPT, OPT or DSO point if the question touches it):\n"
                f"{profile[:3000]}\n\n"
            )
        return (
            f"{who}Context:\n{context}\n\n"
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
