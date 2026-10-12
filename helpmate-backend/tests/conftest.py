import json
from pathlib import Path

import pytest

from app.config import DATA_DIR, Settings
from app.ingest.fetch import Fetched
from app.ingest.pipeline import run_ingest

FIXTURES = Path(__file__).parent / "fixtures"

URL_ADV = "https://www.morgan.edu/test/advising"
URL_REG = "https://www.morgan.edu/test/registration"
URL_SCH = "https://www.morgan.edu/test/scholarships"


def page(name: str, ctype: str = "text/html"):
    return ((FIXTURES / name).read_bytes(), ctype)


class FakeFetcher:
    """Stands in for the network: serves fixture pages, or raises the given error."""

    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def fetch(self, url):
        self.calls.append(url)
        result = self.pages[url]
        if isinstance(result, Exception):
            raise result
        content, ctype = result
        return Fetched(url, content, ctype, url)


@pytest.fixture()
def pages():
    return {
        URL_ADV: page("advising.html"),
        URL_REG: page("registration.html"),
        URL_SCH: page("scholarships.html"),
    }


@pytest.fixture()
def settings(tmp_path):
    sources = {
        "sources": [
            {"url": URL_ADV, "category": "advising", "tags": ["advising"]},
            {"url": URL_REG, "category": "advising", "tags": ["registration"]},
            {"url": URL_SCH, "category": "support", "tags": ["scholarship"]},
        ]
    }
    (tmp_path / "sources.json").write_text(json.dumps(sources))
    return Settings(
        sources_path=tmp_path / "sources.json",
        cache_path=tmp_path / "cache.json",
        curated_path=DATA_DIR / "learning.json",
        feedback_path=tmp_path / "feedback.jsonl",
        anthropic_api_key=None,
        request_delay=0,
    )


@pytest.fixture()
def built(settings, pages):
    """Settings whose cache has already been built by ingesting the fixture pages."""
    run_ingest(settings, fetcher=FakeFetcher(pages))
    return settings
