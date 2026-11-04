"""In-memory knowledge base with BM25 keyword retrieval.

Entries come from two places: the site cache written by `python -m app.ingest`
(pages pulled from morgan.edu) and a small curated file of general CS
explanations. Nothing about Morgan State is hard-coded. The `search` interface is
what the agents depend on, so retrieval can be swapped for embeddings later.
"""
from __future__ import annotations

import dataclasses
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .ingest.cache import load_cache

_TOKEN_RE = re.compile(r"[a-z0-9+#]+")
_APOSTROPHES = re.compile(r"['’]")
_STOPWORDS = frozenset(
    "a an and are as at be but by can do does for from how i if in is it me my "
    "of on or so that the their there this to was we what when where which who "
    "why will with would you your "
    # generic request words that say nothing about the topic
    "explain tell give show please need want know get about "
    # domain-wide words that appear in nearly every entry and add only noise
    "cs student morgan msu".split()
)


# Words students use that the pages phrase differently. Added to the query at search time.
SYNONYMS: Dict[str, List[str]] = {
    "class": ["course"],
    "freshman": ["first"],
    "sophomore": ["second"],
    "junior": ["third"],
    "senior": ["fourth"],
    "gpa": ["average", "cumulative"],
    "graduate": ["graduation"],
    "retake": ["repeat", "repeating", "repeated"],
    "retaking": ["repeat", "repeating", "repeated"],
    "failed": ["repeat", "repeating", "repeated"],
    "fail": ["repeat", "repeating", "repeated"],
    "failing": ["repeat", "repeating", "repeated"],
}


TITLE_BONUS = 1.5  # extra weight for query words found in an entry's title


def normalize_token(tok: str) -> str:
    """Very light stemming so 'courses'/'course' and 'classes'/'class' match."""
    tok = tok.lower()
    if len(tok) > 4 and tok.endswith("sses"):
        return tok[:-2]
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def tokenize(text: str, drop_stopwords: bool = True) -> List[str]:
    # A lone digit ("1", "2") means nothing by itself but appears in many pages
    # ("3 credits", "n - 1"), so it only produced false matches.
    # Drop apostrophes first so "what's" is one word, not "what" + a stray "s"
    # that would match every "list's" and "student's" on the site.
    text = _APOSTROPHES.sub("", text.lower())
    return [
        normalize_token(t)
        for t in _TOKEN_RE.findall(text)
        if not (drop_stopwords and (t in _STOPWORDS or (len(t) == 1 and t.isdigit())))
    ]


@dataclass
class Entry:
    id: str
    title: str
    category: str
    text: str
    tags: List[str] = field(default_factory=list)
    url: Optional[str] = None
    verified: bool = False            # True when pulled from an official morgan.edu page
    fetched_at: Optional[str] = None  # when the page was last read
    page_title: Optional[str] = None  # name of the whole page, used as the source link label


_FIELDS = {f.name for f in dataclasses.fields(Entry)}


def _to_entry(item: Dict) -> Entry:
    return Entry(**{k: v for k, v in item.items() if k in _FIELDS})


def load_entries(cache_path: Path, curated_path: Path) -> List[Entry]:
    entries: List[Entry] = []
    try:
        curated = json.loads(Path(curated_path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        curated = []
    entries += [_to_entry(item) for item in curated]
    for rec in load_cache(cache_path)["sources"].values():
        entries += [_to_entry(item) for item in rec.get("entries", [])]
    return entries


class _Index:
    K1 = 1.5
    B = 0.75

    def __init__(self, entries: Iterable[Entry]):
        self.entries: List[Entry] = list(entries)
        self.doc_tokens: List[List[str]] = []
        self.title_tokens: List[set] = []
        self.tf: List[Counter] = []
        df: Counter = Counter()
        for e in self.entries:
            # Title and tags are repeated so they weigh more than body text.
            title = " ".join([e.title] * 2)
            tags = " ".join([" ".join(e.tags)] * 2)
            tokens = tokenize(f"{title} {tags} {e.text}")
            self.title_tokens.append(set(tokenize(e.title)))
            self.doc_tokens.append(tokens)
            tf = Counter(tokens)
            self.tf.append(tf)
            df.update(tf.keys())
        n = max(len(self.entries), 1)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        lengths = [len(t) for t in self.doc_tokens]
        self.avgdl = (sum(lengths) / len(lengths)) if lengths else 1.0


class KnowledgeBase:
    def __init__(self, entries: Iterable[Entry] = (), loader: Optional[Callable[[], List[Entry]]] = None):
        self._loader = loader
        self._index = _Index(entries)

    @classmethod
    def from_files(cls, cache_path: Path, curated_path: Path) -> "KnowledgeBase":
        def loader() -> List[Entry]:
            return load_entries(cache_path, curated_path)

        return cls(loader(), loader)

    @property
    def entries(self) -> List[Entry]:
        return self._index.entries

    def reload(self) -> None:
        """Re-read the cache. The new index is built first and swapped in at once,
        so searches running during a refresh never see a half-built index."""
        if self._loader:
            self._index = _Index(self._loader())

    def search(
        self,
        query: str,
        categories: Optional[Sequence[str]] = None,
        top_k: int = 3,
    ) -> List[Tuple[Entry, float]]:
        idx = self._index
        q_tokens = set(tokenize(query))
        if not q_tokens:
            return []
        for t in list(q_tokens):
            q_tokens.update(SYNONYMS.get(t, ()))
        results: List[Tuple[Entry, float]] = []
        for i, entry in enumerate(idx.entries):
            if categories and entry.category not in categories:
                continue
            tf = idx.tf[i]
            dl = len(idx.doc_tokens[i])
            score = 0.0
            for t in q_tokens:
                f = tf.get(t, 0)
                if not f:
                    continue
                denom = f + _Index.K1 * (1 - _Index.B + _Index.B * dl / idx.avgdl)
                score += idx.idf.get(t, 0.0) * f * (_Index.K1 + 1) / denom
            # Words that appear in the title say what the entry is about.
            for t in q_tokens & idx.title_tokens[i]:
                score += TITLE_BONUS * idx.idf.get(t, 0.0)
            if score > 0:
                results.append((entry, score))
        results.sort(key=lambda r: r[1], reverse=True)
        return results[:top_k]
