import json

from app.config import DATA_DIR
from app.ingest.pipeline import run_ingest
from app.knowledge_base import KnowledgeBase
from tests.conftest import URL_ADV, URL_REG, URL_SCH, FakeFetcher, page


def make_kb(settings):
    return KnowledgeBase.from_files(settings.cache_path, settings.curated_path)


def test_loads_site_and_curated_entries(built):
    kb = make_kb(built)
    categories = {e.category for e in kb.entries}
    assert categories == {"advising", "support", "learning"}


def test_nothing_about_morgan_is_hardcoded():
    curated = json.loads((DATA_DIR / "learning.json").read_text())
    assert all(e["category"] == "learning" and not e.get("url") for e in curated)
    assert not (DATA_DIR / "knowledge.json").exists()


def test_site_question_finds_the_ingested_page(built):
    kb = make_kb(built)
    entry, _ = kb.search("When can sophomores register?", ["advising"])[0]
    assert entry.url == URL_REG and entry.verified and entry.fetched_at


def test_stemming_and_category_filter(built):
    kb = make_kb(built)
    entry, _ = kb.search("scholarships", ["support"])[0]
    assert entry.url == URL_SCH
    assert kb.search("scholarships", ["learning"]) == []


def test_learning_entries_rank_on_topic(built):
    kb = make_kb(built)
    top, _ = kb.search("Can you explain how recursion works?", ["learning"])[0]
    assert top.id == "learn-recursion"


def test_a_stray_number_does_not_match_anything(built):
    kb = make_kb(built)
    assert kb.search("1", ["learning"]) == []
    assert kb.search("<img src=x onerror=alert(1)> hello", ["learning"]) == []


def test_empty_or_stopword_query_returns_nothing(built):
    kb = make_kb(built)
    assert kb.search("") == []
    assert kb.search("the and of") == []


def test_reload_picks_up_a_refreshed_cache(built, pages):
    kb = make_kb(built)
    assert kb.search("january", ["support"]) == []
    pages[URL_SCH] = (page("scholarships.html")[0].replace(b"December 1", b"January 15"), "text/html")
    run_ingest(built, fetcher=FakeFetcher(pages))
    kb.reload()
    entry, _ = kb.search("january", ["support"])[0]
    assert "January 15" in entry.text


def test_missing_cache_leaves_only_curated_entries(tmp_path):
    kb = KnowledgeBase.from_files(tmp_path / "none.json", DATA_DIR / "learning.json")
    assert {e.category for e in kb.entries} == {"learning"}
