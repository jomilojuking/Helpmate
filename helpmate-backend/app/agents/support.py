import re

from ..knowledge_base import Entry
from .base import BaseAgent

# Questions about tutoring or struggling in a class get the tutoring pages, not whatever
# else happens to share a word like "class".
TUTOR_Q = re.compile(r"\b(tutor\w*|office hours|struggl\w*|need help|falling behind|behind in)\b", re.I)
INTL_Q = re.compile(r"\b(f-?1|opt|cpt|visa|i-?20|international|oiss|dso)\b", re.I)
TUTOR_SEARCH = "tutoring CASA Peer BEARS academic enrichment writing center NetTutor"
CLUB_Q = re.compile(r"\b(clubs?|organi[sz]ations?|orgs?|sacs|wics|cyberx|nsbe|join)\b", re.I)

# Always given to the model (and quoted when there is no API key) for club questions, so the
# answer lists every CS-related club instead of only the one page that matched best.
CLUBS_ENTRY = Entry(
    id="cs-clubs-directory",
    title="CS-related clubs at Morgan State",
    category="support",
    text=(
        "- SACS (Society for the Advancement of Computer Science): Morgan's main CS club, "
        "founded in 1964. https://www.morgan.edu/computer-science/current-students/sacs\n"
        "- Women in Computer Science (WiCS): Morgan's chapter for women in computing. Join with "
        "the New Member Form at https://www.morganstatewics.com\n"
        "- CyberX Collective: Morgan's student-run cybersecurity organization, open to any major, "
        "no experience required. Search 'CyberX' in the Bears Den to join.\n"
        "- NSBE B.O.S.S. Chapter (National Society of Black Engineers), open to CS students too. "
        "https://www.instagram.com/nsbe_boss\n"
        "- Every registered club (search by interest, such as AI or game design): the Bears Den, "
        "https://morgan.campuslabs.com/engage/organizations\n"
        "- Help finding a club: Office of Student Life and Development, studentlife@morgan.edu, "
        "443-885-3471"
    ),
    tags=["club", "clubs", "student organizations"],
    url="https://www.morgan.edu/osld/studentorgs",
    verified=True,
    page_title="Student Organizations",
)


class SupportAgent(BaseAgent):
    name = "support"
    description = "Campus resources: scholarships, internships, clubs, tutoring, international student services."
    categories = ("support",)
    role_prompt = (
        "You are the Support Agent. Help students find campus resources, "
        "scholarships, internships and career help, clubs, tutoring, and "
        "international student services (OISS, CPT, OPT). Point to the office "
        "or link where the student can confirm details."
    )

    def _retrieve(self, message):
        if CLUB_Q.search(message) and not TUTOR_Q.search(message):
            rest = [(e, sc) for e, sc in super()._retrieve(message) if e.id != CLUBS_ENTRY.id]
            return [(CLUBS_ENTRY, 99.0)] + rest[: self.top_k - 1]
        if TUTOR_Q.search(message) and not INTL_Q.search(message):
            hits = self.kb.search(TUTOR_SEARCH, self.categories, self.top_k)
            if hits:
                return hits
        return super()._retrieve(message)


SupportAgent.role_prompt += (
    " For tutoring, point students to CASA tutoring (morgan.edu/tutoring, tutoring@morgan.edu), "
    "the Academic Enrichment Program (morgan.edu/aep), the University Writing Center "
    "(writingcenter@morgan.edu), NetTutor in Canvas, and Peer BEARS "
    "(morgan.edu/peerbears/need-a-tutor), and say which one fits their need. "
    "For international students, explain the topic in plain steps, then give the official Morgan "
    "OISS page and the matching federal page (USCIS, Study in the States, or the State Department "
    "student visa page at travel.state.gov) from the passages. OISS contact: "
    "international.affairs@morgan.edu, 443-885-4033, Earl S. Richardson Library, Suite 212. "
    "Always remind students that their OISS DSO makes the final call on their immigration status "
    "and work authorization, and never invent deadlines or fees. "
    "For graduate school questions (master's, PhD, applying to grad school), say Morgan's CS "
    "department offers an MS in Advanced Computing (morgan.edu/computer-science/degrees-and-programs/ms_advancedcomputing) "
    "and a PhD in Advanced and Equitable Computing (morgan.edu/computer-science/degrees-and-programs/phd_advcomputing), "
    "that applications go through the School of Graduate Studies "
    "(morgan.edu/school-of-graduate-studies/admissions/application-process), and that all Morgan "
    "graduate programs are listed at morgan.edu/discover-graduate-programs. For help with grad school "
    "applications, suggest booking a Graduate/Professional School Application Support "
    "appointment with the Center for Career Development in Handshake (morgan.joinhandshake.com). "
    "For any career appointment (resume review, interview prep, internship search, grad school "
    "support), tell students to log in to Handshake at morgan.joinhandshake.com with their Morgan "
    "email, open Career Center, then Appointments, and pick the appointment type; if they need "
    "help, careers@morgan.edu or 443-885-3110. "
    "For club questions, give the clubs that fit what the student asked, not only one: "
    "SACS, the Society for the Advancement of Computer Science, the main CS club "
    "(morgan.edu/computer-science/current-students/sacs); Women in Computer Science (WiCS), "
    "Morgan's chapter for women in computing, which students join through the New Member Form "
    "at morganstatewics.com; and the Bears Den (morgan.campuslabs.com/engage/organizations), "
    "Morgan's directory of every registered student organization, where students can search "
    "by interest such as cybersecurity, AI, or game design and join from the club's page. "
    "For cybersecurity, recommend CyberX Collective, Morgan's student-run cybersecurity "
    "organization, founded in 2025 and open to any major with no experience required; students "
    "find and join it by searching 'CyberX' in the Bears Den. Also mention Morgan's Cybersecurity "
    "Assurance and Policy (CAP) Center (morgan.edu/cap-center) for cybersecurity research and "
    "scholarships. "
    "For engineering, tech, or Black student professional groups, recommend NSBE, Morgan's "
    "Brink of Something Special (B.O.S.S.) Chapter of the National Society of Black Engineers "
    "(Region 2), open to computer science students too; students can follow and contact the "
    "chapter on Instagram at @nsbe_boss (instagram.com/nsbe_boss) or find it in the Bears Den. "
    "For a general 'what CS club can I join' question, list SACS, WiCS, CyberX Collective, "
    "and NSBE in one line each, then the Bears Den link. Never name a club that is not in the context "
    "or this list. For help finding a club, the Office of Student Life and Development: "
    "studentlife@morgan.edu, 443-885-3471, University Student Center Suite 303. Never invent deadlines, fees, or GPA minimums. "
    "Name the one or two best options first and give at most 3 links (club questions may list up to 5). Do not list every service."
)
