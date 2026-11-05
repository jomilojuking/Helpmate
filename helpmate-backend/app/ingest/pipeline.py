from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from ..config import Settings
from ..knowledge_base import Entry
from .cache import load_cache, save_cache
from .chunk import Section, chunk_lines, merge_small
from .extract import ExtractError, extract
from .fetch import FetchError, Fetcher
from .sources import Source, load_sources


@dataclass
class SourceResult:
    url: str
    status: str            # updated | unchanged | fallback | stale | failed
    entries: int
    error: Optional[str] = None


def slugify(url: str) -> str:
    p = urlparse(url)
    return re.sub(r"[^a-z0-9]+", "-", f"{p.netloc}{p.path}?{p.query}".lower()).strip("-")[:80]


def clean_title(title: str) -> str:
    return re.split(r"\s+[-|–—]\s+Morgan State", title)[0].strip()


def _url_words(url: str) -> List[str]:
    return [w for w in re.split(r"[-_/]+", urlparse(url).path.lower()) if len(w) > 2 and not w.isdigit()]


def build_entries(src: Source, title: str, sections: List[Section], fetched_at: str) -> List[Entry]:
    page = src.title or clean_title(title) or slugify(src.url)
    host = (urlparse(src.url).hostname or "").lower()
    official = host == "morgan.edu" or host.endswith(".morgan.edu")
    base_tags = list(dict.fromkeys(src.tags + _url_words(src.url)))
    slug = slugify(src.url)

    entries: List[Entry] = []
    seen = set()
    for sec in merge_small(sections):
        chunks = chunk_lines(sec.text.split("\n"))
        for part, chunk in enumerate(chunks, start=1):
            if chunk.lower() in seen:
                continue
            seen.add(chunk.lower())
            entry_title = page
            if sec.heading and sec.heading.lower() != page.lower():
                entry_title = f"{page} - {sec.heading}"
            if len(chunks) > 1:
                entry_title += f" (part {part})"
            entries.append(
                Entry(
                    id=f"{slug}-{len(entries) + 1}",
                    title=entry_title,
                    category=src.category,
                    text=chunk,
                    tags=base_tags,
                    url=src.url,
                    verified=official,
                    fetched_at=fetched_at,
                    page_title=page,
                )
            )
    return entries


def _fallback(src: Source):
    path = Path(src.fallback_file or "")
    if not src.fallback_file or not path.exists():
        return None
    ctype = "application/pdf" if path.suffix.lower() == ".pdf" else "text/html"
    return extract(path.read_bytes(), ctype, src.url, src.selector)


def run_ingest(
    settings: Settings,
    fetcher: Optional[Fetcher] = None,
    only: Optional[str] = None,
    now: Optional[datetime] = None,
) -> List[SourceResult]:
    """Fetch every source, rebuild its entries, and update the cache.

    A failed fetch never wipes good data: the page falls back to its saved copy
    if it has one, otherwise keeps its previous entries (status "stale")."""
    sources = load_sources(settings.sources_path)
    if only:
        sources = [s for s in sources if s.url == only]
    fetcher = fetcher or Fetcher(settings.user_agent, settings.request_timeout, settings.request_delay)
    cache = load_cache(settings.cache_path)
    records: Dict[str, Any] = cache["sources"]
    stamp = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")

    results: List[SourceResult] = []
    for src in sources:
        prev = records.get(src.url, {})
        try:
            fetched = fetcher.fetch(src.url)
            title, sections = extract(fetched.content, fetched.content_type, src.url, src.selector)
            digest = hashlib.sha256(fetched.content).hexdigest()
            entries = [asdict(e) for e in build_entries(src, title, sections, stamp)]
            status = "unchanged" if prev.get("hash") == digest and prev.get("entries") else "updated"
            records[src.url] = {
                "status": status, "error": None, "hash": digest,
                "checked_at": stamp, "category": src.category, "entries": entries,
            }
        except (FetchError, ExtractError) as live_error:
            error = str(live_error)
            try:
                fb = _fallback(src)
            except ExtractError as fb_error:
                fb, error = None, f"{error}; saved copy also unusable: {fb_error}"
            if fb is not None:
                title, sections = fb
                entries = [asdict(e) for e in build_entries(src, title, sections, stamp)]
                records[src.url] = {
                    "status": "fallback", "error": error, "hash": None,
                    "checked_at": stamp, "category": src.category, "entries": entries,
                }
            elif prev.get("entries"):
                records[src.url] = {**prev, "status": "stale", "error": error}
            else:
                records[src.url] = {
                    "status": "failed", "error": error, "hash": None,
                    "checked_at": stamp, "category": src.category, "entries": [],
                }
        rec = records[src.url]
        results.append(SourceResult(src.url, rec["status"], len(rec["entries"]), rec["error"]))

    if not only:  # drop sources that were removed from sources.json
        wanted = {s.url for s in sources}
        for url in [u for u in records if u not in wanted]:
            del records[url]
    cache["generated_at"] = stamp
    save_cache(settings.cache_path, cache)
    return results


def cache_is_stale(cache_path: Path, max_age_hours: float, now: Optional[datetime] = None) -> bool:
    generated = load_cache(cache_path).get("generated_at")
    if not generated:
        return True
    age = (now or datetime.now(timezone.utc)) - datetime.fromisoformat(generated)
    return age.total_seconds() > max_age_hours * 3600


def cache_status(settings: Settings) -> List[Dict[str, Any]]:
    records = load_cache(settings.cache_path)["sources"]
    out = []
    for src in load_sources(settings.sources_path):
        rec = records.get(src.url)
        out.append(
            {
                "url": src.url,
                "category": src.category,
                "status": rec["status"] if rec else "not ingested",
                "checked_at": rec.get("checked_at") if rec else None,
                "entries": len(rec["entries"]) if rec else 0,
                "error": rec.get("error") if rec else None,
            }
        )
    return out
