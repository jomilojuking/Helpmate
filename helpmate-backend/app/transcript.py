"""Unofficial transcript -> what the student still needs for the CS degree.

Everything happens in memory. The uploaded file is never written to disk and
the raw text is not logged. The comparison itself is plain code (no AI), so it
is repeatable; the AI only writes the friendly summary from the results.
"""
from __future__ import annotations

import io
import json
import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REQ_PATH = Path(__file__).parent / "data" / "cs_requirements.json"

# Letter grades, best to worst. A "C" is the usual minimum for major courses.
LETTER_RANK = {"A+": 13, "A": 12, "A-": 11, "B+": 10, "B": 9, "B-": 8,
               "C+": 7, "C": 6, "C-": 5, "D+": 4, "D": 3, "D-": 2, "F": 0, "WF": 0}
PASS_SPECIAL = {"TR", "P", "S", "CR"}          # transfer / pass: counts as meeting a "C"
SPECIAL_RANK = 6.5

_GRADE = r"(?:A\+|A-|B\+|B-|C\+|C-|D\+|D-|WF|[ABCDF]|W|IP|TR|P|S|I|AU|NG|NP|U|CR)"
_NOCODE = r"(?:(?!\b[A-Z]{4}\s+\d{3}\b).)"          # text that does not run into the next course code
_ROW = re.compile(
    r"\b(?P<subj>[A-Z]{4})\s+(?P<num>\d{3})\b\s+(?:(?:UG|GR|US|UN)\s+)?"
    r"(?:(?P<title>" + _NOCODE + r"{1,90}?)\s+)?(?P<grade>" + _GRADE + r")\s+(?P<cred>\d{1,2}\.\d{2,3})\b")
_ROW_NO_GRADE = re.compile(
    r"\b(?P<subj>[A-Z]{4})\s+(?P<num>\d{3})\b\s+(?:(?:UG|GR|US|UN)\s+)?"
    r"(?:(?P<title>" + _NOCODE + r"{1,90}?)\s+)?(?P<cred>\d{1,2}\.\d{2,3})\b")
_TERM = re.compile(r"\b(Fall|Spring|Summer|Winter)\s+(20\d\d)\b", re.IGNORECASE)
_IN_PROGRESS_MARK = re.compile(r"in\s+progress|currently\s+enrolled|registered\s+courses", re.IGNORECASE)


# --------------------------------------------------------------------- reading

def read_upload(data: bytes) -> str:
    """Text out of an uploaded PDF or text file."""
    if data[:4] == b"%PDF":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
        if len(text.strip()) < 40:
            raise ValueError("This PDF has no readable text (it may be a scan or picture). "
                             "Download the text version of your unofficial transcript, or paste the text.")
        return text
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def parse_courses(text: str) -> List[dict]:
    """Course attempts found in the text: code, title, credits, grade, term."""
    flat = re.sub(r"\s+", " ", text)
    terms = [(m.start(), f"{m.group(1).title()} {m.group(2)}") for m in _TERM.finditer(flat)]
    marker = _IN_PROGRESS_MARK.search(flat)
    marker_pos = marker.start() if marker else None

    def term_at(pos: int) -> str:
        current = ""
        for p, t in terms:
            if p <= pos:
                current = t
            else:
                break
        return current

    found, seen = [], set()

    def add(m, grade: str):
        code = f"{m.group('subj')} {m.group('num')}"
        title = (m.group("title") or "").strip(" -|")
        item = {"code": code, "title": title, "credits": float(m.group("cred")),
                "grade": grade, "term": term_at(m.start())}
        key = (code, item["term"], grade, item["credits"])
        if key not in seen:
            seen.add(key)
            found.append(item)

    spans = []
    for m in _ROW.finditer(flat):
        add(m, m.group("grade"))
        spans.append((m.start(), m.end()))
    if marker_pos is not None:
        for m in _ROW_NO_GRADE.finditer(flat, marker_pos):
            if not any(s <= m.start() < e for s, e in spans):
                add(m, "IP")
    return found


def parse_courses_with_llm(text: str, llm) -> List[dict]:
    """Fallback for transcript layouts the pattern reader cannot handle."""
    system = ("You extract course records from a university transcript. Reply with ONLY a JSON array. "
              "Each item: {\"code\": \"COSC 220\", \"title\": \"...\", \"credits\": 4.0, "
              "\"grade\": \"B+\", \"term\": \"Fall 2024\"}. Use grade \"IP\" for courses in progress. "
              "Skip the student's name, ID and anything that is not a course.")
    reply = llm.generate(system, text[:14000])
    if not reply:
        return []
    start, end = reply.find("["), reply.rfind("]")
    try:
        rows = json.loads(reply[start:end + 1])
    except ValueError:
        return []
    out = []
    for r in rows if isinstance(rows, list) else []:
        m = re.match(r"^([A-Za-z]{4})\s?(\d{3})$", str(r.get("code", "")).strip())
        if not m:
            continue
        try:
            credits = float(r.get("credits") or 0)
        except (TypeError, ValueError):
            credits = 0.0
        out.append({"code": f"{m.group(1).upper()} {m.group(2)}", "title": str(r.get("title", ""))[:90],
                    "credits": credits, "grade": str(r.get("grade", "")).upper().strip() or "IP",
                    "term": str(r.get("term", ""))})
    return out


# ----------------------------------------------------------------------- grades

def _term_key(term: str):
    m = re.match(r"(Winter|Spring|Summer|Fall)\s+(\d{4})", term or "", re.I)
    if not m:
        return (9999, 0)
    return (int(m.group(2)), {"winter": 0, "spring": 1, "summer": 2, "fall": 3}[m.group(1).lower()])


def _score(grade: str) -> float:
    g = grade.upper()
    if g in LETTER_RANK:
        return LETTER_RANK[g]
    if g in PASS_SPECIAL:
        return SPECIAL_RANK
    return -1.0


def course_status(attempts: List[dict]) -> Tuple[str, dict]:
    """One status per course, using the best attempt (repeats are common)."""
    best = max(attempts, key=lambda a: _score(a["grade"]))
    top = _score(best["grade"])
    grades = {a["grade"].upper() for a in attempts}
    if top >= LETTER_RANK["C"]:
        return "complete", best
    if "IP" in grades:
        return "in_progress", next(a for a in attempts if a["grade"].upper() == "IP")
    if top >= LETTER_RANK["D-"] or top == LETTER_RANK["C-"]:
        return "below_c", best
    if "I" in grades:
        return "incomplete", next(a for a in attempts if a["grade"].upper() == "I")
    if grades & {"F", "WF"}:
        return "failed", next(a for a in attempts if a["grade"].upper() in ("F", "WF"))
    return "withdrawn", attempts[-1]


def _meets(student: Dict[str, Tuple[str, dict]], code: str, min_grade: str) -> bool:
    if code not in student:
        return False
    status, best = student[code]
    g = best["grade"].upper()
    if min_grade.upper() == "TR":
        return g == "TR"
    need = LETTER_RANK.get(min_grade.upper(), LETTER_RANK["C"])
    return _score(g) >= need


# ---------------------------------------------------------- official course data

class CourseCatalog:
    """Prerequisites and offering terms, read from the official course pages already loaded."""

    def __init__(self, entries):
        self._text: Dict[str, str] = {}
        for e in entries:
            m = re.search(r"subj_code_in=([A-Za-z]+)&crse_numb_in=(\d+)", getattr(e, "url", "") or "")
            if m:
                code = f"{m.group(1).upper()} {m.group(2)}"
                self._text[code] = (self._text.get(code, "") + " " + (e.text or "")).strip()

    def has(self, code: str) -> bool:
        return code in self._text

    def info(self, code: str) -> dict:
        text = self._text.get(code, "")
        offered = re.search(r"Offered\s*\(([^)]*)\)", text)
        human = re.search(r"Prerequisite\(s\)\s*(.*?)\s*(?:Offered\b|\d\.\d{3}\s+Credit)", text, re.S)
        structured = re.search(r"Prerequisites:\s*(.*?)(?:Return to Previous|$)", text, re.S)
        alternatives: List[List[Tuple[str, str]]] = []
        if structured:
            for alt in re.split(r"\s+or\s+", structured.group(1)):
                reqs = [(f"{a} {b}", g) for a, b, g in
                        re.findall(r"\b([A-Z]{4})\s+(\d{3})\s+Minimum Grade of\s+([A-Z]{1,2}[+-]?)\b", alt)]
                if reqs:
                    alternatives.append(reqs)
        human_text = human.group(1).strip() if human else ""
        if not alternatives and human_text:
            codes = re.findall(r"\b([A-Z]{4})\s+(\d{3})\b", human_text)
            if codes:
                grade = "C" if re.search(r"grade", human_text, re.I) else "D-"
                reqs = [(f"{a} {b}", grade) for a, b in codes]
                if re.search(r"\bor\b", re.sub(r"or\s+departmental permission", "", human_text, flags=re.I)):
                    alternatives = [[r] for r in reqs]
                else:
                    alternatives = [reqs]
        return {"alternatives": alternatives, "text": human_text,
                "offered": offered.group(1).title() if offered else "",
                "permission": bool(re.search(r"permission|standing", human_text, re.I))}


def prereq_check(info: dict, student) -> Tuple[bool, List[str]]:
    """(ready, missing course codes) using the closest alternative."""
    if not info["alternatives"]:
        return True, []
    best_missing: Optional[List[str]] = None
    for alt in info["alternatives"]:
        missing = [f"{code} (grade {g} or higher)" for code, g in alt if not _meets(student, code, g)]
        if not missing:
            return True, []
        if best_missing is None or len(missing) < len(best_missing):
            best_missing = missing
    return False, best_missing or []


# -------------------------------------------------------------------- the analysis

def load_requirements() -> dict:
    return json.loads(REQ_PATH.read_text(encoding="utf-8"))


def analyze(attempts: List[dict], catalog: CourseCatalog, req: Optional[dict] = None) -> dict:
    req = req or load_requirements()
    by_code: Dict[str, List[dict]] = {}
    for a in attempts:
        by_code.setdefault(a["code"], []).append(a)
    student = {code: course_status(rows) for code, rows in by_code.items()}

    required_codes = {c["code"] for s in req["semesters"] for c in s["courses"]}
    starred = set(req.get("starred", []))
    semesters_out, remaining, retake, below_c, in_progress, complete = [], [], [], [], [], []

    for sem in req["semesters"]:
        rows = []
        for c in sem["courses"]:
            code = c["code"]
            status, best = student.get(code, ("not_taken", {}))
            row = {"code": code, "title": c["title"], "credits": c["credits"],
                   "status": status, "grade": best.get("grade", ""), "starred": code in starred}
            rows.append(row)
            if status == "complete":
                complete.append(row)
            elif status == "in_progress":
                in_progress.append(row)
            else:
                info = catalog.info(code) if catalog.has(code) else {"alternatives": [], "text": "", "offered": "", "permission": False}
                ready, missing = prereq_check(info, student)
                row.update({"semester": sem["label"], "ready": ready, "missing": missing,
                            "prereq_text": info["text"], "offered": info["offered"],
                            "permission": info["permission"],
                            "needs_permission": bool(info["permission"] and not info["alternatives"]),
                            "term_note": bool(re.search(r"\b(?:for|in)\s+(?:Fall|Spring|Summer)\s+20\d\d", info["text"]))})
                remaining.append(row)
                if status in ("failed", "withdrawn", "incomplete"):
                    retake.append(row)
                if status == "below_c":
                    below_c.append(row)
        semesters_out.append({"label": sem["label"], "courses": rows, "other": sem["other"]})

    # Which remaining courses are held up by a course that is not finished?
    for r in retake + below_c:
        r["blocks"] = [o["code"] for o in remaining
                       if o is not r and any(r["code"] in m for m in o["missing"])]

    # Electives: A, B, C fill from their own lists; Group D also takes leftover upper-level COSC courses.
    electives, used = {}, set()
    passed = {c for c, (s, _) in student.items() if s in ("complete", "below_c") and c not in required_codes}
    for g in ("A", "B", "C"):
        grp = req["elective_groups"][g]
        done = [c for c in grp["options"] if c in passed][: grp["need"]]
        used.update(done)
        electives[g] = {"need": grp["need"], "done": done, "options": grp["options"]}
    grp = req["elective_groups"]["D"]
    leftover = [c for c in sorted(passed) if c not in used and
                (c in grp["options"] or re.match(r"COSC [34]\d\d$", c))]
    done_d = leftover[: grp["need"]]
    electives["D"] = {"need": grp["need"], "done": done_d, "options": grp["options"], "also": grp["also"]}
    used.update(done_d)
    other_courses = sorted(c for c in passed if c not in used)

    earned = sum(best.get("credits", 0) for s, best in student.values() if s in ("complete", "below_c"))
    needed = req["total_credits"]
    left = max(0.0, needed - earned)
    return {
        "program": req["program"], "catalog": req["catalog"],
        "source": {"title": req["source_title"], "url": req["source_url"]},
        "credits": {"earned": earned, "needed": needed, "left": left,
                    "semesters_left_estimate": math.ceil(left / 15) if left else 0},
        "courses_read": len(attempts),
        "complete": complete, "in_progress": in_progress,
        "retake": retake, "below_c": below_c,
        "remaining": remaining,
        "ready_next": [r for r in remaining if r["ready"] and not r["needs_permission"]
                       and r not in retake and r not in below_c][:6],
        "electives": electives, "other_courses": other_courses,
        "semesters": semesters_out,
        "attempts": sorted(attempts, key=lambda a: (_term_key(a["term"]), a["code"])),
    }


# ----------------------------------------------------------------------- writing

def plain_summary(a: dict) -> str:
    """The summary used when no AI key is set (and the facts the AI is given)."""
    lines = []
    c = a["credits"]
    lines.append(f"You have about {c['earned']:.0f} of {c['needed']} credits. At 15 credits a semester "
                 f"that is roughly {c['semesters_left_estimate']} more semesters.")
    if a["retake"]:
        names = ", ".join(f"{r['code']} (grade {r['grade'] or 'none'})" for r in a["retake"])
        lines.append(f"Needs a retake or a first attempt: {names}.")
        for r in a["retake"]:
            if r.get("blocks"):
                lines.append(f"{r['code']} holds up: {', '.join(r['blocks'])}.")
    if a["below_c"]:
        lines.append("Below a C (may need repeating for the major): "
                     + ", ".join(f"{r['code']} ({r['grade']})" for r in a["below_c"]) + ".")
    if a["ready_next"]:
        lines.append("Looks ready to take next: " + ", ".join(r["code"] for r in a["ready_next"]) + ".")
    lines.append("Confirm all of this with your academic advisor and Degree Works before you register.")
    return "\n".join(lines)


def ai_prompt(a: dict) -> str:
    """Only course facts go to the AI: no name, ID or other personal details."""
    def short(rows, extra=""):
        return [{k: r[k] for k in ("code", "grade", "semester", "ready", "missing", "offered", "blocks",
                                   "prereq_text", "needs_permission", "term_note") if k in r} for r in rows]
    facts = {"credits": a["credits"], "complete": [r["code"] for r in a["complete"]],
             "in_progress": [r["code"] for r in a["in_progress"]],
             "retake": short(a["retake"]), "below_c": short(a["below_c"]),
             "remaining_required": short(a["remaining"]),
             "electives": {g: {"need": e["need"], "done": e["done"]} for g, e in a["electives"].items()}}
    return json.dumps(facts, indent=1)[:9000]


NARRATIVE_SYSTEM = (
    "You are Helpmate, helping a Morgan State computer science student read their transcript results. "
    "Use ONLY the JSON facts given. Write plain text (no markdown symbols, no # or asterisks); list items "
    "on their own line starting with a hyphen. Be direct and brief, under 170 words: (1) the single most "
    "important thing, (2) if any course was failed or is below a C, say it must be retaken and which later "
    "courses it holds up, (3) suggest up to 5 courses to take next from those marked ready, in order, "
    "(4) mention any course whose prerequisite is not met and what is missing. Never invent courses, "
    "grades or policies. Last line: tell them to confirm with their academic advisor and Degree Works."
)
