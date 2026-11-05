from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


@dataclass
class Source:
    url: str
    category: str                      # advising | support | learning
    tags: List[str] = field(default_factory=list)
    selector: Optional[str] = None     # CSS selector for the main content, if the default guess is wrong
    fallback_file: Optional[str] = None  # saved copy of the page (e.g. a PDF) used if the live fetch fails
    title: Optional[str] = None        # NEW: readable name for this page; defaults to the page's own <title>


def load_sources(path: Path) -> List[Source]:
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    sources = []
    for item in raw["sources"]:
        fb = item.get("fallback_file")
        if fb and not Path(fb).is_absolute():
            fb = str((path.parent / fb).resolve())
        sources.append(
            Source(
                url=item["url"],
                category=item["category"],
                tags=item.get("tags", []),
                selector=item.get("selector"),
                fallback_file=fb,
                title=item.get("title"),  # NEW
            )
        )
    return sources