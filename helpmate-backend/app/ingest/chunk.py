from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List


@dataclass
class Section:
    heading: str
    text: str  # lines joined with "\n"


def _words(text: str) -> int:
    return len(text.split())


def _split_long(line: str, max_words: int) -> List[str]:
    if _words(line) <= max_words:
        return [line]
    pieces: List[str] = []
    cur: List[str] = []
    n = 0
    for sentence in re.split(r"(?<=[.!?])\s+", line):
        w = _words(sentence)
        if w > max_words:  # no punctuation to split on: hard split by words
            if cur:
                pieces.append(" ".join(cur))
                cur, n = [], 0
            words = sentence.split()
            pieces += [" ".join(words[i : i + max_words]) for i in range(0, len(words), max_words)]
            continue
        if cur and n + w > max_words:
            pieces.append(" ".join(cur))
            cur, n = [], 0
        cur.append(sentence)
        n += w
    if cur:
        pieces.append(" ".join(cur))
    return pieces


def chunk_lines(lines: List[str], max_words: int = 150) -> List[str]:
    """Group lines into chunks of at most ~max_words words. Short chunks retrieve
    better than whole pages, and each stays about one topic."""
    chunks: List[str] = []
    cur: List[str] = []
    n = 0
    for line in lines:
        for piece in _split_long(line, max_words):
            w = _words(piece)
            if cur and n + w > max_words:
                chunks.append("\n".join(cur))
                cur, n = [], 0
            cur.append(piece)
            n += w
    if cur:
        chunks.append("\n".join(cur))
    return chunks


def _flat(s: Section) -> str:
    return f"{s.heading}: {s.text}" if s.heading else s.text


def merge_small(sections: List[Section], min_words: int = 40) -> List[Section]:
    """Fold tiny sections (e.g. a heading with one line) into the next one so they
    don't become near-empty entries."""
    merged: List[Section] = []
    pending: List[Section] = []
    for s in sections:
        if _words(s.text) < min_words:
            pending.append(s)
            continue
        if pending:
            s = Section(s.heading, "\n".join(_flat(p) for p in pending) + "\n" + s.text)
            pending = []
        merged.append(s)
    if pending:
        tail = "\n".join(_flat(p) for p in pending)
        if merged:
            merged[-1] = Section(merged[-1].heading, merged[-1].text + "\n" + tail)
        else:
            merged.append(Section(pending[0].heading, tail))
    return merged
