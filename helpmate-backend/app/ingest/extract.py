"""Turn fetched bytes (HTML or PDF) into titled sections of plain text."""
from __future__ import annotations

import copy
import io
import re
from typing import List, Optional, Tuple

from bs4 import BeautifulSoup
from pypdf import PdfReader

from .chunk import Section

MIN_WORDS = 30  # fewer words than this means we didn't get real page content


class ExtractError(ValueError):
    pass


BLOCK_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "tr", "dt", "dd", "pre", "blockquote", "caption"]
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
STRIP_TAGS = ["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "iframe", "svg", "button"]
NOISE = re.compile(r"^(skip to|back to top|print this page|share this|menu$|search$)", re.I)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _own_text(el) -> str:
    """Text of an element without text that belongs to nested blocks (those are
    visited separately, so nothing is duplicated)."""
    c = copy.copy(el)
    for d in c.find_all(BLOCK_TAGS):
        d.decompose()
    return _clean(c.get_text(" ", strip=True))


def _row_text(tr) -> str:
    cells = [_clean(c.get_text(" ", strip=True)) for c in tr.find_all(["th", "td"])]
    return " | ".join(c for c in cells if c)


def _word_count(sections: List[Section]) -> int:
    return sum(len(s.text.split()) for s in sections)


def extract_html(html: str, selector: Optional[str] = None) -> Tuple[str, List[Section]]:
    soup = BeautifulSoup(html, "html.parser")
    title = _clean(soup.title.get_text()) if soup.title else ""
    for t in soup(STRIP_TAGS):
        t.decompose()

    root = soup.select_one(selector) if selector else None
    for finder in (
        lambda: soup.find("main"),
        lambda: soup.find(attrs={"role": "main"}),
        lambda: soup.find("article"),
        lambda: soup.body,
    ):
        if root is not None:
            break
        root = finder()
    if root is None:
        root = soup

    sections: List[Section] = []
    heading = ""
    lines: List[str] = []

    def flush() -> None:
        if lines:
            sections.append(Section(heading, "\n".join(lines)))
            lines.clear()

    for el in root.find_all(BLOCK_TAGS):
        if el.name != "tr" and el.find_parent("tr"):
            continue  # already covered by its table row
        if el.name in HEADINGS:
            text = _clean(el.get_text(" ", strip=True))
            if text:
                flush()
                heading = text
            continue
        text = _row_text(el) if el.name == "tr" else _own_text(el)
        if len(text) < 2 or NOISE.match(text):
            continue
        if lines and lines[-1] == text:
            continue
        lines.append(text)
    flush()

    if _word_count(sections) < MIN_WORDS:  # page without p/li structure: use raw text
        raw = [_clean(x) for x in root.get_text("\n").split("\n")]
        raw = [x for x in raw if len(x) > 1 and not NOISE.match(x)]
        sections = [Section("", "\n".join(raw))] if raw else []

    if _word_count(sections) < MIN_WORDS:
        raise ExtractError("page has no readable text (it may need JavaScript or a login)")
    return title, sections


# ---- PDF ----------------------------------------------------------------

_PDF_NOISE = [
    re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4},?\s+\d"),        # browser print header (date, time)
    re.compile(r"^https?://\S+\s+\d+/\d+$"),                # browser print footer (url, page n/m)
    re.compile(r"^Course Name\b", re.I),                     # table header rows
]
_COURSE_LINE = re.compile(r"^(?:[A-Z]{3,4}\s?\d{3}|XXXX)\b")


def looks_like_heading(line: str) -> bool:
    """Generic heuristic for headings in PDFs that were printed from web pages."""
    if len(line) > 80 or line.endswith(".") or _COURSE_LINE.match(line) or re.match(r"^\d\s", line):
        return False
    body = re.sub(r"\(?\d+\s+credits?\)?:?\s*$", "", line, flags=re.I).strip(" :")
    if not body or re.search(r"\d", body) or body.upper() in {"OR", "AND", "NOTE", "NOTES"}:
        return False
    words = body.split()
    if len(words) > 9:
        return False
    caps = sum(1 for w in words if w[0].isupper())
    return caps / len(words) >= 0.5


def extract_pdf(data: bytes) -> Tuple[str, List[Section]]:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(p.extract_text() or "") for p in reader.pages]
    except Exception as e:  # corrupt or encrypted file
        raise ExtractError(f"could not read PDF ({e.__class__.__name__})") from e

    title = ""
    sections: List[Section] = []
    heading = ""
    lines: List[str] = []

    def flush() -> None:
        if lines:
            sections.append(Section(heading, "\n".join(lines)))
            lines.clear()

    for page in pages:
        for raw in page.splitlines():
            line = re.sub(r"(Student ID|Student Name|Adviser Name):_*", "", raw)
            line = _clean(line)
            if not line or any(p.match(line) for p in _PDF_NOISE):
                continue
            m = re.search(r"Program:\s*(.+)$", line)
            if m and not title:
                title = m.group(1).strip()
            if looks_like_heading(line):
                flush()
                heading = line
            else:
                lines.append(line)
    flush()

    if _word_count(sections) < MIN_WORDS:
        raise ExtractError("PDF has no readable text (it may be a scan)")
    return title, sections


def extract(content: bytes, content_type: str, url: str, selector: Optional[str] = None):
    is_pdf = (
        "pdf" in content_type.lower()
        or url.lower().split("?")[0].endswith(".pdf")
        or content[:5] == b"%PDF-"
    )
    if is_pdf:
        return extract_pdf(content)
    return extract_html(content.decode("utf-8", errors="replace"), selector)
