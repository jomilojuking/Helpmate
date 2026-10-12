import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import DATA_DIR
from app.ingest.cache import load_cache
from app.ingest.chunk import Section, chunk_lines, merge_small
from app.ingest.extract import ExtractError, extract_html, extract_pdf
from app.ingest.fetch import FetchError, Fetcher
from app.ingest.pipeline import cache_is_stale, run_ingest
from tests.conftest import URL_ADV, URL_REG, URL_SCH, FakeFetcher, page


# ---- extraction -----------------------------------------------------------

def test_html_extraction_keeps_content_and_drops_page_chrome():
    title, sections = extract_html(page("advising.html")[0].decode())
    text = " ".join(s.text for s in sections)
    assert title == "Academic Advising - Morgan State University"
    assert "advisor assignment page" in text
    assert "should never appear" not in text      # <script>
    assert "Admissions" not in text               # <nav>
    assert "Copyright notice" not in text         # <footer>
    assert [s.heading for s in sections] == ["Academic Advising", "Advising hold", "Contact"]


def test_table_rows_become_lines():
    _, sections = extract_html(page("registration.html")[0].decode())
    text = "\n".join(s.text for s in sections)
    assert "Seniors | November 2" in text
    assert "Sophomores | November 16" in text


def test_page_with_no_readable_text_is_an_error():
    with pytest.raises(ExtractError, match="JavaScript"):
        extract_html(page("js_only.html")[0].decode())


def test_pdf_extraction_finds_headings_and_courses():
    data = (DATA_DIR / "fallback" / "cs_bs_program.pdf").read_bytes()
    title, sections = extract_pdf(data)
    text = "\n".join(s.text for s in sections)
    assert title == "Computer Science, B.S."
    assert "COSC 220 - Data Structures and Algorithms" in text
    assert "Group B Electives" in [s.heading for s in sections]
    assert "Student ID" not in text  # blank form fields from the printed page are stripped


# ---- chunking -------------------------------------------------------------

def test_chunks_stay_under_the_word_limit():
    lines = [f"line {i} " + "word " * 20 for i in range(40)]
    chunks = chunk_lines(lines, max_words=60)
    assert len(chunks) > 5
    assert all(len(c.split()) <= 60 for c in chunks)


def test_one_huge_paragraph_is_split_on_sentences():
    para = " ".join(f"Sentence number {i} has a handful of words." for i in range(50))
    chunks = chunk_lines([para], max_words=40)
    assert len(chunks) > 3 and all(len(c.split()) <= 40 for c in chunks)


def test_tiny_sections_are_folded_into_the_next_one():
    merged = merge_small([Section("Contact", "Phone: 555"), Section("Big", "word " * 60)])
    assert len(merged) == 1 and "Contact: Phone: 555" in merged[0].text


# ---- pipeline -------------------------------------------------------------

def test_pipeline_builds_entries_with_source_url_and_timestamp(built):
    cache = load_cache(built.cache_path)
    assert set(cache["sources"]) == {URL_ADV, URL_REG, URL_SCH}
    rec = cache["sources"][URL_SCH]
    assert rec["status"] == "updated" and rec["entries"]
    entry = rec["entries"][0]
    assert entry["url"] == URL_SCH
    assert entry["category"] == "support"
    assert entry["verified"] is True              # morgan.edu host
    assert entry["fetched_at"] == cache["generated_at"]
    assert "scholarship" in entry["tags"]


def test_rerun_with_same_content_reports_unchanged(built, pages):
    results = run_ingest(built, fetcher=FakeFetcher(pages))
    assert {r.status for r in results} == {"unchanged"}


def test_changed_page_is_reported_updated_and_replaced(built, pages):
    new = page("scholarships.html")[0].replace(b"December 1", b"January 15")
    pages[URL_SCH] = (new, "text/html")
    results = {r.url: r.status for r in run_ingest(built, fetcher=FakeFetcher(pages))}
    assert results[URL_SCH] == "updated" and results[URL_ADV] == "unchanged"
    text = " ".join(e["text"] for e in load_cache(built.cache_path)["sources"][URL_SCH]["entries"])
    assert "January 15" in text and "December 1" not in text


def test_failed_fetch_keeps_previous_entries_as_stale(built, pages):
    pages[URL_SCH] = FetchError("HTTP 503")
    results = {r.url: r for r in run_ingest(built, fetcher=FakeFetcher(pages))}
    assert results[URL_SCH].status == "stale" and results[URL_SCH].error == "HTTP 503"
    assert results[URL_SCH].entries > 0


def test_failed_fetch_with_no_history_is_reported_failed(settings, pages):
    pages[URL_SCH] = FetchError("HTTP 404")
    results = {r.url: r for r in run_ingest(settings, fetcher=FakeFetcher(pages))}
    assert results[URL_SCH].status == "failed" and results[URL_SCH].entries == 0
    assert results[URL_ADV].status == "updated"   # one bad page does not stop the rest


def test_javascript_only_page_is_failed_not_stored(settings, pages):
    pages[URL_SCH] = page("js_only.html")
    results = {r.url: r for r in run_ingest(settings, fetcher=FakeFetcher(pages))}
    assert results[URL_SCH].status == "failed" and "JavaScript" in results[URL_SCH].error


def test_saved_copy_is_used_when_live_fetch_fails(tmp_path, settings, pages):
    sources = {"sources": [{
        "url": "https://catalog.morgan.edu/test-program",
        "category": "advising",
        "fallback_file": str(DATA_DIR / "fallback" / "cs_bs_program.pdf"),
    }]}
    settings.sources_path.write_text(json.dumps(sources))
    fetcher = FakeFetcher({"https://catalog.morgan.edu/test-program": FetchError("HTTP 403")})
    [result] = run_ingest(settings, fetcher=fetcher)
    assert result.status == "fallback" and result.entries > 5 and result.error == "HTTP 403"
    text = " ".join(e["text"] for e in load_cache(settings.cache_path)["sources"][result.url]["entries"])
    assert "COSC 354 - Operating Systems" in text


def test_sources_removed_from_the_list_are_pruned(built, pages):
    built.sources_path.write_text(json.dumps({"sources": [
        {"url": URL_ADV, "category": "advising"}]}))
    run_ingest(built, fetcher=FakeFetcher(pages))
    assert set(load_cache(built.cache_path)["sources"]) == {URL_ADV}


def test_only_flag_refreshes_one_source(built, pages):
    fetcher = FakeFetcher(pages)
    run_ingest(built, fetcher=fetcher, only=URL_REG)
    assert fetcher.calls == [URL_REG]
    assert len(load_cache(built.cache_path)["sources"]) == 3  # others untouched


def test_cache_staleness(built):
    assert cache_is_stale(built.cache_path, 24, now=None) is False
    assert cache_is_stale(Path("/nonexistent/cache.json"), 24) is True


# ---- polite fetching --------------------------------------------------------

class FakeSession:
    def __init__(self, robots_text, pages):
        self.robots_text, self.pages, self.requested = robots_text, pages, []

    def get(self, url, **kwargs):
        self.requested.append(url)
        if url.endswith("/robots.txt"):
            return SimpleNamespace(status_code=200, text=self.robots_text, content=b"", headers={}, url=url)
        return SimpleNamespace(status_code=200, text="", content=b"<html>ok</html>",
                               headers={"Content-Type": "text/html"}, url=url)


def test_fetcher_honors_robots_txt():
    session = FakeSession("User-agent: *\nDisallow: /private", {})
    fetcher = Fetcher("HelpmateBot/0.1", delay=0, session=session)
    with pytest.raises(FetchError, match="robots"):
        fetcher.fetch("https://www.morgan.edu/private/page")
    assert fetcher.fetch("https://www.morgan.edu/public/page").content == b"<html>ok</html>"
    assert "https://www.morgan.edu/private/page" not in session.requested


def test_fetcher_turns_http_errors_into_fetch_errors():
    class Bad(FakeSession):
        def get(self, url, **kw):
            r = super().get(url, **kw)
            if not url.endswith("robots.txt"):
                r.status_code = 404
            return r
    with pytest.raises(FetchError, match="404"):
        Fetcher("x", delay=0, session=Bad("", {})).fetch("https://www.morgan.edu/missing")
